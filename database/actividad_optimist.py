"""Actividad observada de las unidades abiertas de Optimist, en dos lecturas."""
from sqlalchemy import Date, text


def cargar_en_conexion(conexion, fecha):
    unidades = [dict(r) for r in conexion.execute(text('''
        SELECT u.id_unidad,u.fecha_inicio,u.fecha_fin,fp.dni_deportista AS dni,
               fp.rol,d.nombre,d.apellidos,d.fecha_nacimiento,
               c.id_club,c.nombre AS club,f.id_federacion,f.nombre AS federacion
        FROM public.unidad_competitiva u
        JOIN public.clase cl ON cl.id_clase=u.id_clase
        LEFT JOIN public.forma_parte fp ON fp.id_unidad=u.id_unidad
        LEFT JOIN public.deportista d ON d.dni=fp.dni_deportista
        LEFT JOIN public.club c ON c.id_club=d.id_club
        LEFT JOIN public.federacion_autonomica f ON f.id_federacion=c.id_federacion
        WHERE LOWER(TRIM(cl.nombre))='optimist' AND u.fecha_fin IS NULL
          AND u.fecha_inicio<=:fecha
        ORDER BY u.id_unidad,fp.dni_deportista
    ''').columns(fecha_inicio=Date(),fecha_fin=Date(),fecha_nacimiento=Date()),
        {'fecha':fecha}).mappings()]
    if not unidades:
        return {'unidades':[],'resultados':[]}
    resultados = [dict(r) for r in conexion.execute(text('''
        WITH personas AS (
            SELECT DISTINCT fp.dni_deportista
            FROM public.forma_parte fp
            JOIN public.unidad_competitiva u ON u.id_unidad=fp.id_unidad
            JOIN public.clase cl ON cl.id_clase=u.id_clase
            WHERE LOWER(TRIM(cl.nombre))='optimist' AND u.fecha_fin IS NULL
              AND u.fecha_inicio<=:fecha
        )
        SELECT fp.dni_deportista AS dni,u.id_unidad,co.id_competicion,
               co.nombre AS competicion,co.fecha_inicio,co.fecha_fin,
               cl.nombre AS clase
        FROM personas d
        JOIN public.forma_parte fp ON fp.dni_deportista=d.dni_deportista
        JOIN public.unidad_competitiva u ON u.id_unidad=fp.id_unidad
        JOIN public.participa_en pe ON pe.id_unidad=u.id_unidad
        JOIN public.competicion co ON co.id_competicion=pe.id_competicion
        JOIN public.clase cl ON cl.id_clase=co.id_clase
        WHERE co.fecha_fin<=:fecha AND co.id_clase=u.id_clase
          AND u.fecha_inicio<=co.fecha_inicio
          AND (u.fecha_fin IS NULL OR u.fecha_fin>=co.fecha_fin)
        ORDER BY fp.dni_deportista,co.fecha_inicio,co.id_competicion,u.id_unidad
    ''').columns(fecha_inicio=Date(),fecha_fin=Date()),{'fecha':fecha}).mappings()]
    return {'unidades':unidades,'resultados':resultados}
