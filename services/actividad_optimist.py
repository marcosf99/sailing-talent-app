"""Indicios de transición e inactividad; cerrar siempre es una decisión manual."""
from collections import defaultdict
from datetime import date
import hashlib
import json

from sqlalchemy import Date, bindparam, text
from sqlalchemy.exc import IntegrityError

from database import actividad_optimist as datos
from services.deportistas import ValidacionError, ConflictoError
from services.edad_clases import limite_edad
from services.transiciones import desplazar_meses


def _version(miembros, resultados):
    return hashlib.sha256(json.dumps([miembros,resultados],sort_keys=True,default=str).encode()).hexdigest()


def _fecha(fecha):
    if type(fecha) is not date or fecha>date.today():
        raise ValidacionError('La fecha de revisión debe ser válida y no futura.')
    return fecha


def preparar(contenido, fecha, meses=12):
    """Una fila por unidad; varias clases pueden permanecer abiertas a la vez."""
    _fecha(fecha)
    if type(meses) is not int or not 1<=meses<=60:
        raise ValidacionError('Selecciona entre 1 y 60 meses sin actividad registrada.')
    grupos=defaultdict(list)
    por_persona=defaultdict(list)
    for u in contenido['unidades']:
        grupos[u['id_unidad']].append(u)
    for r in contenido['resultados']:
        if r['fecha_fin']<=fecha:
            por_persona[r['dni']].append(r)
    salida=[]
    for unidad, miembros in grupos.items():
        persona=miembros[0]
        correcta=len(miembros)==1 and persona['dni'] is not None and persona['rol']=='Patron'
        nacimiento=persona['fecha_nacimiento']
        resultados=[r for r in por_persona[persona['dni']]
                    if nacimiento is None or r['fecha_inicio']>=nacimiento]
        optimist=[r for r in resultados if r['clase'].strip().casefold()=='optimist']
        ultima=max((r['fecha_fin'] for r in optimist),default=None)
        posteriores=[r for r in resultados if r['clase'].strip().casefold()!='optimist'
                     and ultima is not None and r['fecha_inicio']>ultima]
        limite=limite_edad('Optimist',nacimiento)
        sin_actividad=ultima is not None and ultima<=desplazar_meses(fecha,-meses)
        motivos=[]
        if not correcta:
            motivos.append('Revisar miembros o roles')
        if limite and limite<fecha:
            motivos.append('Fuera del límite de edad')
        if posteriores:
            motivos.append('Posible transición')
        if sin_actividad:
            motivos.append('Sin actividad reciente registrada')
        if not optimist:
            motivos.append('Sin resultados de Optimist registrados')
        if not motivos:
            motivos.append('Actividad reciente en Optimist')
        if nacimiento is None:
            motivos.append('Nacimiento pendiente')
        salida.append(dict(id_unidad=unidad,dni=persona['dni'],
            nombre=' '.join(filter(None,[persona['nombre'],persona['apellidos']])) or 'Sin miembro identificado',
            id_club=persona['id_club'],club=persona['club'],id_federacion=persona['id_federacion'],
            federacion=persona['federacion'],fecha_nacimiento=nacimiento,
            fecha_inicio=persona['fecha_inicio'],ultima_optimist=ultima,limite_edad=limite,
            primera_posterior=min((r['fecha_inicio'] for r in posteriores),default=None),
            ultima_otra_clase=max((r['fecha_fin'] for r in posteriores),default=None),
            clases_posteriores=sorted({r['clase'] for r in posteriores}),
            posible_transicion=bool(posteriores),sin_actividad_reciente=sin_actividad,
            motivos=motivos,permite_cierre=correcta,
            version=_version(miembros,resultados)))
    return sorted(salida,key=lambda u:(not u['posible_transicion'],not u['sin_actividad_reciente'],
                                      u['nombre'].casefold(),u['id_unidad']))


def revisar(engine, fecha=None, meses=12):
    fecha=_fecha(fecha or date.today())
    with engine.connect() as c:
        return preparar(datos.cargar_en_conexion(c,fecha),fecha,meses)


def cerrar_seleccionadas(engine, decisiones, *, confirmar=False):
    if confirmar is not True or not isinstance(decisiones,list) or not decisiones:
        raise ValidacionError('Selecciona y confirma las unidades y sus fechas de cierre.')
    ids=set()
    for d in decisiones:
        if not isinstance(d,dict) or set(d)!={'id_unidad','fecha_fin','version'}:
            raise ValidacionError('Actualiza la revisión antes de cerrar unidades.')
        if type(d['id_unidad']) is not int or d['id_unidad']<=0 or d['id_unidad'] in ids:
            raise ValidacionError('Selecciona unidades distintas y válidas.')
        _fecha(d['fecha_fin'])
        if not isinstance(d['version'],str):
            raise ValidacionError('Actualiza la revisión antes de cerrar unidades.')
        ids.add(d['id_unidad'])
    try:
        with engine.begin() as c:
            # Mismo orden que las importaciones: clase, personas, unidades.
            c.execute(text("SELECT id_clase FROM public.clase WHERE LOWER(TRIM(nombre))='optimist' ORDER BY id_clase FOR UPDATE"))
            c.execute(text('''SELECT dni FROM public.deportista WHERE dni IN (
                SELECT dni_deportista FROM public.forma_parte WHERE id_unidad IN :ids
            ) ORDER BY dni FOR UPDATE''').bindparams(bindparam('ids',expanding=True)),{'ids':sorted(ids)})
            c.execute(text('SELECT id_unidad FROM public.unidad_competitiva WHERE id_unidad IN :ids ORDER BY id_unidad FOR UPDATE')
                      .bindparams(bindparam('ids',expanding=True)),{'ids':sorted(ids)})
            actuales={u['id_unidad']:u for u in preparar(datos.cargar_en_conexion(c,date.today()),date.today())}
            ultimas={r['id_unidad']:r['ultima'] for r in c.execute(text('''
                SELECT p.id_unidad,MAX(co.fecha_fin) AS ultima FROM public.participa_en p
                JOIN public.competicion co ON co.id_competicion=p.id_competicion
                WHERE p.id_unidad IN :ids GROUP BY p.id_unidad
            ''').bindparams(bindparam('ids',expanding=True)).columns(ultima=Date()),{'ids':sorted(ids)}).mappings()}
            for d in decisiones:
                u=actuales.get(d['id_unidad'])
                if u is None:
                    raise ConflictoError(f"Unidad {d['id_unidad']}: ya no está abierta o no es de Optimist. Actualiza la revisión.")
                contexto=f"{u['nombre']} · unidad {u['id_unidad']}: "
                if d['version']!=u['version']:
                    raise ConflictoError(contexto+'cambiaron la ficha, la unidad o sus resultados. Actualiza antes de cerrar.')
                if not u['permite_cierre']:
                    raise ConflictoError(contexto+'revisa primero los miembros y roles de la unidad.')
                ultima=ultimas.get(u['id_unidad'])
                minimo=max(filter(None,[u['fecha_inicio'],ultima]))
                if d['fecha_fin']<minimo:
                    raise ValidacionError(contexto+f'la fecha de cierre debe ser igual o posterior al {minimo:%d/%m/%Y}, por el inicio o los resultados de esta unidad.')
            # Validar todo el lote antes de cambiar la primera fecha.
            c.execute(text('UPDATE public.unidad_competitiva SET fecha_fin=:fecha_fin WHERE id_unidad=:id_unidad'),
                      [{k:d[k] for k in ('id_unidad','fecha_fin')} for d in decisiones])
    except IntegrityError:
        raise ConflictoError('No se cerró ninguna unidad: los datos relacionados han cambiado. Actualiza la revisión.') from None
    return len(decisiones)


def cerrar_en_proveedor(proveedor,decisiones,*,confirmar=False):
    from database.database import crear_engine
    motor=crear_engine(proveedor)
    try:
        return cerrar_seleccionadas(motor,decisiones,confirmar=confirmar)
    finally:
        motor.dispose()
