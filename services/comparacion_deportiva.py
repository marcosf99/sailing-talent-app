"""Comparaciones descriptivas por clase, puesto, nivel y edad al competir."""
from datetime import date
from collections import defaultdict
from statistics import median
from sqlalchemy import Date,bindparam,text
from sqlalchemy.exc import IntegrityError
from services.deportistas import ValidacionError,ConflictoError


def _documentos(documentos):
    if not isinstance(documentos,(list,tuple)) or not 1<=len(documentos)<=3 or any(not isinstance(d,str) or not d.strip() or len(d)>20 for d in documentos):
        raise ValidacionError('Selecciona de uno a tres regatistas.')
    return tuple(dict.fromkeys(documentos))


def cargar(engine,documentos,fecha):
    documentos=_documentos(documentos)
    if type(fecha) is not date:raise ValidacionError('Indica una fecha válida.')
    simulada=('COALESCE(d.fecha_nacimiento_simulada,FALSE)' if engine.dialect.name=='sqlite' else "COALESCE((to_jsonb(d)->>'fecha_nacimiento_simulada')::boolean,FALSE)")
    consulta=text('''WITH inicios AS (
        SELECT fp.dni_deportista,co.id_clase,MIN(co.fecha_inicio) AS primera_clase
        FROM public.forma_parte fp JOIN public.participa_en p USING(id_unidad)
        JOIN public.competicion co USING(id_competicion)
        WHERE fp.dni_deportista IN :documentos AND co.fecha_inicio<=:fecha
        GROUP BY fp.dni_deportista,co.id_clase)
        SELECT d.dni,d.nombre,d.apellidos,d.fecha_nacimiento,'''+simulada+''' AS simulada,
            co.id_competicion,co.nombre AS competicion,co.fecha_inicio,co.nivel,cl.nombre AS clase,
            fp.rol,p.posicion_general AS puesto,co.participantes_flota,co.fuente_flota,h.primera_clase
        FROM public.deportista d JOIN public.forma_parte fp ON fp.dni_deportista=d.dni
        JOIN public.participa_en p USING(id_unidad) JOIN public.competicion co USING(id_competicion)
        JOIN public.clase cl ON cl.id_clase=co.id_clase
        JOIN inicios h ON h.dni_deportista=d.dni AND h.id_clase=co.id_clase
        WHERE d.dni IN :documentos AND co.fecha_inicio<=:fecha
        ORDER BY co.fecha_inicio,d.dni,co.id_competicion''').bindparams(bindparam('documentos',expanding=True)).columns(fecha_nacimiento=Date(),fecha_inicio=Date(),primera_clase=Date())
    with engine.connect() as c:return [dict(r) for r in c.execute(consulta,dict(documentos=documentos,fecha=fecha)).mappings()]


def relativa(nivel,puesto,total,fuente):
    if nivel=='Internacional':return None,'Excluida en internacionales'
    if nivel not in ('Nacional','Autonomico'):return None,'Nivel pendiente'
    if total is None or not isinstance(fuente,str) or not fuente.strip():return None,'Flota total sin confirmar'
    if type(total) is not int or total<2:return None,'Flota insuficiente para comparar'
    if puesto is None or puesto<1 or puesto>total:return None,'Puesto incompatible con la flota'
    return 100.*(puesto-1)/(total-1),'Flota confirmada'


def preparar(filas,fecha):
    # Mantener roles distintos hasta que el técnico elija el puesto comparable.
    unicas={}
    for r in filas:
        if r['fecha_inicio']>fecha:continue
        clave=(r['dni'],r['id_competicion'],r.get('rol'))
        anterior=unicas.get(clave)
        if anterior is None or r.get('puesto') is not None and (anterior.get('puesto') is None or r['puesto']<anterior['puesto']):unicas[clave]=r
    salida=[]
    for r in unicas.values():
        n=r.get('fecha_nacimiento');f=r['fecha_inicio']
        edad=f.year-n.year-((f.month,f.day)<(n.month,n.day)) if n and n<=f else None
        edad_decimal=((f-n).days/365.2425) if n and n<=f else None
        cohorte=(edad//2*2,bool(r.get('simulada'))) if edad is not None else (None,False)
        posicion,motivo=relativa(r.get('nivel'),r.get('puesto'),r.get('participantes_flota'),r.get('fuente_flota'))
        primera=r.get('primera_clase')
        experiencia=(f-primera).days/365.2425 if primera and primera<=f else None
        salida.append(dict(r,edad=edad,edad_decimal=edad_decimal,cohorte=cohorte,
            relativa=posicion,motivo_flota=motivo,anios_desde_primer_registro=experiencia))
    return sorted(salida,key=lambda r:(r['fecha_inicio'],r['dni'],r['id_competicion'],r.get('rol') or ''))


def seleccionar(filas,*,clase,rol,nivel,cohorte,desde=None):
    return [r for r in filas if r['clase']==clase and r.get('rol')==rol and r['nivel']==nivel
        and r['cohorte']==cohorte and (desde is None or r['fecha_inicio']>=desde)]


def etiqueta_cohorte(c):
    return 'Edad pendiente' if c[0] is None else f'{c[0]}–{c[0]+1} años'+(' · simulada' if c[1] else ' · registrada')


def resumen(filas,personas):
    salida=[]
    for p in personas:
        rs=[r for r in filas if r['dni']==p['dni']]
        puestos=[r['puesto'] for r in rs if r.get('puesto') is not None and r['puesto']>0]
        relativas=[r['relativa'] for r in rs if r['relativa'] is not None]
        experiencias=[r['anios_desde_primer_registro'] for r in rs if r['anios_desde_primer_registro'] is not None]
        salida.append({'Regatista':p['nombre']+' '+p['apellidos'],'Regatas de la selección':len(rs),
            'Mejor puesto':min(puestos,default=None),'Mediana de puesto':median(puestos) if puestos else None,
            'Mediana relativa (0–100)':median(relativas) if relativas else None,
            'Regatas con flota confirmada':len(relativas),
            'Experiencia registrada mínima al competir (años)':min(experiencias,default=None),
            'Experiencia registrada máxima al competir (años)':max(experiencias,default=None)})
    return salida


def compartidas(filas,personas):
    eventos=defaultdict(list)
    for r in filas:eventos[r['id_competicion']].append(r)
    salida=[]
    for rs in eventos.values():
        if len({r['dni'] for r in rs})<2:continue
        fila={'Regata':rs[0]['competicion'],'Fecha':rs[0]['fecha_inicio']}
        for p in personas:fila[p['nombre']+' '+p['apellidos']+' · '+p['dni']]=next((r['puesto'] for r in rs if r['dni']==p['dni']),None)
        salida.append(fila)
    return sorted(salida,key=lambda r:r['Fecha'],reverse=True)


def guardar_flota(engine,competicion,total,fuente,original):
    if type(competicion) is not int or competicion<1:raise ValidacionError('Elige una competición válida.')
    if not isinstance(original,(tuple,list)) or len(original)!=2:raise ValidacionError('Actualiza el contexto de flota antes de guardar.')
    if fuente is not None and not isinstance(fuente,str):raise ValidacionError('La fuente debe ser texto.')
    if total is not None and (type(total) is not int or not 1<=total<=100000):raise ValidacionError('Introduce el número total de embarcaciones de la clasificación general.')
    fuente=fuente.strip() if isinstance(fuente,str) else None
    if (total is None and fuente) or (total is not None and (not fuente or len(fuente)>1000)):
        raise ValidacionError('El total de flota requiere una fuente; para retirarlo deja ambos campos vacíos.')
    bloqueo=' FOR UPDATE' if engine.dialect.name=='postgresql' else ''
    try:
        with engine.begin() as c:
            actual=c.execute(text('SELECT nivel,participantes_flota,fuente_flota FROM public.competicion WHERE id_competicion=:id'+bloqueo),dict(id=competicion)).mappings().first()
            if not actual:raise ValidacionError('La competición ya no existe.')
            if actual['nivel'] not in ('Nacional','Autonomico'):raise ValidacionError('El contexto de flota solo se aplica a nacionales y autonómicos.')
            if tuple(actual[k] for k in ('participantes_flota','fuente_flota'))!=tuple(original):raise ConflictoError('Otro editor ha modificado la flota. Actualiza los datos antes de guardar.')
            maximo=c.execute(text('SELECT MAX(posicion_general) FROM public.participa_en WHERE id_competicion=:id'),dict(id=competicion)).scalar_one()
            if total is not None and maximo is not None and total<maximo:raise ValidacionError('La flota no puede ser menor que el mayor puesto publicado que ya está registrado.')
            c.execute(text('UPDATE public.competicion SET participantes_flota=:total,fuente_flota=:fuente WHERE id_competicion=:id'),dict(id=competicion,total=total,fuente=fuente or None))
    except IntegrityError:raise ConflictoError('No se guardó la flota: revisa los datos relacionados.') from None


def guardar_flota_en_proveedor(proveedor,*args):
    from app import acceso
    from database.database import crear_engine
    if not acceso.puede_editar():raise ValidacionError('Se requiere permiso de edición.')
    engine=crear_engine(proveedor)
    try:return guardar_flota(engine,*args)
    finally:engine.dispose()
