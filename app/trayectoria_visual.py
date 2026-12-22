"""Resumen visual e interactivo de la ficha, sin nuevas consultas ni escrituras."""
import altair as alt
import pandas as pd
import streamlit as st
from services import trayectoria_visual as servicio


def mostrar(contenido,fecha,*,simulada=False):
    st.subheader('Recorrido deportivo')
    st.caption('Visión completa hasta la fecha de consulta. Los filtros de búsqueda y del índice no recortan este recorrido; puedes acotarlo aquí.')
    clave='trayectoria_visual_'+contenido['ficha']['dni']
    if simulada:st.info('Edades y plazos simulados: verifica el nacimiento antes de valorar una convocatoria real.')
    sub=st.selectbox('Categoría de edad para contextualizar',[None,17,19,21,23],
        format_func=lambda n:f'Sub{n}' if n else 'Sin categoría de edad seleccionada',key=clave+'_categoria')
    datos=servicio.preparar(contenido,fecha,simulada=simulada,sub=sub)
    if any(m.get('simulado') and m['fecha']<=fecha for m in contenido.get('mediciones',[])):st.info('La trayectoria incluye mediciones físicas simuladas para probar la aplicación.')
    if not datos['eventos']:
        st.info('Todavía no hay hitos registrados hasta esta fecha. Completa la ficha con resultados, mediciones o informes.');return
    st.markdown('**Etapas por clase**')
    columnas=st.columns(3)
    for i,c in enumerate(datos['etapas']):
        with columnas[i%3].container(border=True):
            st.markdown('**'+c['clase']+'**')
            if c['primera']:
                st.write('Primera regata: '+c['primera'].strftime('%d/%m/%Y'))
                st.caption(servicio.edad(contenido['ficha'].get('fecha_nacimiento'),c['primera'],simulada))
                st.write(f"{c['regatas']} regatas · {c['temporadas_con_resultados']} años naturales con resultados")
                st.caption(f"{c['anios_registrados']:.1f} años desde el primer registro · Última regata: {c['ultima']:%d/%m/%Y}")
            else:st.write('Solo unidad registrada · sin regatas hasta la consulta')
            if c['roles']:st.caption('Puestos registrados: '+' · '.join('Patrón' if r=='Patron' else r for r in c['roles']))
            for campo,etiqueta in [('mejor_internacional','Mejor internacional'),('mejor_nacional','Mejor nacional')]:
                if c[campo] is not None:st.write(f'{etiqueta}: {c[campo]}.º')
            for campo,etiqueta in [('limite_clase','Plazo de clase'),('limite_categoria','Plazo Sub'+str(sub) if sub else 'Plazo de categoría')]:
                h=c[campo]
                if h:
                    estado='Finalizado' if h['finalizada'] else str(h['temporadas'])+' años naturales restantes, incluido el actual'
                    st.caption(f"{etiqueta}: {h['fin']:%d/%m/%Y} · {estado}"+(' · simulado' if h['simulado'] else ''))
                elif campo=='limite_clase':st.caption('Plazo de clase: sin límite configurado' if contenido['ficha'].get('fecha_nacimiento') else 'Plazos por edad pendientes de nacimiento')
    st.caption('Las primeras regatas documentan un mínimo conocido, no el inicio real ni actividad continuada. Clases simultáneas no implican abandonar la anterior; 15–18 en 420 es un rango habitual, no un cierre obligatorio.')
    st.markdown('**Línea temporal de hitos**')
    opciones_clase=[c['clase'] for c in datos['etapas']]
    anos=sorted({e['fecha'].year for e in datos['eventos']},reverse=True)
    clave_clases=clave+'_clases'
    if clave_clases in st.session_state:
        anteriores=st.session_state[clave_clases]
        disponibles=[c for c in anteriores if c in opciones_clase]
        if disponibles!=anteriores:st.session_state[clave_clases]=disponibles
    if st.session_state.get(clave+'_anio') not in [None]+anos:st.session_state.pop(clave+'_anio',None)
    with st.expander('Acotar la línea temporal'):
        grupos=st.multiselect('Mostrar hitos de',['Clases','Resultados','Mediciones','Informes'],default=['Clases','Resultados','Mediciones','Informes'],key=clave+'_tipos')
        clases=st.multiselect('Clases del recorrido',opciones_clase,key=clave_clases)
        anio=st.selectbox('Año de los hitos',[None]+anos,format_func=lambda n:str(n) if n else 'Todo el historial',key=clave+'_anio')
        todas=st.checkbox('Incluir también regatas fuera del top 10 nacional o internacional',key=clave+'_todas')
    eventos=servicio.filtrar(datos['eventos'],tipos=grupos,clases=clases,anio=anio,todas_regatas=todas)
    st.caption('Las mediciones y los informes pertenecen al deportista y permanecen visibles al acotar por clase. Las fechas de regatas corresponden al inicio del evento.')
    if not eventos:st.info('No hay hitos con estos filtros. Amplía el año, las clases o los tipos de registro.');return
    marco=pd.DataFrame([{'Fecha':e['fecha'],'Carril':'Clase · '+e['clase'] if e['clase'] else 'Mediciones' if e['tipo']=='Medición' else 'Informes técnicos',
        'Tipo':e['tipo'],'Hito':e['titulo'],'Detalle':e['detalle'],'Edad':e['edad']} for e in eventos])
    carriles=['Clase · '+c['clase'] for c in datos['etapas'] if any(e['clase']==c['clase'] for e in eventos)]+[c for c in ['Mediciones','Informes técnicos'] if c in set(marco['Carril'])]
    grafico=alt.Chart(marco).mark_point(filled=True,size=110,opacity=.85).encode(
        x=alt.X('Fecha:T',title='Fecha del registro',axis=alt.Axis(format='%m/%Y',labelOverlap=True)),
        y=alt.Y('Carril:N',title=None,sort=carriles),
        color=alt.Color('Tipo:N',scale=alt.Scale(domain=list(servicio.TIPOS),range=['#0072B2','#777777','#D55E00','#56B4E9','#009E73','#CC79A7'])),
        shape=alt.Shape('Tipo:N',scale=alt.Scale(domain=list(servicio.TIPOS),range=['diamond','triangle-right','triangle-up','circle','square','cross'])),
        tooltip=[alt.Tooltip('Fecha:T',format='%d/%m/%Y'),'Tipo:N','Hito:N','Detalle:N','Edad:N']).properties(height=max(200,len(carriles)*48)).interactive(bind_y=False)
    st.altair_chart(grafico,use_container_width=True)
    st.caption('Amplía o desplaza el gráfico y pasa sobre cada punto para ver su detalle. Sin bandas continuas: los espacios sin hitos no prueban inactividad. Top 10 identifica resultados nacionales o internacionales; no ajusta por flota o rivales.')
    ordenados=sorted(eventos,key=lambda e:(e['fecha'],e['clave']),reverse=True)
    por_clave={e['clave']:e for e in ordenados}
    seleccion=clave+'_hito'
    if st.session_state.get(seleccion) not in por_clave:st.session_state.pop(seleccion,None)
    elegido=st.selectbox('Hito para consultar',list(por_clave),format_func=lambda k:f"{por_clave[k]['fecha']:%d/%m/%Y} · {por_clave[k]['titulo']} · {por_clave[k]['detalle'][:70]}",key=seleccion)
    e=por_clave[elegido]
    with st.container(border=True):
        st.markdown('**'+e['titulo']+'**')
        st.caption(f"{e['fecha']:%d/%m/%Y} · {e['edad']}")
        st.text(e['detalle'])
        r=e['registro'] or {}
        if e['tipo']=='Informe':
            for campo,etiqueta in [('fortalezas','Fortalezas'),('debilidades','Debilidades'),('recomendaciones','Recomendaciones')]:
                st.markdown('**'+etiqueta+'**');st.text(r.get(campo) or 'Sin registrar')
        elif e['tipo'] in ('Top 10','Regata'):
            st.caption('Puntos publicados: '+str(r.get('puntos') if r.get('puntos') is not None else 'Sin registrar')+' · Los puntos no se suman entre regatas distintas.')
