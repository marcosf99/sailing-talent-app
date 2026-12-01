"""Incorporación explícita y atómica de resultados con identidades revisadas."""
from datetime import date
import hashlib
import json

from sqlalchemy import Date, Numeric, bindparam, text
from sqlalchemy.exc import IntegrityError

from database import importaciones as datos
from services import importaciones as base
from services.revision_participantes import version_participante
from services.deportistas import ValidacionError, ConflictoError
from services.edad_clases import validar_edad, fin_vencido


def version_resultados(revision):
    """Incluye metadatos, posiciones, puntos e identidades vistos por el usuario."""
    imp = revision['importacion']
    metadatos = {k: imp.get(k) for k in (
        'id_importacion', 'estado', 'actualizado_en', 'id_competicion', 'id_clase',
        'numero_tripulantes', 'nivel', 'tipo_clasificacion', 'nombre_competicion_propuesto',
        'fecha_inicio_propuesta', 'fecha_fin_propuesta', 'localidad_propuesta')}
    filas = [{k: f.get(k) for k in ('id_fila', 'estado', 'cumple_criterio', 'posicion_general',
                                   'posicion_categoria', 'puntos', 'id_unidad_confirmada',
                                   'id_competicion_confirmada')} for f in revision['filas']]
    personas = [(p['id_fila'], p['orden_en_tripulacion'], version_participante(p))
                for p in revision['participantes']]
    contenido = json.dumps([metadatos, filas, personas], sort_keys=True, default=str)
    return hashlib.sha256(contenido.encode()).hexdigest()


def miembros_fila(revision, fila):
    return [p for p in revision['participantes'] if p['id_fila'] == fila['id_fila']]


def incidencias(revision, fila):
    """No basta el estado cacheado: comprobar de nuevo datos y tripulación."""
    n = revision['importacion']['numero_tripulantes']
    miembros = miembros_fila(revision, fila)
    errores = []
    if fila['cumple_criterio'] is not True or fila['estado'] == 'excluida':
        errores.append('Fuera del criterio de selección.')
    elif base.evaluar_seleccion(revision['importacion']['nivel'], fila['posicion_general'],
                               fila.get('numero_vela_original'))['cumple_criterio'] is not True:
        errores.append('La fila no cumple el criterio actual: solo embarcaciones ESP dentro del corte.')
    if fila['posicion_general'] is None or fila['puntos'] is None:
        errores.append('Falta puesto o puntuación.')
    documentos = [p['dni_deportista_confirmado'] for p in miembros]
    if (n not in (1, 2) or len(miembros) != n or not all(documentos)
            or len(set(documentos)) != n
            or any(p['estado'] not in ('vinculado', 'nuevo_confirmado') for p in miembros)):
        errores.append('Faltan identidades confirmadas o hay miembros incorrectos.')
    if n == 2 and sorted(p['rol_propuesto'] or '' for p in miembros) != ['Patron', 'Tripulante']:
        errores.append('Confirma un patrón y un tripulante.')
    return errores


def filas_preparadas(revision):
    return [f for f in revision['filas'] if f['estado'] != 'importada' and not incidencias(revision, f)]


def _metadatos(campos):
    permitidos = {'nombre', 'fecha_inicio', 'fecha_fin', 'localidad', 'tipo_clasificacion', 'fecha_fin_etapa_historica'}
    if not isinstance(campos, dict) or set(campos) - permitidos:
        raise ValidacionError('Los datos de competición contienen campos no admitidos.')
    salida = dict(nombre=base._texto(campos.get('nombre'), 'nombre de la competición', 200, True),
                  localidad=base._texto(campos.get('localidad'), 'localidad', 100))
    for campo in ('fecha_inicio', 'fecha_fin'):
        valor = campos.get(campo)
        if type(valor) is not date or valor > date.today():
            raise ValidacionError('Confirma las fechas de la regata, que no pueden ser futuras.')
        salida[campo] = valor
    if salida['fecha_fin'] < salida['fecha_inicio']:
        raise ValidacionError('La fecha final no puede ser anterior al inicio.')
    salida['tipo_clasificacion'] = campos.get('tipo_clasificacion')
    if salida['tipo_clasificacion'] not in ('provisional', 'definitiva'):
        raise ValidacionError('Confirma si la clasificación es provisional o definitiva.')
    return salida


def _competicion(conexion, imp, campos, *, solo_validar=False):
    # La clase serializa importaciones del mismo evento, incluso antes de que
    # exista una fila de competición que bloquear. El DDL no tiene clave natural.
    bloqueo = '' if solo_validar else ' FOR UPDATE'
    clase = conexion.execute(text('SELECT id_clase FROM public.clase WHERE id_clase=:id'+bloqueo),
                             {'id': imp['id_clase']}).first()
    if clase is None:
        raise ConflictoError('La clase ya no existe.')
    if imp['id_competicion']:
        existentes = conexion.execute(text('SELECT * FROM public.competicion WHERE id_competicion=:id'+bloqueo)
                                     .columns(fecha_inicio=Date(), fecha_fin=Date()),
                                     {'id': imp['id_competicion']}).mappings().all()
    else:
        existentes = conexion.execute(text('''
            SELECT * FROM public.competicion
            WHERE LOWER(BTRIM(nombre))=LOWER(BTRIM(:nombre)) AND id_clase=:clase
              AND fecha_inicio=:fecha_inicio AND fecha_fin=:fecha_fin
            ORDER BY id_competicion
        '''+bloqueo).columns(fecha_inicio=Date(), fecha_fin=Date()),
            {**campos, 'clase': imp['id_clase']}).mappings().all()
    if len(existentes) > 1:
        raise ConflictoError('Hay varias competiciones con ese nombre, clase y fechas. Revisa los duplicados antes de incorporar.')
    if existentes:
        co = existentes[0]
        if (co['id_clase'] != imp['id_clase'] or co['nivel'] != imp['nivel']
                or any(co[k] != campos[k] for k in ('fecha_inicio', 'fecha_fin', 'localidad'))
                or co['nombre'].strip().casefold() != campos['nombre'].casefold()):
            raise ConflictoError('La competición existente tiene otros datos. No se modificó: revisa nombre, nivel, localidad y fechas.')
        return co['id_competicion']
    if imp['id_competicion']:
        raise ConflictoError('La competición asociada ya no existe.')
    if solo_validar:
        return None
    return conexion.execute(text('''
        INSERT INTO public.competicion(nombre, fecha_inicio, fecha_fin, localidad, nivel, id_clase)
        VALUES (:nombre, :fecha_inicio, :fecha_fin, :localidad, :nivel, :clase)
        RETURNING id_competicion
    '''), {**campos, 'nivel': imp['nivel'], 'clase': imp['id_clase']}).scalar_one()


def contexto_fila(contenido, fila):
    roles = {'Patron': 'patrón', 'Tripulante': 'tripulante'}
    nombres = ' / '.join(p['nombre_original'] + ' (' + roles.get(p.get('rol_propuesto'), 'rol pendiente') + ')'
                         for p in miembros_fila(contenido, fila)) or 'tripulación pendiente'
    return f"Puesto {fila['posicion_general'] or 'sin confirmar'} · {nombres}"


def _fecha_aviso(valor):
    return date.fromisoformat(str(valor)[:10]).strftime('%d/%m/%Y') if valor is not None else 'sin cierre'


def _detalle_unidad(conexion, unidad):
    u = conexion.execute(text('SELECT fecha_inicio,fecha_fin FROM public.unidad_competitiva WHERE id_unidad=:id'),
                         {'id': unidad}).mappings().first()
    if u is None:
        return 'La unidad ya no existe.'
    miembros = conexion.execute(text('''SELECT d.nombre,d.apellidos,fp.rol
        FROM public.forma_parte fp JOIN public.deportista d ON d.dni=fp.dni_deportista
        WHERE fp.id_unidad=:id ORDER BY fp.rol,d.apellidos,d.nombre'''), {'id': unidad}).mappings().all()
    nombres = ' / '.join(f"{p['nombre']} {p['apellidos']} ({'patrón' if p['rol']=='Patron' else 'tripulante'})"
                         for p in miembros)
    return f"Equipo registrado: {nombres}. Inicio: {_fecha_aviso(u['fecha_inicio'])}; fin: {_fecha_aviso(u['fecha_fin'])}."


def _anticipar_unidad(conexion, unidad, roles, clase, inicio, fin):
    """Amplía hacia atrás el mismo equipo, sin unir etapas ni cambiar su cierre."""
    u = conexion.execute(text('SELECT * FROM public.unidad_competitiva WHERE id_unidad=:id FOR UPDATE')
                         .columns(fecha_inicio=Date(), fecha_fin=Date()), {'id': unidad}).mappings().first()
    actuales = {r['dni_deportista']: r['rol'] for r in conexion.execute(text(
        'SELECT dni_deportista, rol FROM public.forma_parte WHERE id_unidad=:id'), {'id': unidad}).mappings()}
    if u is None:
        raise ConflictoError('La unidad posterior ya no existe. Actualiza la revisión.')
    if actuales != roles:
        causa = 'La pareja es distinta.' if set(actuales) != set(roles) else 'Los miembros coinciden, pero sus roles son distintos.'
        raise ConflictoError(causa + ' ' + _detalle_unidad(conexion, unidad) + ' Revisa las identidades y roles antes de incorporar.')
    if u['fecha_fin'] is not None and u['fecha_fin'] < fin:
        raise ConflictoError('El cierre de la unidad no cubre el final de la regata (' + _fecha_aviso(fin) + '). ' + _detalle_unidad(conexion, unidad))
    if inicio < u['fecha_inicio']:
        conexion.execute(text('UPDATE public.unidad_competitiva SET fecha_inicio=:inicio WHERE id_unidad=:id'),
                         {'inicio': inicio, 'id': unidad})
    return unidad


def _catalogo_unidades(conexion, clase, dnis, *, bloquear=True):
    """Lee y bloquea una vez las unidades de todas las personas del lote."""
    # En una carga inicial no hay identidades existentes. Además de evitar una
    # consulta inútil, impide que PostgreSQL compare VARCHAR con el INTEGER que
    # SQLAlchemy usa por defecto al expandir una lista vacía sin tipo declarado.
    if not dnis:
        return [], {}
    unidades = conexion.execute(text('''
        SELECT u.id_unidad,u.fecha_inicio,u.fecha_fin FROM public.unidad_competitiva u
        WHERE u.id_clase=:clase AND EXISTS (
            SELECT 1 FROM public.forma_parte fp WHERE fp.id_unidad=u.id_unidad
            AND fp.dni_deportista IN :dnis)
        ORDER BY u.id_unidad
    '''+(' FOR UPDATE' if bloquear else '')).bindparams(bindparam('dnis',expanding=True)).columns(fecha_inicio=Date(),fecha_fin=Date()),
        {'clase':clase,'dnis':sorted(dnis)}).mappings().all()
    equipos = {u['id_unidad']:{} for u in unidades}
    if equipos:
        for p in conexion.execute(text('SELECT id_unidad,dni_deportista,rol FROM public.forma_parte WHERE id_unidad IN :ids')
                .bindparams(bindparam('ids',expanding=True)),{'ids':sorted(equipos)}).mappings():
            equipos[p['id_unidad']][p['dni_deportista']] = p['rol']
    return unidades, equipos


def _unidad(conexion, imp, campos, miembros, *, personas=None, catalogo=None, solo_validar=False):
    roles = {p['dni_deportista_confirmado']: ('Patron' if imp['numero_tripulantes'] == 1 else p['rol_propuesto'])
             for p in miembros}
    consulta = text('''SELECT dni, fecha_nacimiento FROM public.deportista
                       WHERE dni IN :dnis ORDER BY dni FOR UPDATE''').bindparams(bindparam('dnis', expanding=True)).columns(fecha_nacimiento=Date())
    if personas is None:
        personas = conexion.execute(consulta, {'dnis': sorted(roles)}).mappings().all()
    if len(personas) != len(roles):
        raise ConflictoError('Algún deportista confirmado ya no existe.')
    if any(p['fecha_nacimiento'] and p['fecha_nacimiento'] > campos['fecha_inicio'] for p in personas):
        raise ValidacionError('Un deportista nació después de la regata. Revisa las identidades y las fechas.')
    limite = validar_edad(imp['nombre_clase'], personas, campos['fecha_inicio'], campos['fecha_fin'])
    unidades, equipos = catalogo if catalogo is not None else _catalogo_unidades(conexion, imp['id_clase'], roles)
    unidades = [u for u in unidades if set(equipos[u['id_unidad']]).intersection(roles)]
    iguales = [u for u in unidades if equipos[u['id_unidad']] == roles]
    compatibles = [u for u in iguales if u['fecha_inicio']<=campos['fecha_inicio']
                   and (u['fecha_fin'] is None or u['fecha_fin']>=campos['fecha_fin'])]
    if len(compatibles)>1:
        raise ConflictoError('Hay varias unidades del mismo equipo que cubren esta regata. ' +
            ' '.join(_detalle_unidad(conexion,u['id_unidad']) for u in compatibles) + ' Revisa las unidades duplicadas antes de incorporar.')
    if compatibles:
        return compatibles[0]['id_unidad']
    futuras = sorted((u for u in iguales if u['fecha_inicio']>campos['fecha_inicio']
                      and (u['fecha_fin'] is None or u['fecha_fin']>=campos['fecha_fin'])
                      and (limite is None or u['fecha_inicio']<=limite)),key=lambda u:u['fecha_inicio'])
    if futuras:
        futura = futuras[0]
        # Conservar etapas cerradas del mismo equipo; otras parejas pueden coexistir.
        barreras = [u for u in iguales if u['id_unidad']!=futura['id_unidad']
                    and u['fecha_inicio']<=futura['fecha_inicio']
                    and (u['fecha_fin'] is None or u['fecha_fin']>=campos['fecha_inicio'])]
        if barreras:
            raise ConflictoError('Ampliar el mismo equipo uniría etapas distintas. ' +
                ' '.join(_detalle_unidad(conexion,u['id_unidad']) for u in barreras) + ' Revisa sus fechas manualmente.')
        return (futura['id_unidad'] if solo_validar else
                _anticipar_unidad(conexion,futura['id_unidad'],roles,imp['id_clase'],campos['fecha_inicio'],campos['fecha_fin']))
    parciales = [u for u in iguales if u['fecha_inicio']<=campos['fecha_fin']
                 and (u['fecha_fin'] is None or u['fecha_fin']>=campos['fecha_inicio'])]
    if parciales:
        raise ConflictoError('Una etapa cerrada del mismo equipo no cubre las fechas completas de la regata. ' +
            ' '.join(_detalle_unidad(conexion,u['id_unidad']) for u in parciales) + ' Revisa sus fechas de cierre.')
    if solo_validar:
        return None
    unidad = conexion.execute(text('''
        INSERT INTO public.unidad_competitiva(fecha_inicio,fecha_fin,id_clase)
        VALUES (:inicio,:fin,:clase) RETURNING id_unidad
    '''), {'inicio': campos['fecha_inicio'], 'fin': fin_vencido(limite), 'clase': imp['id_clase']}).scalar_one()
    # Abierta hasta cierre manual o edad ya vencida. Nunca programar una fecha
    # final futura: el usuario puede terminar la unidad antes de ese límite.
    conexion.execute(text('INSERT INTO public.forma_parte(dni_deportista,id_unidad,rol) VALUES (:dni,:unidad,:rol)'),
                     [{'dni': d, 'unidad': unidad, 'rol': r} for d, r in roles.items()])
    return unidad


def incorporar_en_conexion(conexion, identificador, filas, campos, version):
    """Inserta competición, unidades y resultados juntos, sin recrear atletas."""
    base._entero(identificador, 'id_importacion')
    if not isinstance(filas, list) or not filas or any(type(i) is not int or i <= 0 for i in filas) or len(set(filas)) != len(filas):
        raise ValidacionError('Selecciona filas distintas para incorporar.')
    campos = _metadatos(campos)
    imp = datos.obtener_importacion(conexion, identificador, bloquear=True)
    if imp is None or imp['estado'] not in (*base._EDITABLES, 'completada'):
        raise ConflictoError('Este borrador no admite incorporar resultados.')
    revision = dict(importacion=imp, filas=datos.listar_filas(conexion, identificador),
                    participantes=datos.listar_participantes(conexion, identificador))
    if not isinstance(version, str) or version != version_resultados(revision):
        raise ConflictoError('El borrador cambió desde que lo abriste. Actualiza y revisa de nuevo los resultados.')
    por_id = {f['id_fila']: f for f in revision['filas']}
    if any(i not in por_id for i in filas):
        raise ValidacionError('Una fila seleccionada no pertenece a este borrador.')
    seleccionadas = [por_id[i] for i in filas if por_id[i]['estado'] != 'importada']
    if not seleccionadas:
        return 0
    if imp['estado'] == 'completada':
        raise ConflictoError('El borrador ya está completado.')
    if imp['nivel'] not in ('Autonomico', 'Nacional', 'Internacional') or not imp['criterio_inclusion']:
        raise ValidacionError('Falta confirmar el nivel o el criterio de selección de la importación.')
    documentos = set()
    for f in seleccionadas:
        problemas = incidencias(revision, f)
        if problemas:
            raise ValidacionError(contexto_fila(revision, f) + ': ' + ' '.join(problemas))
        miembros = miembros_fila(revision, f)
        dnis = {p['dni_deportista_confirmado'] for p in miembros}
        if documentos.intersection(dnis):
            raise ConflictoError(contexto_fila(revision, f) + ': un deportista está confirmado en varias embarcaciones de la misma regata. Revisa las vinculaciones de identidad.')
        documentos.update(dnis)
    co = _competicion(conexion, imp, campos)
    # El bloqueo de la competición serializa otros lotes de resultados.
    conexion.execute(text('SELECT id_competicion FROM public.competicion WHERE id_competicion=:id FOR UPDATE'), {'id': co})
    conexion.execute(text('''UPDATE public.importacion_clasificacion SET id_competicion=:co,
        nombre_competicion_propuesto=:nombre, fecha_inicio_propuesta=:fecha_inicio,
        fecha_fin_propuesta=:fecha_fin, localidad_propuesta=:localidad,
        tipo_clasificacion=:tipo_clasificacion WHERE id_importacion=:id'''), {**campos, 'co': co, 'id': identificador})
    personas = {p['dni']:dict(p) for p in conexion.execute(text('''SELECT dni,fecha_nacimiento
        FROM public.deportista WHERE dni IN :dnis ORDER BY dni FOR UPDATE''')
        .bindparams(bindparam('dnis',expanding=True)).columns(fecha_nacimiento=Date()),
        {'dnis':sorted(documentos)}).mappings()}
    anteriores = list(conexion.execute(text('SELECT * FROM public.participa_en WHERE id_competicion=:co')
        .columns(puntos=Numeric(10,2)),{'co':co}).mappings())
    participantes_previos = {p[0] for p in conexion.execute(text('''SELECT fp.dni_deportista
        FROM public.participa_en p JOIN public.forma_parte fp ON fp.id_unidad=p.id_unidad
        WHERE p.id_competicion=:co'''),{'co':co})}
    catalogo = _catalogo_unidades(conexion, imp['id_clase'], documentos)
    nuevos, confirmadas = [], []
    for f in seleccionadas:
        miembros = miembros_fila(revision, f)
        dnis = [p['dni_deportista_confirmado'] for p in miembros]
        try:
            unidad = _unidad(conexion, imp, campos, miembros,personas=[personas[d] for d in dnis if d in personas],catalogo=catalogo)
        except (ValidacionError, ConflictoError) as error:
            periodo = f"Regata: {_fecha_aviso(campos['fecha_inicio'])} a {_fecha_aviso(campos['fecha_fin'])}."
            raise type(error)(contexto_fila(revision, f) + '. ' + periodo + ' ' + str(error) + ' No se guardó ninguna parte del lote.') from None
        # Dos embarcaciones pueden compartir un puesto publicado (por ejemplo
        # DNC). La identidad del resultado es competición + equipo, no el puesto.
        previos = [p for p in anteriores if p['id_unidad']==unidad]
        if previos:
            igual = (len(previos) == 1 and previos[0]['id_unidad'] == unidad
                     and all(previos[0][k] == f[k] for k in ('posicion_general', 'posicion_categoria', 'puntos')))
            if not igual:
                registrados = ' '.join(f"Registrado: puesto {p['posicion_general']}, {p['puntos']} puntos." for p in previos)
                raise ConflictoError(contexto_fila(revision, f) + ': ya existe otro resultado para ese puesto o equipo. ' + registrados + f" Se intenta incorporar: {f['puntos']} puntos. No se guardó el lote.")
        else:
            if participantes_previos.intersection(dnis):
                raise ConflictoError(contexto_fila(revision, f) + ': un deportista ya tiene un resultado con otro equipo en esta regata. Revisa sus vinculaciones; no se guardó el lote.')
            nuevos.append({**f, 'unidad': unidad, 'co': co})
        confirmadas.append({'id': f['id_fila'], 'unidad': unidad, 'co': co})
    datos.guardar_resultados_lote(conexion, nuevos, confirmadas)
    pendientes = conexion.execute(text('''SELECT COUNT(*) FROM public.fila_clasificacion_importada
        WHERE id_importacion=:id AND estado NOT IN ('importada','excluida')
          AND (cumple_criterio IS TRUE OR cumple_criterio IS NULL)'''), {'id': identificador}).scalar_one()
    conexion.execute(text('UPDATE public.importacion_clasificacion SET estado=:estado WHERE id_importacion=:id'),
                     {'id': identificador, 'estado': 'parcialmente_importada' if pendientes else 'completada'})
    return len(seleccionadas)


def incorporar(engine, identificador, filas, campos, version):
    try:
        with engine.begin() as conexion:
            return incorporar_en_conexion(conexion, identificador, filas, campos, version)
    except IntegrityError:
        raise ConflictoError('No se incorporó ningún resultado del lote: hay referencias o datos incompatibles. Actualiza y revisa la clasificación.') from None


def guardar_con_resultado(engine, participante, accion, campos, version,
                         dni_existente, confirmar_nuevo_distinto, datos_resultado, version_importacion):
    """Una transacción para la identidad y su resultado; dobles esperan a ambos miembros."""
    from services.revision_participantes import guardar_revision_en_conexion
    if accion not in ('crear', 'vincular'):
        raise ValidacionError('El guardado conjunto requiere crear o vincular una identidad.')
    try:
        with engine.begin() as conexion:
            p = base._bloquear_participante(conexion, participante)
            def contenido():
                return dict(importacion=datos.obtener_importacion(conexion, p['id_importacion']),
                            filas=datos.listar_filas(conexion, p['id_importacion']),
                            participantes=datos.listar_participantes(conexion, p['id_importacion']))
            antes = contenido()
            if not isinstance(version_importacion, str) or version_resultados(antes) != version_importacion:
                raise ConflictoError('La clasificación cambió desde que la abriste. Actualiza antes de crear o vincular.')
            metadatos = _metadatos(datos_resultado)
            # Mismo orden de bloqueo que la incorporación por lotes.
            conexion.execute(text('SELECT id_clase FROM public.clase WHERE id_clase=:id FOR UPDATE'),
                             {'id': antes['importacion']['id_clase']})
            if antes['importacion']['id_competicion']:
                _competicion(conexion, antes['importacion'], metadatos)
            # La validación del nacimiento debe utilizar las fechas corregidas
            # en este formulario, no las propuestas anteriores del borrador.
            conexion.execute(text('''UPDATE public.importacion_clasificacion SET
                nombre_competicion_propuesto=:nombre, fecha_inicio_propuesta=:fecha_inicio,
                fecha_fin_propuesta=:fecha_fin, localidad_propuesta=:localidad,
                tipo_clasificacion=:tipo_clasificacion WHERE id_importacion=:id
            '''), {**metadatos, 'id': p['id_importacion']})
            dni = guardar_revision_en_conexion(conexion, participante, accion, campos, version,
                                               dni_existente, confirmar_nuevo_distinto)
            actual = contenido()
            fila = next(f for f in actual['filas'] if f['id_fila'] == p['id_fila'])
            problemas = incidencias(actual, fila)
            if problemas:
                return dict(dni=dni, resultado_incorporado=False, pendiente_equipo=True,
                            incidencias=problemas)
            incorporar_en_conexion(conexion, p['id_importacion'], [p['id_fila']], metadatos,
                                   version_resultados(actual))
            return dict(dni=dni, resultado_incorporado=True, pendiente_equipo=False)
    except IntegrityError:
        raise ConflictoError('No se guardó el alta ni su resultado: hay datos duplicados o referencias incompatibles. Revisa la clasificación antes de reintentar.') from None


def incorporar_en_proveedor(proveedor, identificador, filas, campos, version):
    from database.database import crear_engine
    motor = crear_engine(proveedor)
    try:
        return incorporar(motor, identificador, filas, campos, version)
    finally:
        motor.dispose()
