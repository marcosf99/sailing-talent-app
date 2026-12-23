"""Exploración descriptiva del historial; no estima talento ni éxito futuro."""
from datetime import date,timedelta
from sqlalchemy import Date, text, bindparam
from database import queries
from services.indice_resultados import coeficiente_sql, PESO_MEJOR, PESO_MEDIA, REFUERZO_TOP10


def listar_regatistas(engine, busqueda='', id_club=None, fecha=None, *,
                     clase=None, nacimiento='Todos', anio_min=None, anio_max=None,
                     nivel=None, sexo=None, limite=501, clases=(), solo_activas=False,
                     desde_resultados=None, orden='Resultados ponderados', objetivo='Explorar trayectorias'):
    fecha = queries._fecha(fecha)
    objetivos={'Explorar trayectorias':None,
        'Resultados destacados':'(r.top10_nacionales>0 OR r.top10_internacionales>0)',
        'Experiencia internacional':'r.internacionales>0',
        'Completar perfiles':'(r.top10_nacionales>0 OR r.top10_internacionales>0 OR t.mejora_puestos>0)',
        'Mejora de puestos':'t.mejora_puestos>0'}
    if objetivo not in objetivos:raise ValueError('Selecciona un objetivo deportivo válido.')
    parametros = dict(busqueda=queries._patron(busqueda), fecha=fecha,
                      **queries._paginacion(limite,0))
    condiciones = ["""(LOWER(d.nombre || ' ' || d.apellidos) LIKE LOWER(:busqueda) ESCAPE '!'
        OR LOWER(COALESCE(c.nombre,'')) LIKE LOWER(:busqueda) ESCAPE '!')"""]
    if id_club is not None:
        if type(id_club) is not int or id_club <= 0:
            raise ValueError('Selecciona un club válido.')
        condiciones.append('d.id_club=:club'); parametros['club']=id_club
    if sexo not in (None, 'Femenino', 'Masculino', 'Sin registrar'):
        raise ValueError('Selecciona un filtro de sexo válido.')
    if sexo == 'Sin registrar':
        condiciones.append('d.sexo IS NULL')
    elif sexo is not None:
        condiciones.append('d.sexo=:sexo'); parametros['sexo']=sexo
    if not isinstance(clases,(list,tuple)) or any(not isinstance(v,str) or not v.strip() for v in clases):
        raise ValueError('Selecciona clases válidas.')
    if type(solo_activas) is not bool:
        raise ValueError('Indica si se filtran clases activas.')
    if clase and clases:
        raise ValueError('Utiliza un único filtro de clases.')
    elegidas=tuple(dict.fromkeys(clases or ([clase] if clase else [])))
    if elegidas:
        condiciones.append("""(SELECT COUNT(DISTINCT cc.nombre) FROM public.forma_parte fpc
            JOIN public.unidad_competitiva uc ON uc.id_unidad=fpc.id_unidad
            JOIN public.clase cc ON cc.id_clase=uc.id_clase
            JOIN public.participa_en pc ON pc.id_unidad=uc.id_unidad
            JOIN public.competicion ec ON ec.id_competicion=pc.id_competicion AND ec.id_clase=uc.id_clase
            WHERE fpc.dni_deportista=d.dni AND cc.nombre IN :clases
              AND uc.fecha_inicio<=:fecha AND ec.fecha_inicio<=:fecha"""+
            (" AND (uc.fecha_fin IS NULL OR uc.fecha_fin>=:fecha)" if solo_activas or clase else "")+") = :numero_clases")
        parametros['clases']=elegidas
        parametros['numero_clases']=len(elegidas)
    if desde_resultados is not None:
        if type(desde_resultados) is not date or desde_resultados>fecha:
            raise ValueError('Indica un inicio de periodo válido.')
        parametros['desde_resultados']=desde_resultados
    ordenes={
        'Mejora de puestos':'t.mejora_puestos DESC NULLS LAST,r.indice_resultados DESC NULLS LAST,d.dni',
        'Resultados ponderados': 'COALESCE(r.indice_resultados,0) DESC, COALESCE(r.mejor_valor,0) DESC, r.mejor_internacional ASC NULLS LAST, r.mejor_nacional ASC NULLS LAST, r.mejor_autonomico ASC NULLS LAST, r.ultima_regata DESC NULLS LAST, d.dni',
        'Actividad reciente':'r.ultima_regata DESC NULLS LAST,d.apellidos,d.nombre,d.dni',
        'Participaciones nacionales e internacionales':'(COALESCE(r.nacionales,0)+COALESCE(r.internacionales,0)) DESC,d.apellidos,d.nombre,d.dni',
        'Nombre':'d.apellidos,d.nombre,d.dni',
        'Nacimiento pendiente':'CASE WHEN d.fecha_nacimiento IS NULL THEN 0 ELSE 1 END,d.apellidos,d.nombre,d.dni',
    }
    if orden not in ordenes:raise ValueError('Selecciona un orden válido.')
    if nacimiento not in ('Todos','Pendiente','Conocido'):
        raise ValueError('Selecciona un filtro de nacimiento válido.')
    if nacimiento!='Todos':
        condiciones.append('d.fecha_nacimiento IS '+('NULL' if nacimiento=='Pendiente' else 'NOT NULL'))
    for anio in (anio_min,anio_max):
        if anio is not None and (type(anio) is not int or not 1900<=anio<=fecha.year):
            raise ValueError('Indica años de nacimiento válidos para la fecha consultada.')
    if anio_min is not None and anio_max is not None and anio_min>anio_max:
        raise ValueError('El año mínimo no puede superar al máximo.')
    if anio_min is not None:
        condiciones.append('d.fecha_nacimiento>=:desde');parametros['desde']=date(anio_min,1,1)
    if anio_max is not None:
        condiciones.append('d.fecha_nacimiento<=:hasta');parametros['hasta']=date(anio_max,12,31)
    if nivel:
        if nivel not in ('Autonomico','Nacional','Internacional'):
            raise ValueError('Selecciona un nivel válido.')
        condiciones.append('EXISTS (SELECT 1 FROM resultados rn WHERE rn.dni_deportista=d.dni AND rn.nivel=:nivel)')
        parametros['nivel']=nivel
    if objetivos[objetivo]:condiciones.append(objetivos[objetivo])
    dialecto=getattr(getattr(engine,'dialect',None),'name','postgresql')
    simulada=('COALESCE(d.fecha_nacimiento_simulada,FALSE)' if dialecto=='sqlite' else
        "COALESCE((to_jsonb(d)->>'fecha_nacimiento_simulada')::boolean,FALSE)")
    if objetivo=='Completar perfiles':
        parametros['corte_datos']=fecha-timedelta(days=365)
        condiciones.append('(d.fecha_nacimiento IS NULL OR '+simulada+' OR m.fecha IS NULL OR m.simulado OR m.altura IS NULL OR it.fecha_ultimo_informe IS NULL OR m.fecha<:corte_datos OR it.fecha_ultimo_informe<:corte_datos)')
    coeficiente, pesos_clase = coeficiente_sql()
    parametros.update(pesos_clase)
    parametros.update(indice_peso_mejor=PESO_MEJOR,indice_peso_media=PESO_MEDIA,indice_top10=REFUERZO_TOP10)
    elegible="CASE WHEN valor>0 AND (hay_superiores=0 OR nivel IN ('Nacional','Internacional')) THEN valor END"
    sql = ("""
        WITH resultados AS (
            SELECT fp.dni_deportista, co.id_competicion, co.nivel, co.fecha_inicio,cr.nombre AS clase,
                   MIN(p.posicion_general) AS puesto, MAX(COALESCE(co.fecha_fin,co.fecha_inicio)) AS fecha_fin,
                   MIN(COALESCE(fp.rol,'Sin confirmar')) AS rol_min,MAX(COALESCE(fp.rol,'Sin confirmar')) AS rol_max,
                   MAX("""+coeficiente+""") AS coeficiente_clase
            FROM public.forma_parte fp
            JOIN public.participa_en p ON p.id_unidad=fp.id_unidad
            JOIN public.competicion co ON co.id_competicion=p.id_competicion
            JOIN public.clase cr ON cr.id_clase=co.id_clase
            WHERE co.fecha_inicio<=:fecha"""+
            (" AND cr.nombre IN :clases" if elegidas else "")+
            (" AND co.fecha_inicio>=:desde_resultados" if desde_resultados is not None else "")+"""
            GROUP BY fp.dni_deportista, co.id_competicion, co.nivel, co.fecha_inicio,cr.nombre
        ), valorados AS (
            SELECT *, CASE WHEN puesto>0 THEN
                (CASE nivel WHEN 'Internacional' THEN 1000.0 WHEN 'Nacional' THEN 100.0
                 WHEN 'Autonomico' THEN 10.0 ELSE 0 END) * coeficiente_clase
                 * (CASE WHEN nivel IN ('Nacional','Internacional') AND puesto<=10 THEN :indice_top10 ELSE 1.0 END)
                 / SQRT(puesto) ELSE 0 END AS valor
            FROM resultados
        ), ordenados AS (
            SELECT *, MAX(CASE WHEN nivel IN ('Nacional','Internacional') AND valor>0 THEN 1 ELSE 0 END)
                OVER (PARTITION BY dni_deportista) AS hay_superiores
            FROM valorados
        ), resumen AS (
            SELECT dni_deportista, COUNT(*) AS participaciones,
                SUM(CASE WHEN nivel='Nacional' THEN 1 ELSE 0 END) AS nacionales,
                SUM(CASE WHEN nivel='Internacional' THEN 1 ELSE 0 END) AS internacionales,
                SUM(CASE WHEN nivel='Nacional' AND puesto<=10 THEN 1 ELSE 0 END) AS top10_nacionales,
                SUM(CASE WHEN nivel='Internacional' AND puesto<=10 THEN 1 ELSE 0 END) AS top10_internacionales,
                MIN(CASE WHEN nivel='Nacional' THEN puesto END) AS mejor_nacional,
                MIN(CASE WHEN nivel='Internacional' THEN puesto END) AS mejor_internacional,
                MIN(CASE WHEN nivel='Autonomico' THEN puesto END) AS mejor_autonomico,
                MAX(fecha_inicio) AS ultima_regata,
                MAX("""+elegible+""") AS mejor_valor,
                COALESCE(MAX("""+elegible+""")*:indice_peso_mejor+
                    AVG("""+elegible+""")*:indice_peso_media,0) AS indice_resultados,
                COUNT("""+elegible+""") AS resultados_valorados
            FROM ordenados GROUP BY dni_deportista
        ), primeros_registros AS (
            SELECT fp.dni_deportista,cl.nombre AS clase,MIN(co.fecha_inicio) AS primera_clase
            FROM public.forma_parte fp JOIN public.participa_en p ON p.id_unidad=fp.id_unidad
            JOIN public.competicion co ON co.id_competicion=p.id_competicion
            JOIN public.clase cl ON cl.id_clase=co.id_clase
            WHERE co.fecha_inicio<=:fecha GROUP BY fp.dni_deportista,cl.nombre
        ), cronologia AS (
            SELECT *,rol_min AS rol_tendencia,
                COUNT(*) OVER (PARTITION BY dni_deportista,clase,nivel,rol_min) AS evidencia_grupo,
                ROW_NUMBER() OVER (PARTITION BY dni_deportista,clase,nivel,rol_min
                ORDER BY fecha_inicio DESC,id_competicion DESC) AS reciente
            FROM resultados WHERE puesto>0 AND rol_min=rol_max AND rol_min IN ('Patron','Tripulante')
        ), comparables AS (
            SELECT dni_deportista,clase,nivel,rol_tendencia,MAX(evidencia_grupo) AS evidencia_grupo,
                MIN(fecha_inicio) AS inicio_tendencia,MAX(fecha_inicio) AS fin_tendencia,
                MAX(fecha_inicio) AS ultima,
                AVG(CASE WHEN reciente<=2 THEN puesto*1.0 END) AS media_reciente,
                AVG(CASE WHEN reciente>2 THEN puesto*1.0 END) AS media_anterior
            FROM cronologia WHERE reciente<=4 GROUP BY dni_deportista,clase,nivel,rol_tendencia
            HAVING COUNT(*)=4 AND MIN(CASE WHEN reciente<=2 THEN fecha_inicio END)>
                MAX(CASE WHEN reciente>2 THEN fecha_fin END)
        ), tendencias AS (
            SELECT *,media_anterior-media_reciente AS mejora_puestos,
                ROW_NUMBER() OVER (PARTITION BY dni_deportista ORDER BY CASE WHEN media_anterior>media_reciente THEN 0 ELSE 1 END,ultima DESC,
                    CASE nivel WHEN 'Internacional' THEN 0 WHEN 'Nacional' THEN 1 ELSE 2 END,clase,rol_tendencia) AS preferencia
            FROM comparables
        ), mediciones AS (
            SELECT dni_deportista,fecha,altura,simulado,ROW_NUMBER() OVER (PARTITION BY dni_deportista ORDER BY simulado ASC,fecha DESC,id_registro DESC) AS orden
            FROM public.registro_antropometrico WHERE fecha<=:fecha
        ), informes_tecnicos AS (
            SELECT dni_deportista,MAX(fecha) AS fecha_ultimo_informe FROM public.informe
            WHERE fecha<=:fecha GROUP BY dni_deportista
        ), clases AS (
            SELECT fp.dni_deportista,
                STRING_AGG(DISTINCT cl.nombre, ', ' ORDER BY cl.nombre) AS clases_navegadas,
                STRING_AGG(DISTINCT cl.nombre, ', ' ORDER BY cl.nombre)
                    FILTER (WHERE u.fecha_fin IS NULL OR u.fecha_fin>=:fecha) AS clases_activas
            FROM public.forma_parte fp
            JOIN public.unidad_competitiva u ON u.id_unidad=fp.id_unidad
            JOIN public.clase cl ON cl.id_clase=u.id_clase
            WHERE u.fecha_inicio<=:fecha
            GROUP BY fp.dni_deportista
        )
        SELECT d.dni,d.nombre,d.apellidos,d.fecha_nacimiento,"""+simulada+""" AS fecha_nacimiento_simulada,d.sexo,d.id_club,
            c.nombre AS club,c.id_federacion,f.nombre AS federacion,cl.clases_activas,cl.clases_navegadas,
            COALESCE(r.participaciones,0) AS participaciones,
            COALESCE(r.nacionales,0) AS nacionales,COALESCE(r.internacionales,0) AS internacionales,
            COALESCE(r.top10_nacionales,0) AS top10_nacionales,COALESCE(r.top10_internacionales,0) AS top10_internacionales,
            t.clase AS clase_tendencia,t.nivel AS nivel_tendencia,t.media_anterior,t.media_reciente,t.mejora_puestos,
            t.rol_tendencia,t.inicio_tendencia,t.fin_tendencia,t.evidencia_grupo,h.primera_clase,
            m.fecha AS fecha_ultima_medicion,m.simulado AS medicion_simulada,m.altura,it.fecha_ultimo_informe,
            r.mejor_nacional,r.mejor_internacional,r.mejor_autonomico,r.ultima_regata,
            COALESCE(r.indice_resultados,0) AS indice_resultados,COALESCE(r.mejor_valor,0) AS mejor_valor,
            COALESCE(r.resultados_valorados,0) AS resultados_valorados
        FROM public.deportista d
        LEFT JOIN public.club c ON c.id_club=d.id_club
        LEFT JOIN public.federacion f ON f.id_federacion=c.id_federacion
        LEFT JOIN resumen r ON r.dni_deportista=d.dni
        LEFT JOIN tendencias t ON t.dni_deportista=d.dni AND t.preferencia=1
        LEFT JOIN primeros_registros h ON h.dni_deportista=d.dni AND h.clase=t.clase
        LEFT JOIN mediciones m ON m.dni_deportista=d.dni AND m.orden=1
        LEFT JOIN informes_tecnicos it ON it.dni_deportista=d.dni
        LEFT JOIN clases cl ON cl.dni_deportista=d.dni
        WHERE """+' AND '.join(condiciones)+"""
        ORDER BY """+ordenes[orden]+""" LIMIT :limite OFFSET :desplazamiento
    """)
    consulta=text(sql)
    if elegidas:consulta=consulta.bindparams(bindparam('clases',expanding=True))
    with engine.connect() as c:
        return [dict(r) for r in c.execute(consulta.columns(
            fecha_nacimiento=Date(),ultima_regata=Date(),fecha_ultima_medicion=Date(),fecha_ultimo_informe=Date(),
            inicio_tendencia=Date(),fin_tendencia=Date(),primera_clase=Date()),parametros).mappings()]


def senales_observacion(persona):
    """Compatibilidad con las tarjetas: motivos calculados, sin guardar etiquetas."""
    from services.progresion import explicar_seguimiento
    return explicar_seguimiento(persona)['motivos']


def serie_puestos(resultados, fecha, *, desde=None, clases=()):
    """Deduplica y filtra antes de representar; no mezcla clases ni niveles."""
    eventos={}
    for r in resultados:
        f=r['fecha_inicio']
        if f>fecha or desde is not None and f<desde or clases and r['clase'] not in clases:continue
        puesto=r.get('posicion_general',r.get('puesto'))
        if puesto is None or puesto<=0:continue
        clave=r.get('id_competicion') or (r['competicion'],f,r['clase'],r['nivel'])
        if clave not in eventos or puesto<eventos[clave]['puesto']:
            eventos[clave]=dict(competicion=r['competicion'],fecha=f,clase=r['clase'],nivel=r['nivel'],puesto=puesto)
    return sorted(eventos.values(),key=lambda r:(r['fecha'],r['clase'],r['nivel'],r['competicion']))


def resumen_deportivo(resultados, fecha):
    """Una competición por clase y temporada, separando niveles y sin sumar puntos."""
    eventos={}
    for r in resultados:
        if r['fecha_inicio']>fecha:
            continue
        clave=(r.get('id_competicion') or (r['competicion'],r['fecha_inicio'],r['clase']))
        anterior=eventos.get(clave)
        if anterior is None or (r.get('posicion_general') is not None and
                (anterior.get('posicion_general') is None or r['posicion_general']<anterior['posicion_general'])):
            eventos[clave]=r
    grupos={}
    for r in eventos.values():
        clave=(r['fecha_inicio'].year,r['clase'],r.get('nivel') or 'Sin nivel')
        g=grupos.setdefault(clave,dict(temporada=clave[0],clase=clave[1],nivel=clave[2],
            regatas=0,mejor_puesto=None,podios=0,ultima_regata=r['fecha_inicio']))
        g['regatas']+=1
        puesto=r.get('posicion_general')
        if puesto is not None:
            g['mejor_puesto']=puesto if g['mejor_puesto'] is None else min(g['mejor_puesto'],puesto)
            g['podios']+=puesto<=3
        g['ultima_regata']=max(g['ultima_regata'],r['fecha_inicio'])
    return sorted(grupos.values(),key=lambda g:(-g['temporada'],g['clase'],g['nivel']))
