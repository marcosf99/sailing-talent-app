"""Carga atómica de fechas confirmadas para fichas con nacimiento pendiente."""
from datetime import date
from sqlalchemy import Date, bindparam, text
from services.deportistas import ValidacionError, ConflictoError
from services import edad_clases


def guardar_lote(engine, cambios):
    if not isinstance(cambios,list) or not 1<=len(cambios)<=500:
        raise ValidacionError('Introduce entre una y 500 fechas de nacimiento.')
    por_dni={}
    for cambio in cambios:
        if not isinstance(cambio,dict) or set(cambio)!={'dni','nacimiento'}:
            raise ValidacionError('Revisa las filas de fechas de nacimiento.')
        dni,nacimiento=cambio['dni'],cambio['nacimiento']
        if not isinstance(dni,str) or not dni.strip() or len(dni)>20 or dni in por_dni:
            raise ValidacionError('Hay una ficha repetida o un identificador inválido en el lote.')
        if type(nacimiento) is not date or not date(1900,1,1)<=nacimiento<=date.today():
            raise ValidacionError(f'{dni}: introduce una fecha completa, entre 1900 y hoy. No se guardó ninguna fecha.')
        por_dni[dni]=nacimiento
    with engine.begin() as c:
        # Mismo orden de bloqueos que la importación y los cierres por edad.
        c.execute(text("SELECT id_clase FROM public.clase WHERE LOWER(TRIM(nombre)) IN ('optimist','ilca 4') ORDER BY id_clase FOR UPDATE"))
        personas={r['dni']:r for r in c.execute(text('''SELECT dni,nombre,apellidos,fecha_nacimiento
            FROM public.deportista WHERE dni IN :dnis ORDER BY dni FOR UPDATE''').bindparams(
            bindparam('dnis',expanding=True)).columns(fecha_nacimiento=Date()),{'dnis':sorted(por_dni)}).mappings()}
        primeras={r['dni']:r['primera'] for r in c.execute(text('''SELECT fp.dni_deportista AS dni,
            MIN(co.fecha_inicio) AS primera FROM public.forma_parte fp
            JOIN public.participa_en p ON p.id_unidad=fp.id_unidad
            JOIN public.competicion co ON co.id_competicion=p.id_competicion
            WHERE fp.dni_deportista IN :dnis GROUP BY fp.dni_deportista''').bindparams(
            bindparam('dnis',expanding=True)).columns(primera=Date()),{'dnis':sorted(por_dni)}).mappings()}
        for dni,nacimiento in por_dni.items():
            persona=personas.get(dni)
            if persona is None:
                raise ConflictoError(f'{dni}: la ficha ya no existe o cambió de identificador. Recarga el listado. No se guardó ninguna fecha.')
            nombre=persona['nombre']+' '+persona['apellidos']
            if persona['fecha_nacimiento'] is not None:
                raise ConflictoError(f'{nombre}: su fecha ya se ha completado. Recarga el listado. No se guardó ninguna fecha.')
            if primeras.get(dni) and nacimiento>primeras[dni]:
                raise ValidacionError(f'{nombre}: el nacimiento es posterior a su primera regata registrada ({primeras[dni].strftime("%d/%m/%Y")}). No se guardó ninguna fecha.')
        c.execute(text('''UPDATE public.deportista SET fecha_nacimiento=:nacimiento
            WHERE dni=:dni AND fecha_nacimiento IS NULL''').bindparams(bindparam('nacimiento',type_=Date())),
            [dict(dni=dni,nacimiento=nacimiento) for dni,nacimiento in sorted(por_dni.items())])
        cierres=edad_clases.cerrar_en_conexion(c,documentos=por_dni)
    return dict(actualizadas=len(por_dni),**cierres)


def guardar_en_proveedor(proveedor,cambios):
    from database.database import crear_engine
    engine=crear_engine(proveedor)
    try:return guardar_lote(engine,cambios)
    finally:engine.dispose()
