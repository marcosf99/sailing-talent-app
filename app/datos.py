"""Lecturas para la interfaz; reutiliza las consultas probadas, sin escribir datos."""
from sqlalchemy import event, text,Date

from database.database import crear_engine
from database import queries
from services import informes, antropometria, seguimiento


def contar_nacimientos_simulados(motor):
    # La clave JSON ausente permite desplegar antes de la migración 008.
    with motor.connect() as c:
        return c.execute(text("""SELECT count(*) FROM public.deportista d
            WHERE (to_jsonb(d)->>'fecha_nacimiento_simulada')::boolean IS TRUE""")).scalar_one()


def cargar_persona_directa(motor,dni):
    if not isinstance(dni,str) or not dni.strip() or len(dni)>20:raise ValueError('Selecciona una ficha válida.')
    simulada=('COALESCE(d.fecha_nacimiento_simulada,FALSE)' if motor.dialect.name=='sqlite' else
        "COALESCE((to_jsonb(d)->>'fecha_nacimiento_simulada')::boolean,FALSE)")
    with motor.connect() as c:
        r=c.execute(text('''SELECT d.dni,d.nombre,d.apellidos,d.fecha_nacimiento,'''+simulada+''' AS fecha_nacimiento_simulada,d.sexo,d.id_club,
            cl.nombre AS club FROM public.deportista d LEFT JOIN public.club cl ON cl.id_club=d.id_club
            WHERE d.dni=:dni''').columns(fecha_nacimiento=Date()),dict(dni=dni)).mappings().first()
        return dict(r) if r else None


def crear_motor_lectura(proveedor):
    motor = crear_engine(proveedor)

    @event.listens_for(motor, "begin")
    def solo_lectura(conexion):
        conexion.exec_driver_sql("SET TRANSACTION READ ONLY")

    return motor


def cargar_clubes(motor):
    return queries.listar_clubes(motor)


def buscar(motor, texto, id_club, fecha=None, **filtros):
    # Una fila adicional permite detectar si hay que precisar la búsqueda.
    if fecha is not None:
        return seguimiento.listar_regatistas(motor,texto,id_club,fecha,**filtros)
    return queries.buscar_deportistas(motor, texto, id_club=id_club, limite=501)


def cargar_ficha(motor, dni, fecha):
    ficha = queries.obtener_ficha_deportista(motor, dni, fecha_referencia=fecha)
    if ficha is None:
        return None
    return {
        "ficha": ficha,
        "mediciones": [r for r in queries.consultar_historial_antropometrico(motor, dni)
                       if r["fecha"] <= fecha],
        "resultados": queries.consultar_resultados_deportista(
            motor, dni, fecha_referencia=fecha
        ),
        "trayectoria": queries.consultar_trayectoria_deportista(
            motor, dni, fecha_referencia=fecha
        ),
        "informes": informes.listar_informes(motor, dni, fecha_referencia=fecha),
    }


def agrupar_equipos(filas, fecha):
    """Agrupa las filas por miembro sin mostrar IDs internos al usuario."""
    equipos = {}
    for fila in filas:
        clave = fila["id_unidad"]
        if clave not in equipos:
            estado = ("Prevista" if fila["fecha_inicio"] > fecha
                      else "Activa" if fila["activa"] else "Finalizada")
            equipos[clave] = {
                "Clase": fila["clase"], "Inicio": fila["fecha_inicio"],
                "Fin": fila["fecha_fin"], "Estado": estado, "Miembros": [],
            }
        rol = {"Patron": "Patrón", "Tripulante": "Tripulante"}.get(fila["rol"], "Sin rol")
        equipos[clave]["Miembros"].append(
            f'{fila["nombre_miembro"]} {fila["apellidos_miembro"]} ({rol})'
        )
    return [{**equipo, "Miembros": " · ".join(equipo["Miembros"])}
            for equipo in equipos.values()]


def cargar_clases(motor):
    return queries.listar_clases(motor)


def cargar_candidatos(motor, filtros, fecha):
    return queries.buscar_candidatos(
        motor, fecha_referencia=fecha, limite=501, **filtros
    )


def comparar(motor, documentos, fecha):
    return queries.comparar_deportistas(motor, documentos, fecha_referencia=fecha)


def cargar_historiales_comparacion(motor, documentos, fecha):
    return antropometria.historiales_para_comparar(motor, documentos, fecha)


def cargar_clases_comparacion(motor, documentos, fecha):
    return antropometria.clases_para_comparar(motor, documentos, fecha)


def cargar_federaciones(motor):
    return queries.listar_federaciones(motor)
