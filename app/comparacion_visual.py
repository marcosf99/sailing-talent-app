"""Una presentación común para la comparación libre y las propuestas olímpicas."""
import pandas as pd
import altair as alt
import streamlit as st
from services import perfiles_visuales as visual


def mostrar(proveedor,fecha,motor,lectura,personas):
    if not personas:return
    from app import candidatos,consulta_informes,comparacion_deportiva
    st.subheader('Perfiles seleccionados')
    mapa={p['dni']:p for p in personas}
    letras={dni:'Perfil '+chr(65+i) for i,dni in enumerate(mapa)}
    clave='comparar_referencia_'+proveedor+'_'+'_'.join(mapa)
    if st.session_state.get(clave) not in mapa:st.session_state.pop(clave,None)
    referencia=mapa[st.selectbox('Regatista de referencia',list(mapa),format_func=lambda d:letras[d]+' · '+mapa[d]['nombre']+' '+mapa[d]['apellidos'],key=clave)]
    st.caption('Los colores identifican a la misma persona en todas las vistas. Las diferencias se expresan respecto al perfil de referencia; un valor mayor no significa mejor rendimiento.')
    for i,(columna,p) in enumerate(zip(st.columns(len(personas)),personas)):
        with columna.container(border=True):
            color=('blue','orange','green')[i]
            st.markdown(f':{color}[**Perfil {chr(65+i)}**]'+(' · Referencia' if p['dni']==referencia['dni'] else ''))
            st.markdown('**'+p['nombre']+' '+p['apellidos']+'**')
            st.caption((p.get('club') or 'Club pendiente')+' · '+(p.get('sexo') or 'Sexo pendiente'))
            st.caption('Clases activas: '+(p.get('clases_activas') or 'Sin registrar'))
            metricas=st.columns(2)
            for j,campo in enumerate(('edad','altura','peso','envergadura')):
                titulo,unidad=visual.CAMPOS[campo];valor=visual.numero(p.get(campo))
                delta,nota=visual.diferencia(p,referencia,campo)
                metricas[j%2].metric(titulo,f'{valor:g} {unidad}' if valor is not None else 'Pendiente',
                    delta=visual.delta_texto(delta,unidad) if p['dni']!=referencia['dni'] else None,delta_color='off')
            fecha_medicion=p.get('fecha_medicion')
            st.caption('Medición: '+(fecha_medicion.strftime('%d/%m/%Y') if fecha_medicion else 'sin fecha'))
            if fecha_medicion:st.caption(f'{(fecha-fecha_medicion).days} días hasta la fecha de consulta')
            simulados=[]
            if p.get('fecha_nacimiento_simulada'):simulados.append('Edad simulada')
            if p.get('medicion_simulada'):simulados.append('Antropometría simulada')
            if simulados:st.warning(' · '.join(simulados)+' · solo ensayos')
    if len(personas)<2:st.info('Añade un segundo regatista para identificar diferencias entre perfiles.')
    resumen,resultados,fisico,informes=st.tabs(['Vista general','Resultados','Antropometría','Informes'])
    with resumen:
        mostrar_diferencias(personas,referencia,clave)
        with st.expander('Ver ficha numérica completa'):
            st.dataframe(candidatos.tabla_comparacion(personas),hide_index=True,width='stretch')
        st.caption('Los resultados se comparan por clase, puesto, nivel y edad en Resultados. El número de participaciones expresa cantidad de evidencia y no es una puntuación de talento.')
    with resultados:comparacion_deportiva.mostrar(proveedor,fecha,motor,lectura,personas,referencia=referencia['dni'])
    with fisico:candidatos.mostrar_comparacion_fisica(proveedor,fecha,motor,lectura,personas)
    with informes:consulta_informes.mostrar_comparacion(proveedor,fecha,motor,lectura,personas)


def mostrar_diferencias(personas,referencia,clave):
    st.markdown('**Diferencias físicas respecto a '+referencia['nombre']+' '+referencia['apellidos']+'**')
    campos=[c for c in ('altura','peso','envergadura') if any(visual.numero(p.get(c)) is not None for p in personas)]
    if not campos:st.info('Faltan medidas físicas para comparar diferencias. Los perfiles permanecen visibles.');return
    if st.session_state.get(clave+'_medida') not in campos:st.session_state.pop(clave+'_medida',None)
    campo=st.selectbox('Medida para ver diferencias',campos,format_func=lambda c:visual.CAMPOS[c][0],key=clave+'_medida')
    titulo,unidad=visual.CAMPOS[campo]
    filas=[];pendientes=[];fechas_distintas=False
    for p in personas:
        delta,nota=visual.diferencia(p,referencia,campo)
        if delta is None:pendientes.append(p['nombre']+' '+p['apellidos']+': '+nota)
        else:
            filas.append({'Regatista':visual.etiqueta(p),'Diferencia':delta,'Valor':visual.numero(p.get(campo)),'Fecha':p.get('fecha_medicion'),'Contexto':nota,'Simulado':bool(p.get('medicion_simulada'))})
            fechas_distintas=fechas_distintas or nota.startswith('Fechas distintas')
    for nota in pendientes:st.caption(nota)
    if fechas_distintas:st.info('Las mediciones proceden de fechas distintas. La diferencia describe esos registros y no acredita una diferencia física actual.')
    if any(f['Simulado'] for f in filas):st.caption('Diferencias calculadas con datos simulados: solo para ensayar la visualización.')
    if len(filas)<2:st.info('No hay dos medidas con fecha y origen compatibles para representar una diferencia.');return
    etiquetas=[visual.etiqueta(p) for p in personas]
    base=alt.Chart(pd.DataFrame(filas)).mark_point(filled=True,size=140).encode(
        x=alt.X('Diferencia:Q',title=f'Diferencia de {titulo.lower()} ({unidad}) respecto a la referencia',scale=alt.Scale(zero=True)),
        y=alt.Y('Regatista:N',sort=etiquetas,title=None),
        color=alt.Color('Regatista:N',scale=alt.Scale(domain=etiquetas,range=list(visual.PALETA[:len(personas)])),legend=None),
        tooltip=['Regatista:N',alt.Tooltip('Diferencia:Q',format='+.2f'),alt.Tooltip('Valor:Q',title=titulo,format='.2f'),'Contexto:N',alt.Tooltip('Fecha:T',format='%d/%m/%Y')])
    cero=alt.Chart(pd.DataFrame({'Referencia':[0]})).mark_rule(strokeDash=[4,4],color='#777777').encode(x='Referencia:Q')
    st.altair_chart((cero+base).properties(height=max(160,len(filas)*55)),use_container_width=True)
    st.caption('La línea discontinua es la referencia. Izquierda significa menor medida y derecha mayor; no indica superioridad deportiva.')
