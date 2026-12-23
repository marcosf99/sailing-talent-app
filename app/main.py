"""Inicio: python -m streamlit run app/main.py [-- --db-provider supabase]."""
import argparse
from calendar import monthrange
from datetime import date
from pathlib import Path
import os
import sys
from time import monotonic

# Streamlit ejecuta app/main.py; añadir la raíz permite importar app y database.
RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import pandas as pd
import altair as alt
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from app import acceso
from app import programas
from app import datos, candidatos, gestion_deportistas, antropometria, unidades_competitivas, informes, importaciones, revision_participantes
from services import edad_clases
from services.indice_resultados import VERSION_INDICE
from app import consulta_informes, evolucion as graficos_evolucion
from app import exploracion_regatistas
from app import bandeja_prioridades,seguimiento_deportivo
from app import trayectoria_visual
from app import inicio


st.set_page_config(page_title="Sailing Talent", page_icon="⛵", layout="wide")


@st.cache_resource(show_spinner=False)
def motor(proveedor):
    # Se comparte el pool de conexiones, nunca una sesión SQLAlchemy.
    return datos.crear_motor_lectura(proveedor)


def lectura(clave, funcion, *argumentos, **opciones):
    # Datos personales únicamente en la sesión del navegador; caducidad 60 s.
    cache = st.session_state.setdefault("lecturas", {})
    ahora = monotonic()
    for antigua in list(cache):
        if ahora - cache[antigua][0] >= 60:
            del cache[antigua]
    if clave not in cache:
        if len(cache) >= 40:
            cache.clear()
        cache[clave] = (ahora, funcion(*argumentos, **opciones))
    return cache[clave][1]


def revisar_cierres_por_edad(proveedor):
    """Comprobar el día real, independientemente de la fecha histórica de consulta."""
    clave = 'edad_revisada_' + proveedor
    avisos = 'edad_incidencias_' + proveedor
    criterio=(date.today(),tuple(sorted(edad_clases.EDADES_MAXIMAS.items())))
    if st.session_state.get(clave) != criterio:
        try:
            pendientes = edad_clases.pendientes_por_edad(motor(proveedor))
            if pendientes:
                resultado = edad_clases.cerrar_en_proveedor(proveedor)
                st.session_state[avisos] = resultado['incidencias']
                if resultado['cerradas']:
                    st.session_state['lecturas'] = {}
            else:
                st.session_state[avisos] = []
            st.session_state[clave] = criterio
        except (SQLAlchemyError, KeyError, OSError):
            st.warning('No se pudieron comprobar los cierres por edad de Optimist e ILCA 4. Revisa la conexión.')
            return
    for aviso in st.session_state.get(avisos, []):
        st.warning(aviso)


def valor(numero, sufijo=""):
    return "—" if numero is None else f"{numero:g}{sufijo}"


def tabla(filas, columnas):
    marco = pd.DataFrame(filas).reindex(columns=list(columnas)).rename(columns=columnas)
    for col in marco:
        if col in ("Puesto general", "Puesto categoría"):
            marco[col] = pd.to_numeric(marco[col], errors="coerce").astype("Int64")
        elif col in ("Puntos", "Altura (cm)", "Peso (kg)", "Envergadura (cm)", "Grasa corporal (%)"):
            marco[col] = pd.to_numeric(marco[col], errors="coerce")
    st.dataframe(marco, hide_index=True, width="stretch")
    return marco


def evolucion(filas, trayectoria=(), persona=None, fecha=None):
    st.subheader("Evolución física")
    if not filas:
        st.info("No hay mediciones registradas hasta la fecha de consulta.")
        return
    columnas = {
        "fecha": "Fecha", "altura": "Altura (cm)", "peso": "Peso (kg)",
        "envergadura": "Envergadura (cm)", "porcentaje_graso": "Grasa corporal (%)",
        "talla_camiseta": "Talla de camiseta",
        "simulado": "Medición simulada",
    }
    if any(r.get('simulado') for r in filas):st.warning('Hay mediciones antropométricas simuladas: no describen el físico real del deportista.')
    marco = tabla(filas, columnas)
    disponibles = [columnas[campo] for campo in ('altura', 'peso', 'envergadura', 'porcentaje_graso')
                   if marco[columnas[campo]].notna().any()]
    if not disponibles:
        st.info("Las mediciones registradas no contienen valores para representar.")
        return
    indicador = st.selectbox("Indicador", disponibles, key="indicador")
    persona = persona or {}
    conocidos = [{'Fecha': r['fecha'], 'Valor': float(r[campo]), 'Registro': r.get('id_registro', i),
                  'Origen': 'Simulado' if r.get('simulado') else 'Registrado',
                  'Edad al medir': candidatos.edad_en_medicion(persona.get('fecha_nacimiento'), r['fecha'])}
                 for campo, titulo in columnas.items() if titulo == indicador
                 for i, r in enumerate(filas) if r.get(campo) is not None]
    serie = pd.DataFrame(conocidos).sort_values(['Fecha','Origen', 'Registro'],ascending=[True,False,True]).drop_duplicates('Fecha', keep='last')
    grafico = alt.Chart(serie).mark_line(point=True).encode(
        x=alt.X('Fecha:T', axis=alt.Axis(format='%d/%m/%Y', tickCount=6, labelOverlap=True)),
        y=alt.Y('Valor:Q', title=indicador, scale=alt.Scale(zero=False)),
        tooltip=[alt.Tooltip('Fecha:T', format='%d/%m/%Y'), 'Edad al medir:N','Origen:N', alt.Tooltip('Valor:Q', title=indicador)])
    marcas = graficos_evolucion.marcas(persona, trayectoria, fecha or date.today(),
        f"{persona.get('nombre', '')} {persona.get('apellidos', '')}".strip())
    st.altair_chart(graficos_evolucion.con_clases(grafico, marcas).properties(height=320), use_container_width=True)
    if marcas:
        st.caption('Las líneas discontinuas señalan el primer inicio registrado en cada clase adicional. Pasa el cursor para ver fecha y edad; no implican abandonar la clase anterior.')
    if len(serie) == 1:
        st.caption('Con una sola medición se muestra un punto, sin estimar una evolución.')
    st.caption("Valores registrados; si hay varias mediciones en un día, se muestra la última.")


def configuracion():
    argumentos = argparse.ArgumentParser(add_help=False)
    argumentos.add_argument("--db-provider", choices=["supabase", "cloudsql"])
    args, _ = argumentos.parse_known_args()
    inicial = args.db_provider or os.getenv("DB_PROVIDER", "supabase").strip().lower()
    opciones = ["supabase", "cloudsql"]
    if inicial not in opciones:
        inicial = "supabase"

    with st.expander('Ajustes de consulta'):
        conexion, calendario, acciones = st.columns([1, 1, 1])
        proveedor = conexion.selectbox(
            "Base de datos", opciones, index=opciones.index(inicial),
            format_func=lambda p: "Supabase" if p == "supabase" else "Google Cloud SQL",
            key="proveedor",
        )
        fecha = calendario.date_input(
            "Fecha de consulta", value=date.today(), min_value=date(1900, 1, 1),
            max_value=date.today(), help="Edad, mediciones y resultados se consultan hasta esta fecha.",
        )
        if acciones.button("Actualizar datos", width="stretch"):
            st.session_state["lecturas"] = {}
            st.session_state.pop('edad_revisada_' + proveedor, None)
        if proveedor == "cloudsql":
            st.caption("Mantén Cloud SQL Auth Proxy abierto en el puerto configurado.")
    st.caption(f'{"Supabase" if proveedor == "supabase" else "Google Cloud SQL"} · Consulta hasta el {fecha.strftime("%d/%m/%Y")}')

    # Evita conservar selecciones y registros de otro proveedor.
    if st.session_state.get("proveedor_anterior") != proveedor:
        st.session_state["lecturas"] = {}
        for clave in ("regatista", "club", "indicador", "criterios", "consulta_filtros", "filtros_candidatos_aplicados",
                      "comparar_seleccion", "comparar_indicador", "comparar_eje", "cand_clase", "cand_sexo",
                      "cand_usar_edad", "cand_edad_min", "cand_edad_max", "cand_usar_altura", "cand_altura"):
            st.session_state.pop(clave, None)
        for clave in list(st.session_state):
            if clave.startswith(("trayectoria_visual_", "plan_", "olimpica_", "programas_", "gestion_", "antropo_", "unidades_", "informes_", "importacion_", "revision_", "consulta_informe_", "comparar_informe_", "trans_", "calidad_", "pendientes_", "consulta_filtro_")):
                st.session_state.pop(clave, None)
        st.session_state.pop('consulta_ficha_directa',None)
        st.session_state["proveedor_anterior"] = proveedor

    if st.session_state.get("fecha_anterior") != fecha:
        st.session_state.pop("comparar_seleccion", None)
        for clave in ('consulta_filtros','consulta_filtro_cohorte','consulta_filtro_anio_min','consulta_filtro_anio_max'):
            st.session_state.pop(clave,None)
        for clave in list(st.session_state):
            if clave.startswith(('trans_','olimpica_')):
                st.session_state.pop(clave, None)
        st.session_state["fecha_anterior"] = fecha
    return proveedor, fecha


def cambiar_objetivo_consulta():
    if st.session_state.get('consulta_objetivo')=='Mejora de puestos':
        st.session_state['consulta_orden']='Mejora de puestos'
    elif st.session_state.get('consulta_orden')=='Mejora de puestos':
        st.session_state['consulta_orden']='Resultados ponderados'


def pagina_consulta():
    st.title("Sailing Talent")
    st.write("Consulta de regatistas y seguimiento de su trayectoria deportiva.")
    st.caption('Encuentra perfiles para observar, revisa sus evidencias y estudia su posible transición de clase.')
    objetivo=st.radio('¿A quién quieres observar?',
        ['Explorar trayectorias','Resultados destacados','Completar perfiles','Mejora de puestos','Experiencia internacional'],
        horizontal=True,key='consulta_objetivo',on_change=cambiar_objetivo_consulta)
    explicaciones={
        'Explorar trayectorias':'Elige una clase o busca un regatista. Las clases marcadas se combinan con Y.',
        'Resultados destacados':'Al menos un top 10 nacional o internacional en el periodo y las clases de resultados seleccionadas.',
        'Completar perfiles':'Top 10 nacionales o internacionales o mejora de puestos, con nacimiento por verificar, antropometría incompleta o informe técnico pendiente. La prioridad usa los resultados, sin dar por verificados los nacimientos simulados.',
        'Mejora de puestos':'Compara las dos regatas más recientes con las dos anteriores de la misma clase, nivel y rol. Se requieren cuatro resultados y periodos sin solapamiento. No exige un top 10.',
        'Experiencia internacional':'Perfiles con resultados internacionales en el periodo y las clases de resultados seleccionadas.'}
    st.caption(explicaciones[objetivo])

    proveedor, fecha = PROVEEDOR, FECHA

    try:
        conexion = motor(proveedor)
        with st.spinner("Consultando clubes…"):
            clubes = lectura((proveedor, "clubes"), datos.cargar_clubes, conexion)
            clases = lectura((proveedor, "clases"), datos.cargar_clases, conexion)
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error("No se pudo conectar con la base seleccionada. Revisa su configuración en .env y la conexión a Internet.")
        if proveedor == "cloudsql":
            st.info("Comprueba que el proxy esté abierto. Si tu red lo bloquea, utiliza la conexión móvil que funcionó en las pruebas.")
        st.stop()

    etiquetas_club = {c["id_club"]: f'{c["nombre"]} · {c["federacion"]}' for c in clubes}
    preferidas=['Optimist','ILCA 4','ILCA 6','ILCA 7','420','470','29er','49er']
    catalogo={cl['nombre'] for cl in clases}
    opciones=[v for v in preferidas if v in catalogo]+sorted(catalogo-set(preferidas))
    seleccion=st.segmented_control('Clases en las que ha navegado o navega',opciones,
        selection_mode='multi',key='consulta_clases',
        help='Se exigen regatas registradas en TODAS las clases marcadas (AND), hasta la fecha de consulta. Esta comprobación usa todo el historial; el periodo elegido se usa para ordenar los resultados. En Solo clases activas, deben tenerlas todas activas. Sin selección no se restringe por clase.')
    if len(seleccion or ())>1:
        st.caption('Debe cumplir todas las clases: '+' Y '.join(seleccion)+'.')
    ambito=st.radio('Trayectoria de clases',['Toda la trayectoria','Solo clases activas'],horizontal=True,key='consulta_ambito_clases')
    a,b=st.columns(2)
    periodo=a.selectbox('Periodo de resultados',['Todo el historial','Últimos 5 años','Últimos 24 meses','Año de consulta'],key='consulta_periodo',
        help='Durante las pruebas se utiliza todo el historial por defecto, incluidas las temporadas 21/22 y 22/23. Siempre se excluyen regatas posteriores a la fecha de consulta.')
    orden=b.selectbox('Ordenar exploración',['Resultados ponderados','Actividad reciente',
        'Participaciones nacionales e internacionales','Mejora de puestos','Nombre','Nacimiento pendiente'],key='consulta_orden')
    anos=5 if periodo=='Últimos 5 años' else 2
    desde=(date(fecha.year-anos,fecha.month,min(fecha.day,monthrange(fecha.year-anos,fecha.month)[1])) if periodo in ('Últimos 24 meses','Últimos 5 años')
        else date(fecha.year,1,1) if periodo=='Año de consulta' else None)
    with st.expander('Más filtros: nombre, club, sexo y edad'):
        with st.form("buscar_regatistas"):
            izquierda, derecha = st.columns(2)
            with izquierda:
                texto = st.text_input("Nombre, apellidos o club", placeholder="Ej.: Alba o Portosín")
            with derecha:
                club = st.selectbox(
                    "Club", [None] + list(etiquetas_club),
                    format_func=lambda c: "Todos los clubes" if c is None else etiquetas_club[c], key="club",
                )
            a,b,c=st.columns(3)
            sexo=a.selectbox('Sexo',[None,'Femenino','Masculino','Sin registrar'],
                format_func=lambda v:v or 'Todos',key='consulta_filtro_sexo')
            nacimiento=b.selectbox('Fecha de nacimiento',['Todos','Pendiente','Conocido'],key='consulta_filtro_nacimiento')
            nivel=c.selectbox('Con resultados de nivel',[None,'Autonomico','Nacional','Internacional'],
                format_func=lambda v:('Autonómico' if v=='Autonomico' else v) or 'Cualquier nivel',key='consulta_filtro_nivel')
            cohorte=st.checkbox('Filtrar por año de nacimiento',key='consulta_filtro_cohorte')
            a,b=st.columns(2)
            anio_min=a.number_input('Año de nacimiento desde',min_value=1900,max_value=fecha.year,
                value=min(2010,fecha.year),step=1,key='consulta_filtro_anio_min')
            anio_max=b.number_input('Año de nacimiento hasta',min_value=1900,max_value=fecha.year,
                value=min(2015,fecha.year),step=1,key='consulta_filtro_anio_max')
            buscar = st.form_submit_button("Buscar", type="primary")
    if buscar:
        if cohorte and (anio_min>anio_max or nacimiento=='Pendiente'):
            st.error('Comprueba los años indicados. Las fichas sin nacimiento no pueden filtrarse por año.');return
        st.session_state["criterios"] = (texto.strip(), club)
        st.session_state['consulta_filtros']=dict(nacimiento=nacimiento,nivel=nivel,sexo=sexo,
            anio_min=int(anio_min) if cohorte else None,anio_max=int(anio_max) if cohorte else None)
        st.session_state.pop("regatista", None)
    criterios = st.session_state.get("criterios", ("", None))
    filtros={k:v for k,v in st.session_state.get('consulta_filtros',{}).items() if k!='clase'}
    filtros.update(clases=tuple(seleccion or ()),solo_activas=ambito=='Solo clases activas',
        desde_resultados=desde,orden=orden,limite=13)
    if objetivo!='Explorar trayectorias':filtros['objetivo']=objetivo
    adicionales=[]
    if criterios[0]:adicionales.append('Búsqueda: '+criterios[0])
    if criterios[1]:adicionales.append(etiquetas_club.get(criterios[1],'Club seleccionado'))
    if filtros.get('sexo'):adicionales.append(filtros['sexo'])
    if filtros.get('nacimiento','Todos')!='Todos':adicionales.append('Nacimiento: '+filtros['nacimiento'])
    if filtros.get('nivel'):adicionales.append('Nivel: '+filtros['nivel'])
    if filtros.get('anio_min') or filtros.get('anio_max'):
        adicionales.append(f"Nacimiento: {filtros.get('anio_min') or '…'}–{filtros.get('anio_max') or '…'}")
    if adicionales:st.caption('Filtros adicionales aplicados: '+' · '.join(adicionales))

    directa=st.session_state.get('consulta_ficha_directa')
    directa=directa if directa and directa[0]==proveedor else None
    if not directa and objetivo=='Explorar trayectorias' and not seleccion and not any(criterios) and not any(filtros.get(k) for k in ('anio_min','nivel','sexo')) and filtros.get('nacimiento','Todos')=='Todos':
        st.info('Selecciona una clase para explorar trayectorias, o busca por nombre, club o año de nacimiento. Para preparar una convocatoria, abre Transición olímpica y comparación.')
        return

    try:
        with st.spinner("Buscando regatistas…"):
            if directa:
                persona=lectura((proveedor,'persona_directa',directa[1]),datos.cargar_persona_directa,conexion,directa[1])
                filas=[persona] if persona else []
                st.caption('Ficha abierta desde la bandeja. Los filtros de búsqueda no restringen esta selección directa.')
                if st.button('Volver a la exploración',key='consulta_salir_directa'):
                    st.session_state.pop('consulta_ficha_directa',None);st.rerun()
            else:
                filas = lectura((proveedor,"explorar",VERSION_INDICE,criterios,fecha,tuple(sorted(filtros.items()))),
                    datos.buscar,conexion,*criterios,fecha,**filtros)
        if not filas:
            st.info('No se han encontrado regatistas con este objetivo y estos filtros. Amplía el periodo, revisa las clases o utiliza Explorar trayectorias.')
            return
        if len(filas) > 12:
            st.info("Se muestran los primeros 12 perfiles del orden deportivo elegido. Selecciona una clase, club o cohorte para acotar la exploración.")
            filas = filas[:12]
        if not directa and desde and not any(p.get('participaciones') for p in filas):
            st.info('Estas fichas no tienen resultados en el periodo elegido. El filtro de clase conserva su trayectoria histórica.')
            st.caption('No hay evidencias en este periodo para establecer un orden deportivo entre estas fichas. Se usa únicamente un desempate técnico estable.')
            st.button('Explorar todo el historial',on_click=lambda: st.session_state.update(consulta_periodo='Todo el historial'))
        st.caption(f"{len(filas)} perfiles en esta selección")
        if not directa:filas=exploracion_regatistas.mostrar_lista(filas,fecha,orden=orden,desde=desde,clases=seleccion)
        personas = {f["dni"]: f for f in filas}
        if st.session_state.get("regatista") not in personas:
            st.session_state.pop("regatista", None)
        dni = st.selectbox(
            "Regatista", list(personas), key="regatista",
            format_func=lambda d: f'{personas[d]["nombre"]} {personas[d]["apellidos"]} · {personas[d]["club"] or "Sin club"} · {d}',
        )
        with st.spinner("Cargando ficha…"):
            contenido = lectura((proveedor, "ficha", dni, fecha), datos.cargar_ficha, conexion, dni, fecha)
        if contenido is None:
            st.info("La ficha ya no está disponible. Pulsa Actualizar datos.")
            return
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error("No se pudo completar la consulta. Prueba con Actualizar datos y comprueba la conexión.")
        return

    p = contenido["ficha"]
    st.subheader(f'{p["nombre"]} {p["apellidos"]}')
    st.write(f'{p["club"] or "Sin club"} · {p["federacion"] or "Sin federación"}')
    nacimiento = p.get("fecha_nacimiento")
    anio_nacimiento = str(nacimiento.year) if nacimiento is not None else "Sin registrar"
    st.caption(f'{p["sexo"] or "Sexo no registrado"} · Edad: {valor(p["edad"] if nacimiento else None, " años")} · Año de nacimiento: {anio_nacimiento} · Clase activa: {p["clases_activas"] or "Sin unidad activa"}')
    if nacimiento is None:
        st.warning('Fecha de nacimiento pendiente: es prioritaria para comparar esta trayectoria por edad.')
    else:
        st.caption('Nacimiento: '+nacimiento.strftime('%d/%m/%Y'))
        if personas[dni].get('fecha_nacimiento_simulada'):
            st.caption('Nacimiento simulado: la edad sirve para ensayos y requiere verificación para una decisión deportiva real.')
    if acceso.puede_editar():
        gestion_deportistas.acceso_edicion(proveedor,dni,PAGINA_GESTION,clave='consulta_editar_ficha')
        a_accion,b_accion=st.columns(2)
        if a_accion.button('Registrar antropometría',key='consulta_ir_antropometria'):
            st.session_state['antropo_ficha_solicitada']=(proveedor,dni)
            st.switch_page(PAGINA_ANTROPOMETRIA)
        if b_accion.button('Añadir informe técnico',key='consulta_ir_informe'):
            st.session_state['informes_ficha_solicitada']=(proveedor,dni)
            st.switch_page(PAGINA_INFORMES)
    seguimiento_deportivo.mostrar(proveedor,conexion,lectura,dni)
    a, b, c = st.columns(3)
    a.metric("Participaciones", p["participaciones"])
    b.metric("Mejor puesto general", valor(p["mejor_puesto"], "º"))
    c.metric("Última altura", valor(p["altura"], " cm"))
    if p["fecha_medicion"]:
        st.caption(f'Última medición: {p["fecha_medicion"].strftime("%d/%m/%Y")}')
        if p.get('medicion_simulada'):st.warning('Antropometría simulada para pruebas: verificar medidas antes de una decisión deportiva.')
    st.caption(f'Información consultada hasta el {fecha.strftime("%d/%m/%Y")}.')

    resumen, resultados, fisico, informes_tecnicos = st.tabs(["Resumen de trayectoria", "Resultados deportivos", "Evolución física", "Informes técnicos"])
    with resumen:
        trayectoria_visual.mostrar(contenido,fecha,simulada=bool(personas[dni].get('fecha_nacimiento_simulada')))
        with st.expander('Detalle de equipos y unidades registradas'):
            historial=datos.agrupar_equipos(contenido['trayectoria'],fecha)
            if historial:st.dataframe(pd.DataFrame(historial),hide_index=True,width='stretch')
            else:st.info('El regatista no tiene unidades competitivas registradas.')
    with resultados:
        exploracion_regatistas.mostrar_evolucion_puestos(contenido,fecha,desde=desde,clases=seleccion)
        exploracion_regatistas.mostrar_desglose(contenido,fecha,desde=desde,clases=seleccion)
        exploracion_regatistas.mostrar_resumen(contenido,fecha)
        st.subheader("Resultados deportivos")
        if contenido["resultados"]:
            tabla([{**r,'edad_en_regata':candidatos.edad_en_medicion(nacimiento,r['fecha_inicio'])}
                   for r in contenido["resultados"]], {
                "competicion": "Competición", "fecha_inicio": "Inicio", "fecha_fin": "Fin",
                "clase": "Clase", "nivel": "Nivel", "localidad": "Localidad",
                "edad_en_regata":"Edad al competir",
                "posicion_general": "Puesto general", "posicion_categoria": "Puesto categoría", "puntos": "Puntos",
            })
            st.caption("En clases dobles, el resultado corresponde al equipo y se comparte entre sus miembros.")
        else:
            st.info("No hay resultados deportivos hasta la fecha de consulta.")
    with fisico:
        evolucion(contenido["mediciones"], contenido['trayectoria'], p, fecha)
    with informes_tecnicos:
        consulta_informes.mostrar_historial(contenido.get('informes', []),
            f'consulta_informe_{proveedor}_{dni}_{fecha.isoformat()}')


def pagina_candidatos():
    try:
        candidatos.mostrar(PROVEEDOR, FECHA, motor(PROVEEDOR), lectura,pagina_consulta=PAGINA_CONSULTA,pagina_seguimiento=PAGINA_SEGUIMIENTO)
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error("No se pudo completar la consulta de candidatos. Revisa la conexión y pulsa Actualizar datos.")
        if PROVEEDOR == "cloudsql":
            st.info("Comprueba que Cloud SQL Auth Proxy siga abierto.")


def pagina_comparador():
    try:candidatos.mostrar_comparador(PROVEEDOR,FECHA,motor(PROVEEDOR),lectura)
    except (SQLAlchemyError,KeyError,ValueError,OSError):st.error('No se pudo abrir la comparación. Revisa la conexión y actualiza los datos.')


def pagina_inicio():
    inicio.mostrar(dict(regatistas=PAGINA_CONSULTA,seguimiento=PAGINA_SEGUIMIENTO,
        propuestas=PAGINA_CANDIDATOS,comparar=PAGINA_COMPARADOR,gestion=PAGINA_GESTION,importar=PAGINA_IMPORTAR),acceso.puede_editar())


def pagina_gestion():
    acceso.exigir_edicion()
    try:
        gestion_deportistas.mostrar(PROVEEDOR, motor(PROVEEDOR), lectura)
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error("No se pudo cargar la gestión de deportistas. Revisa la conexión y pulsa Actualizar datos.")
        if PROVEEDOR == "cloudsql":
            st.info("Comprueba que Cloud SQL Auth Proxy siga abierto.")


def pagina_antropometria():
    acceso.exigir_edicion()
    try:
        antropometria.mostrar(PROVEEDOR, motor(PROVEEDOR), lectura)
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error("No se pudo cargar el registro de mediciones. Revisa la conexión y pulsa Actualizar datos.")
        if PROVEEDOR == "cloudsql":
            st.info("Comprueba que Cloud SQL Auth Proxy siga abierto.")


def pagina_unidades():
    acceso.exigir_edicion()
    try:
        unidades_competitivas.mostrar(PROVEEDOR, motor(PROVEEDOR), lectura)
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error("No se pudieron cargar las unidades competitivas. Revisa la conexión y pulsa Actualizar datos.")
        if PROVEEDOR == "cloudsql":
            st.info("Comprueba que Cloud SQL Auth Proxy siga abierto.")


def pagina_informes():
    acceso.exigir_edicion()
    try:
        informes.mostrar(PROVEEDOR, motor(PROVEEDOR), lectura)
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error("No se pudo cargar la creación de informes. Revisa la conexión y pulsa Actualizar datos.")
        if PROVEEDOR == "cloudsql":
            st.info("Comprueba que Cloud SQL Auth Proxy siga abierto.")


def pagina_importaciones():
    acceso.exigir_edicion()
    try:
        importaciones.mostrar(PROVEEDOR, motor(PROVEEDOR), lectura,al_revisar=abrir_resumen_importacion)
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error("No se pudo abrir la importación de clasificaciones. Revisa la conexión y la configuración de la base seleccionada.")


def abrir_resumen_importacion(identificador):
    st.session_state['revision_abrir_'+PROVEEDOR]=identificador
    st.switch_page(PAGINA_REVISION)


def pagina_revision():
    acceso.exigir_edicion()
    try:
        revision_participantes.mostrar(PROVEEDOR, motor(PROVEEDOR), lectura)
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error("No se pudo abrir la revisión de participantes. Comprueba la conexión y actualiza los datos.")


def pagina_prioridades():
    try:bandeja_prioridades.mostrar(PROVEEDOR,FECHA,motor(PROVEEDOR),lectura,PAGINA_CONSULTA)
    except (SQLAlchemyError,ValueError,OSError):
        st.error('No se pudo cargar la bandeja. Revisa la conexión y la migración 009 de seguimiento.')


def pagina_programas():
    acceso.exigir_edicion()
    try:
        programas.mostrar(PROVEEDOR, motor(PROVEEDOR), lectura)
    except (SQLAlchemyError, KeyError, ValueError, OSError):
        st.error('No se pudieron cargar los programas. Revisa la conexión y que la base tenga aplicada la migración 005.')


PERSONA = acceso.iniciar_sesion()
PROVEEDOR, FECHA = configuracion()
try:
    SIMULADOS = lectura(('nacimientos_simulados', PROVEEDOR), datos.contar_nacimientos_simulados, motor(PROVEEDOR))
    if SIMULADOS:
        st.warning(f'Datos de prueba: {SIMULADOS} regatistas tienen una fecha de nacimiento simulada. '
                   'Las edades y comparaciones por edad sirven para probar la aplicación; no son datos verificados.')
except SQLAlchemyError:
    st.warning('No se pudo comprobar si las fechas de nacimiento son simuladas.')
if acceso.puede_editar():
    revisar_cierres_por_edad(PROVEEDOR)
PAGINA_GESTION=st.Page(pagina_gestion,title="Gestión de deportistas",url_path="gestion-deportistas")
PAGINA_REVISION=st.Page(pagina_revision,title="Revisión de participantes",url_path="revision-participantes")
PAGINA_ANTROPOMETRIA=st.Page(pagina_antropometria,title="Registros antropométricos",url_path="registros-antropometricos")
PAGINA_INFORMES=st.Page(pagina_informes,title="Informes técnicos",url_path="informes-tecnicos")
PAGINA_CONSULTA=st.Page(pagina_consulta,title="Regatistas",url_path="regatistas")
PAGINA_SEGUIMIENTO=st.Page(pagina_prioridades,title="Seguimiento",url_path="prioridades")
PAGINA_CANDIDATOS=st.Page(pagina_candidatos,title="Buscar candidatos olímpicos",url_path="candidatos")
PAGINA_COMPARADOR=st.Page(pagina_comparador,title="Comparar regatistas",url_path="comparar-regatistas")
PAGINA_IMPORTAR=st.Page(pagina_importaciones,title="Importar clasificaciones",url_path="importar-clasificaciones")
PAGINAS = {
    "": [
    st.Page(pagina_inicio,title="Inicio",default=True),
    PAGINA_CONSULTA,
    PAGINA_SEGUIMIENTO,
    ],
    "Transición olímpica": [
    PAGINA_CANDIDATOS,
    PAGINA_COMPARADOR,
    ],
    "Gestión deportiva": [
    PAGINA_GESTION,
    PAGINA_ANTROPOMETRIA,
    st.Page(pagina_unidades, title="Unidades competitivas", url_path="unidades-competitivas"),
    PAGINA_INFORMES,
    st.Page(pagina_programas, title="Programas de tecnificación", url_path="programas-tecnificacion"),
    ],
    "Clasificaciones": [
    PAGINA_IMPORTAR,
    PAGINA_REVISION,
    ],
}
if not acceso.puede_editar():
    PAGINAS = {"": PAGINAS[""],"Transición olímpica":PAGINAS['Transición olímpica']}
st.navigation(PAGINAS, position="top").run()
