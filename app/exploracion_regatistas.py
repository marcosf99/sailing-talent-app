"""Información para decidir a quién seguir, con el contexto de cada resultado."""
import pandas as pd
import altair as alt
import streamlit as st
from services import seguimiento
from services.indice_resultados import COEFICIENTES_CLASE, desglose
from services.contexto_deportivo import datos_por_completar,contexto_clase
from app import candidatos,senales_seguimiento
from services.progresion import resumir_resultados


def mostrar_lista(filas,fecha,*,orden='Resultados ponderados',desde=None,clases=()):
    st.subheader('Explorar regatistas')
    # La base ordena antes del límite; no reordenar aquí un subconjunto alfabético.
    with st.expander('Cómo se ordenan los resultados'):
        st.write('Cada resultado recibe 1.000 puntos si es internacional, 100 si es nacional y 10 si es autonómico, multiplicados por el coeficiente de su clase y divididos entre la raíz cuadrada del puesto general. Los top 10 nacionales e internacionales reciben un multiplicador ×1,25.')
        st.write('El índice es el 70 % del mejor resultado más el 30 % de la media de todos los resultados nacionales e internacionales en la selección. Cuando no hay resultados de esos niveles, se utilizan los autonómicos. El número de participaciones no suma puntos por sí mismo.')
        st.write('Coeficientes de clase: '+' · '.join(f'{clase} ×{coef:g}' for clase,coef in COEFICIENTES_CLASE.items())+'. Las clases sin coeficiente específico usan ×1.')
        st.write('En empate se compara el mejor resultado individual, después el mejor puesto internacional, nacional y autonómico, y finalmente la fecha más reciente. Si persiste, se usa un identificador estable sin atribuir superioridad deportiva.')
        st.caption('Ejemplo en Optimist: un 4.º internacional vale 625 con el refuerzo top 10; en 420, 1.250; en ILCA 6, 1.875. A igual clase y puesto, un resultado internacional vale diez veces uno nacional. No se suman los puntos publicados por regatas distintas. Las participaciones sin puesto no puntúan.')
    contexto=('Desde '+desde.strftime('%d/%m/%Y')) if desde else 'Todo el historial'
    st.caption(contexto+' hasta '+fecha.strftime('%d/%m/%Y')+' · '+(', '.join(clases) if clases else 'Todas las clases')+'.')
    st.caption(f'{len(filas)} fichas · {sum(p.get("fecha_nacimiento") is None for p in filas)} sin fecha de nacimiento. Selecciona debajo un regatista para abrir su historial.')
    tarjetas=st.columns(3)
    for i,p in enumerate(filas):
        with tarjetas[i%3].container(border=True):
            st.markdown('**'+p['nombre']+' '+p['apellidos']+'**')
            st.caption(p.get('club') or 'Club pendiente')
            st.write(p.get('clases_navegadas') or p.get('clases_activas') or 'Sin trayectoria registrada')
            st.caption(candidatos.edad_en_medicion(p.get('fecha_nacimiento'),fecha))
            if p.get('fecha_nacimiento_simulada'):st.caption('Edad de prueba · nacimiento simulado')
            indice=f"{float(p.get('indice_resultados') or 0):.2f}".replace('.',',')
            st.markdown(f'Índice de resultados: **{indice}**')
            senales_seguimiento.mostrar(p,fecha)
            pendientes=datos_por_completar(p)
            if pendientes:st.caption('Datos a priorizar: '+' · '.join(pendientes))
            st.write(' · '.join(f'{etiqueta}: {p.get(campo) or "—"}' for campo,etiqueta in
                [('mejor_internacional','Mejor internacional'),('mejor_nacional','Mejor nacional')]))
            if p.get('participaciones'):
                st.caption(f'{p["participaciones"]} regatas en el periodo · Última: {p.get("ultima_regata")}')
            else:
                st.caption('Sin resultados en el periodo seleccionado. La ficha se muestra por los filtros de búsqueda o su trayectoria histórica, sin valoración deportiva en este periodo.')
            if st.button('Abrir historial',key='consulta_abrir_'+p['dni']):
                st.session_state['regatista']=p['dni']
    marco=pd.DataFrame([{
        'Regatista':p['nombre']+' '+p['apellidos'],
        'Índice de resultados':round(float(p.get('indice_resultados') or 0),2),
        'Resultados valorados':p.get('resultados_valorados',0),'Club':p.get('club') or 'Sin club',
        'Federación':p.get('federacion') or 'Sin federación',
        'Año nacimiento':p['fecha_nacimiento'].year if p.get('fecha_nacimiento') else None,
        'Edad':candidatos.edad_en_medicion(p.get('fecha_nacimiento'),fecha),
        'Clases de su trayectoria':p.get('clases_navegadas') or p.get('clases_activas') or 'Sin trayectoria registrada',
        'Clases activas':p.get('clases_activas') or 'Sin unidad activa',
        'Regatas':p.get('participaciones',0),'Nacionales':p.get('nacionales',0),
        'Internacionales':p.get('internacionales',0),'Mejor autonómico':p.get('mejor_autonomico'),'Mejor nacional':p.get('mejor_nacional'),
        'Mejor internacional':p.get('mejor_internacional'),'Última regata':p.get('ultima_regata'),
    } for p in filas])
    for col in ('Año nacimiento','Regatas','Nacionales','Internacionales','Mejor nacional','Mejor internacional','Mejor autonómico','Resultados valorados'):
        marco[col]=pd.to_numeric(marco[col],errors='coerce').astype('Int64')
    detalle=st.checkbox('Mostrar todas las columnas deportivas',key='consulta_detalle_deportivo')
    columnas=None if detalle else ['Regatista','Índice de resultados','Año nacimiento','Club',
        'Clases de su trayectoria','Clases activas','Mejor internacional','Mejor nacional','Regatas']
    with st.expander('Ver tabla de resultados'):
        st.dataframe(marco,hide_index=True,width='stretch',column_order=columnas,
            column_config={'Índice de resultados':st.column_config.NumberColumn(format='%.2f',
                help='70 % del mejor resultado + 30 % de la media; pesos de nivel y clase, refuerzo top 10 y filtros actuales.')})
    st.caption('El índice, los recuentos y los mejores puestos usan el periodo y las clases seleccionados. Cada competición cuenta una vez por regatista; en dobles ambos miembros comparten el resultado. Es un orden de resultados registrados, no una estimación del talento: no ajusta por edad, tamaño de flota ni calidad de participantes. Usa los años de nacimiento para comparar edades similares.')
    st.caption('La mejora de puestos compara dos regatas con las dos anteriores de la misma clase, nivel y rol; no corrige diferencias de flota, condiciones o rivales. Cuatro resultados permiten describir un cambio, no demostrar progresión futura.')
    return filas


def mostrar_evolucion_puestos(contenido,fecha,*,desde=None,clases=()):
    filas=seguimiento.serie_puestos(contenido['resultados'],fecha,desde=desde,clases=clases)
    st.subheader('Evolución de puestos')
    resumen=resumir_resultados(contenido['resultados'],fecha,desde=desde,clases=clases)
    senales_seguimiento.mostrar(dict(contenido.get('ficha',{}),**resumen),fecha,acciones=False)
    if resumen['tendencias']:
        with st.expander('Regatas que sustentan las señales de evolución'):
            for t in resumen['tendencias']:
                st.markdown('**'+t['clase_tendencia']+' · '+t['nivel_tendencia']+' · '+('Patrón' if t['rol_tendencia']=='Patron' else t['rol_tendencia'])+'**')
                st.caption(f"Media anterior {t['media_anterior']:g} → reciente {t['media_reciente']:g}")
                st.dataframe(pd.DataFrame(t['evidencias_tendencia']).rename(columns={'competicion':'Regata','fecha':'Fecha','puesto':'Puesto','bloque':'Bloque'}),hide_index=True,width='stretch')
    if not filas:
        st.info('No hay puestos válidos en esta selección para representar una evolución.');return
    grupos=sorted({(r['clase'],r['nivel']) for r in filas})
    clave='consulta_serie_puestos'
    if st.session_state.get(clave) not in grupos:st.session_state.pop(clave,None)
    grupo=st.selectbox('Clase y nivel de la serie',grupos,format_func=lambda g:' · '.join(g),key=clave)
    marco=pd.DataFrame([{'Fecha':r['fecha'],'Puesto':r['puesto'],'Regata':r['competicion']}
        for r in filas if (r['clase'],r['nivel'])==grupo])
    grafico=alt.Chart(marco).mark_line(point=True).encode(
        x=alt.X('Fecha:T',axis=alt.Axis(format='%d/%m/%Y',labelOverlap=True)),
        y=alt.Y('Puesto:Q',scale=alt.Scale(reverse=True,zero=False),axis=alt.Axis(tickMinStep=1)),
        tooltip=['Regata:N',alt.Tooltip('Fecha:T',format='%d/%m/%Y'),'Puesto:Q']).properties(height=240)
    st.altair_chart(grafico,use_container_width=True)
    st.caption('El primer puesto está arriba. Se muestran regatas de la misma clase y nivel dentro de los filtros actuales; no se comparan puntos netos de campeonatos distintos. Las flotas y rivales pueden variar.')
    if len(marco)<4:st.caption('Menos de cuatro resultados: se muestra el historial, sin atribuir una señal de mejora.')


def mostrar_desglose(contenido,fecha,*,desde=None,clases=()):
    calculo=desglose(contenido['resultados'],fecha,desde=desde,clases=clases)
    with st.expander('Desglose del índice de resultados',expanded=True):
        contexto=('Desde '+desde.strftime('%d/%m/%Y')) if desde else 'Todo el historial'
        st.caption(contexto+' hasta '+fecha.strftime('%d/%m/%Y')+' · '+(', '.join(clases) if clases else 'Todas las clases'))
        st.markdown(f"**Índice: {calculo['indice']:.2f}** = 70 % × {calculo['mejor']:.2f} (mejor) + 30 % × {calculo['media']:.2f} (media).")
        st.caption(f"{calculo['valorados']} resultados valorados. Cada competición cuenta una vez por deportista, aunque figure en varias unidades.")
        if not calculo['valorados']:
            st.info('No hay resultados con nivel y puesto válidos para calcular el índice en esta selección.');return
        if calculo['solo_autonomicos']:
            st.caption('Se utilizan resultados autonómicos porque no hay nacionales o internacionales válidos en esta selección.')
        else:
            st.caption('Los autonómicos se conservan en el historial y los recuentos; la puntuación usa los nacionales e internacionales. Los top 10 de estos niveles llevan ×1,25.')
        marco=pd.DataFrame([{'Competición':r.get('competicion') or 'Sin nombre','Fecha':r['fecha_inicio'],
            'Clase':r['clase'],'Nivel':r['nivel'],'Puesto':r['puesto'],'Peso de nivel':r['peso_nivel'],
            'Coeficiente de clase':r['coeficiente'],'Refuerzo top 10':r['refuerzo'],
            'Valor del resultado':r['valor'],'En el índice':'Sí' if r['incluido'] else 'No',
            'Aporta por mejor':r['aportacion_mejor'],'Aporta a la media':r['aportacion_media'],
            'Aportación total':r['aportacion']} for r in calculo['resultados']])
        st.dataframe(marco,hide_index=True,width='stretch',column_config={
            'Fecha':st.column_config.DateColumn(format='DD/MM/YYYY'),
            **{col:st.column_config.NumberColumn(format='%.2f') for col in ('Valor del resultado',
                'Aporta por mejor','Aporta a la media','Aportación total')}})
        st.caption('La suma de las aportaciones da el índice. Se calcula con precisión completa y se muestran dos decimales; no es una puntuación ajustada por edad.')


def mostrar_resumen(contenido,fecha):
    filas=seguimiento.resumen_deportivo(contenido['resultados'],fecha)
    st.subheader('Resumen deportivo por año, clase y nivel')
    if not filas:
        st.info('Aún no hay resultados para construir un resumen deportivo.');return
    marco=pd.DataFrame(filas).rename(columns=dict(temporada='Año',clase='Clase',nivel='Nivel',
        regatas='Regatas',mejor_puesto='Mejor puesto',podios='Podios',ultima_regata='Última regata'))
    marco['Mejor puesto']=pd.to_numeric(marco['Mejor puesto'],errors='coerce').astype('Int64')
    st.dataframe(marco,hide_index=True,width='stretch')
    st.caption('Año natural de inicio de la regata. No se suman puntos de pruebas distintas ni se compara un puesto autonómico con uno internacional. El historial puede estar incompleto.')


def mostrar_experiencia(contenido,fecha,*,simulada=False):
    st.subheader('Experiencia registrada y tiempo disponible')
    sub=st.selectbox('Categoría de edad para consultar el plazo',[None,17,19,21,23],
        format_func=lambda n:f'Sub{n}' if n else 'Sin categoría de edad seleccionada',key='consulta_categoria_contexto')
    grupos={}
    for r in contenido['resultados']:
        if r['fecha_inicio']<=fecha:grupos.setdefault(r['clase'],[]).append(r['fecha_inicio'])
    if not grupos:st.info('Faltan resultados para documentar la experiencia en cada clase.');return
    filas=[]
    for clase,fechas in sorted(grupos.items()):
        c=contexto_clase(clase,min(fechas),max(fechas),fecha,contenido['ficha'].get('fecha_nacimiento'),simulada,sub,len({f.year for f in fechas}))
        filas.append({'Clase':clase,'Primer resultado':c['primera'],'Último resultado':c['ultima'],
            'Años desde primer registro':round(c['anios_registrados'],1),'Años naturales con resultados':c['temporadas_con_resultados'],
            'Fin por edad de clase':c['limite_clase']['fin'] if c['limite_clase'] else None,
            'Años naturales restantes en clase':c['limite_clase']['temporadas'] if c['limite_clase'] else None,
            'Fin de categoría elegida':c['limite_categoria']['fin'] if c['limite_categoria'] else None,
            'Años naturales restantes en categoría':c['limite_categoria']['temporadas'] if c['limite_categoria'] else None})
    st.dataframe(pd.DataFrame(filas),hide_index=True,width='stretch')
    st.caption('El primer resultado conocido no es necesariamente el inicio real en la clase. El archivo puede empezar después y tener temporadas sin resultados; ese tiempo no se usa como penalización automática.')
    st.caption('Se muestran por separado los límites del proyecto para Optimist e ILCA 4 y la categoría Sub elegida. En 420, 15–18 es un rango habitual, no un cierre obligatorio.')
    st.caption('Los años naturales restantes incluyen el actual; cero indica un plazo finalizado. Sin nacimiento registrado o límite definido, el plazo queda sin calcular.')
    if simulada:st.caption('Plazos por edad simulados: verificar el nacimiento antes de tomar decisiones reales.')
