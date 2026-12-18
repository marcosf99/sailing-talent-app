"""Sexo publicado en la fuente; nunca se deduce de nombres, clase o pareja."""
import json
import re
import unicodedata

from sqlalchemy import bindparam, text
from database import formato_importaciones as formato


def _normalizar(valor):
    if not isinstance(valor, str):
        return ''
    return ''.join(c for c in unicodedata.normalize('NFKD', valor.casefold())
                   if not unicodedata.combining(c)).strip()


def _etiqueta(valor):
    valor = _normalizar(valor)
    if valor in ('f', 'w', 'femenino', 'femenina', 'female', 'women', 'girls'):
        return 'Femenino'
    if valor in ('m', 'masculino', 'masculina', 'male', 'men', 'boys'):
        return 'Masculino'
    return None


def _titulo(valor):
    valor = _normalizar(valor)
    # Un título conjunto o mixto no describe a cada integrante.
    if re.search(r'\b(mixt\w*|mixed)\b', valor):
        return None
    femenino = bool(re.search(r'\b(femenin[oa]|feminino|female|women|girls)\b', valor))
    masculino = bool(re.search(r'\b(masculin[oa]|male|men|boys)\b', valor))
    if femenino == masculino:
        return None
    return 'Femenino' if femenino else 'Masculino'


def evidencias_fila(fila, tripulantes):
    """Devuelve los valores explícitos; dos valores significan contradicción."""
    originales = fila.get('datos_originales') or {}
    if isinstance(originales, str):
        originales = json.loads(originales)
    valores = set()

    def agregar(sexo):
        # Las categorías masculinas de dobles pueden admitir equipos mixtos.
        if sexo and (tripulantes == 1 or sexo == 'Femenino'):
            valores.add(sexo)

    agregar(_etiqueta(originales.get('sexo')))
    categoria = re.sub(r'\s+', '', _normalizar(fila.get('categoria_original')))
    agregar(_etiqueta(categoria))
    if re.fullmatch(r'(?:u|sub|s)\d+(?:m|w|f)|(?:sr|abs)[mw]', categoria):
        agregar('Masculino' if categoria.endswith('m') else 'Femenino')
    # Una sección identifica la tabla concreta. Evita aplicar el título de la
    # primera tabla a otras secciones del mismo PDF (Youth Men / Youth Women).
    seccion_original = originales.get('seccion_original')
    seccion = _titulo(seccion_original)
    agregar(seccion)
    if _normalizar(seccion_original) in ('', 'general'):
        agregar(_titulo(originales.get('cabecera_original')))
    if tripulantes == 1:
        celdas, columnas = originales.get('celdas', {}), originales.get('columnas', {})
        for clave, etiqueta in columnas.items():
            if _normalizar(etiqueta) in ('sexo', 'sex', 'gender', 'genero'):
                agregar(_etiqueta(celdas.get(clave)))
    return valores


def completar_en_conexion(conexion, documentos, filas_actuales):
    """Una lectura del historial y una escritura por lote, en la transacción del resultado."""
    if not documentos:
        return
    parametros = {'dnis': sorted(documentos)}
    compacto=formato.simplificado(conexion)
    consulta = text('''SELECT p.dni_deportista_confirmado AS dni,
        '''+('dc.estructura_fuente,' if compacto else '')+'''
        f.categoria_original,f.datos_originales,cl.numero_tripulantes
        FROM public.participante_importado p
        JOIN public.fila_clasificacion f ON f.id_fila=p.id_fila
        JOIN public.documento_clasificacion dc ON dc.id_importacion=f.id_importacion
        JOIN public.clase cl ON cl.id_clase=dc.id_clase
        WHERE f.estado='importada' AND p.dni_deportista_confirmado IN :dnis
    ''').bindparams(bindparam('dnis', expanding=True))
    evidencias = {dni: set() for dni in documentos}
    for fila in conexion.execute(consulta, parametros).mappings():
        if compacto:fila=dict(fila,datos_originales=formato.expandir(fila['datos_originales'],fila['estructura_fuente']))
        evidencias[fila['dni']].update(evidencias_fila(fila, fila['numero_tripulantes']))
    personas = conexion.execute(text('''SELECT dni,sexo FROM public.deportista
        WHERE dni IN :dnis ORDER BY dni FOR UPDATE''').bindparams(
        bindparam('dnis', expanding=True)), parametros).mappings().all()
    completar, conflictos = [], set()
    for persona in personas:
        valores = evidencias[persona['dni']]
        if len(valores) > 1 or (valores and persona['sexo'] and persona['sexo'] not in valores):
            conflictos.add(persona['dni'])
        elif len(valores) == 1 and persona['sexo'] is None:
            completar.append(dict(dni=persona['dni'], sexo=next(iter(valores))))
    if completar:
        conexion.execute(text('''UPDATE public.deportista SET sexo=:sexo
            WHERE dni=:dni AND sexo IS NULL'''), completar)
    if conflictos:
        # No bloquear el resultado deportivo ni sobrescribir un dato registrado.
        # El aviso queda ligado a la fuente para su revisión individual.
        aviso = '[Sexo pendiente de revisión: la fuente y el historial contienen datos contradictorios; se conserva el valor de la ficha.]'
        consulta = text('''UPDATE public.participante_importado
            SET observaciones_revision=COALESCE(observaciones_revision,'') || :aviso
            WHERE dni_deportista_confirmado IN :dnis AND id_fila IN :filas
              AND COALESCE(observaciones_revision,'') NOT LIKE :marca''').bindparams(
            bindparam('dnis', expanding=True), bindparam('filas', expanding=True))
        conexion.execute(consulta, dict(dnis=sorted(conflictos), filas=filas_actuales,
                                       aviso='\n'+aviso, marca='%'+aviso+'%'))
