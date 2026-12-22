"""Planes de seguimiento versionados; señales automáticas y decisiones separadas."""
from datetime import date
from sqlalchemy import Date,bindparam,text
from sqlalchemy.exc import IntegrityError
from services.deportistas import ValidacionError,ConflictoError

ESTADOS=('En observación','Contactar','Evaluación técnica','En pausa','Cerrado')
PRIORIDADES=('Alta','Normal','Baja')
CAMPOS=('responsable','estado','prioridad','motivo','proxima_accion','fecha_revision')


def _texto(valor,maximo,etiqueta,obligatorio=False):
    if valor is None and not obligatorio:return None
    if not isinstance(valor,str) or len(valor.strip())>maximo or obligatorio and not valor.strip():
        raise ValidacionError('Revisa '+etiqueta+'.')
    return valor.strip() or None


def validar(campos):
    datos={k:campos.get(k) for k in ('estado','prioridad')}
    if datos['estado'] not in ESTADOS or datos['prioridad'] not in PRIORIDADES:
        raise ValidacionError('Selecciona un estado y una prioridad válidos.')
    datos['dni_deportista']=_texto(campos.get('dni_deportista'),20,'el deportista',True)
    datos['responsable']=_texto(campos.get('responsable'),20,'el técnico responsable')
    datos['motivo']=_texto(campos.get('motivo'),2000,'el motivo del seguimiento',True)
    datos['proxima_accion']=_texto(campos.get('proxima_accion'),1000,'la próxima acción',datos['estado']!='Cerrado')
    datos['fecha_revision']=campos.get('fecha_revision')
    if datos['estado']=='Cerrado':
        if datos['proxima_accion'] is not None or datos['fecha_revision'] is not None:
            raise ValidacionError('Un seguimiento cerrado no debe conservar tareas pendientes.')
    elif type(datos['fecha_revision']) is not date:
        raise ValidacionError('Indica la fecha de la próxima revisión.')
    return datos


def guardar(engine,campos,version,usuario):
    datos=validar(campos)
    if type(version) is not int or version<0:raise ValidacionError('Actualiza el seguimiento antes de guardar.')
    datos['actualizado_por']=_texto(usuario,100,'el usuario editor',True)
    bloqueo=' FOR UPDATE' if engine.dialect.name=='postgresql' else ''
    try:
        with engine.begin() as c:
            if c.execute(text('SELECT dni FROM public.deportista WHERE dni=:dni_deportista'+bloqueo),datos).first() is None:
                raise ValidacionError('El deportista ya no existe. Actualiza la ficha.')
            anterior=c.execute(text('SELECT * FROM public.seguimiento_deportista WHERE dni_deportista=:dni_deportista ORDER BY version DESC LIMIT 1').columns(fecha_revision=Date()),datos).mappings().first()
            if (anterior['version'] if anterior else 0)!=version:
                raise ConflictoError('Otro editor ha modificado el seguimiento. Actualiza los datos antes de guardar; tu borrador se conserva.')
            if datos['responsable'] and not c.execute(text('SELECT dni FROM public.tecnico WHERE dni=:responsable'),datos).first():
                raise ValidacionError('El técnico responsable ya no está disponible.')
            if anterior and all(anterior[k]==datos[k] for k in CAMPOS):return version
            datos['version']=version+1
            c.execute(text('''INSERT INTO public.seguimiento_deportista
                (dni_deportista,version,responsable,estado,prioridad,motivo,proxima_accion,fecha_revision,actualizado_por)
                VALUES (:dni_deportista,:version,:responsable,:estado,:prioridad,:motivo,:proxima_accion,:fecha_revision,:actualizado_por)'''),datos)
            return datos['version']
    except IntegrityError:
        raise ConflictoError('No se pudo guardar: los datos relacionados han cambiado. Actualiza el seguimiento.') from None


def guardar_en_proveedor(proveedor,campos,version):
    from app import acceso
    from database.database import crear_engine
    persona=acceso.identidad()
    if not persona or persona['rol']!='editor':raise ValidacionError('Esta operación requiere permiso de edición.')
    engine=crear_engine(proveedor)
    try:return guardar(engine,campos,version,persona['usuario'])
    finally:engine.dispose()


def historial(engine,dni):
    dni=_texto(dni,20,'el deportista',True)
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text('''SELECT s.*,t.nombre || ' ' || t.apellidos AS nombre_responsable
            FROM public.seguimiento_deportista s LEFT JOIN public.tecnico t ON t.dni=s.responsable
            WHERE s.dni_deportista=:dni ORDER BY s.version DESC''').columns(fecha_revision=Date()),dict(dni=dni)).mappings()]


def listar(engine,*,hoy=None,estado=None,responsable=None,solo_vencidas=False,limite=100,documentos=None):
    hoy=hoy or date.today()
    if type(hoy) is not date or type(limite) is not int or not 1<=limite<=500 or type(solo_vencidas) is not bool:
        raise ValidacionError('Revisa los filtros de seguimiento.')
    condiciones=['s.orden=1'];parametros=dict(hoy=hoy,limite=limite)
    if estado is not None:
        if estado not in ESTADOS:raise ValidacionError('Selecciona un estado válido.')
        condiciones.append('s.estado=:estado');parametros['estado']=estado
    elif documentos is None:condiciones.append("s.estado<>'Cerrado'")
    if responsable=='':condiciones.append('s.responsable IS NULL')
    elif responsable:
        condiciones.append('s.responsable=:responsable');parametros['responsable']=_texto(responsable,20,'el responsable',True)
    if solo_vencidas:condiciones.append("s.fecha_revision<:hoy AND s.estado<>'Cerrado'")
    if documentos is not None:
        if not isinstance(documentos,(list,tuple)) or len(documentos)>500:raise ValidacionError('Revisa los deportistas seleccionados.')
        if not documentos:return []
        parametros['documentos']=tuple(_texto(d,20,'el deportista',True) for d in documentos)
        condiciones.append('s.dni_deportista IN :documentos')
    consulta=text('''WITH versiones AS (SELECT s.*,ROW_NUMBER() OVER(PARTITION BY dni_deportista ORDER BY version DESC) AS orden
        FROM public.seguimiento_deportista s)
        SELECT s.*,d.nombre,d.apellidos,c.nombre AS club,t.nombre || ' ' || t.apellidos AS nombre_responsable
        FROM versiones s JOIN public.deportista d ON d.dni=s.dni_deportista
        LEFT JOIN public.club c ON c.id_club=d.id_club LEFT JOIN public.tecnico t ON t.dni=s.responsable
        WHERE '''+' AND '.join(condiciones)+'''
        ORDER BY CASE WHEN s.estado<>'Cerrado' AND s.fecha_revision<:hoy THEN 0 ELSE 1 END,
            CASE s.prioridad WHEN 'Alta' THEN 0 WHEN 'Normal' THEN 1 ELSE 2 END,
            CASE WHEN s.fecha_revision IS NULL THEN 1 ELSE 0 END,s.fecha_revision,s.dni_deportista
        LIMIT :limite''').columns(fecha_revision=Date())
    if documentos is not None:consulta=consulta.bindparams(bindparam('documentos',expanding=True))
    with engine.connect() as c:return [dict(r) for r in c.execute(consulta,parametros).mappings()]
