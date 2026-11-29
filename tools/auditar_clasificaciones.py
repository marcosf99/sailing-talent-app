"""Auditoría de lectura de una carpeta; nunca conecta ni escribe en una base.

Uso: python -m tools.auditar_clasificaciones CARPETA --salida .local/auditoria.json
El informe no incluye nombres de deportistas ni el contenido de las tablas.
"""
import argparse
import json
from pathlib import Path
import time

from services import extraccion_clasificaciones as extraccion
from services.importaciones import evaluar_seleccion
from services.revision_participantes import normalizar


def nivel_carpeta(ruta):
    partes={normalizar(p) for p in Path(ruta).parts}
    if 'internacionales' in partes:return 'Internacional'
    if partes.intersection({'autonomicas','autonomicos'}):return 'Autonomico'
    if 'nacionales' in partes:return 'Nacional'
    return None


def auditar_archivo(ruta, raiz, nivel=None):
    inicio=time.monotonic()
    informe={'archivo':str(ruta.relative_to(raiz)),'nivel':nivel or nivel_carpeta(ruta)}
    try:
        lectura=extraccion.extraer_pdf(ruta.read_bytes())
        mapa=extraccion.sugerir_mapeo(lectura['columnas'])
        doble=bool({'420','470','29er','49er'}.intersection(ruta.parts))
        modo=('automatico' if lectura.get('perfil') else
              ('dobles_sailti' if any(c['nombre']=='Crew / Club' for c in lectura['columnas']) else 'dobles_escora')
              if doble else 'nombre_club')
        filas=extraccion.mapear_filas(lectura,mapa,modo)
        seleccion=[f for f in filas if informe['nivel'] and evaluar_seleccion(informe['nivel'],f['posicion_general'],f['numero_vela_original'])['cumple_criterio'] is True]
        informe.update(sha256=lectura['huella'],perfil=lectura.get('perfil') or modo,
                       paginas=len(lectura['paginas']),filas=len(filas),seleccionadas=len(seleccion),
                       secciones=lectura.get('secciones',[]),
                       sin_puntos=sum(f['puntos'] is None for f in seleccion),
                       equipos_incompletos=sum(len(f['participantes'])!=(2 if doble else 1) for f in seleccion),
                       filas_con_avisos=sum(bool(f['datos_originales'].get('avisos_extraccion')) for f in seleccion))
        informe['seleccion_pendiente']=sum(evaluar_seleccion(informe['nivel'],f['posicion_general'],f['numero_vela_original'])['cumple_criterio'] is None for f in filas) if informe['nivel'] else len(filas)
        informe['requiere_revision']=bool(not informe['nivel'] or informe['seleccion_pendiente'] or informe['sin_puntos'] or informe['equipos_incompletos'] or informe['filas_con_avisos'])
    except Exception as error:
        informe.update(error=str(error),requiere_revision=True)
    informe['segundos']=round(time.monotonic()-inicio,3)
    return informe


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('carpeta',type=Path)
    parser.add_argument('--salida',type=Path,required=True)
    parser.add_argument('--nivel',choices=['Autonomico','Nacional','Internacional'],help='Solo si todos los PDF tienen el mismo nivel.')
    args=parser.parse_args()
    if not args.carpeta.is_dir():parser.error('La carpeta no existe.')
    filas=[]
    for archivo in sorted(args.carpeta.rglob('*')):
        if not archivo.is_file() or archivo.suffix.lower()!='.pdf':continue
        fila=auditar_archivo(archivo,args.carpeta,args.nivel);filas.append(fila)
        print(('REVISAR' if fila['requiere_revision'] else 'LEÍDO'),fila['archivo'],flush=True)
    args.salida.parent.mkdir(parents=True,exist_ok=True)
    args.salida.write_text(json.dumps({'solo_lectura':True,'documentos':filas},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'{len(filas)} PDF; {sum(bool(f.get("error")) for f in filas)} errores de lectura. Informe: {args.salida}')


if __name__=='__main__':main()
