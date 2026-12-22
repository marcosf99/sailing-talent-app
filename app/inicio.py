"""Entrada por tareas, sin consultas ni operaciones de escritura."""
import streamlit as st


def mostrar(paginas,editor=False):
    st.title('Sailing Talent')
    st.write('¿Qué quieres hacer hoy?')
    st.caption('Consulta una trayectoria, organiza su seguimiento o prepara una transición hacia una clase olímpica.')
    acciones=[('Regatistas','Buscar una persona y consultar sus resultados, evolución física e informes.','Buscar un regatista','regatistas'),
        ('Seguimiento','Ver revisiones pendientes, resultados que destacan y fichas que necesitan completar datos.','Revisar prioridades','seguimiento'),
        ('Transición olímpica','Elegir embarcación y puesto, explorar candidatos y construir una lista para comparar.','Explorar candidatos','propuestas')]
    for columna,(titulo,descripcion,boton,clave) in zip(st.columns(3),acciones):
        with columna.container(border=True):
            st.subheader(titulo)
            st.write(descripcion)
            if st.button(boton,key='inicio_'+clave,width='stretch',type='primary'):st.switch_page(paginas[clave])
    st.markdown('**¿Ya sabes a quién quieres comparar?**')
    st.write('Selecciona hasta tres regatistas y contrasta sus resultados, antropometría e informes.')
    if st.button('Abrir comparación libre',key='inicio_comparar'):st.switch_page(paginas['comparar'])
    if editor:
        st.divider()
        a,b=st.columns(2)
        with a:
            st.markdown('**Gestión deportiva**')
            st.caption('Crear o completar fichas, mediciones, informes y programas de tecnificación.')
            if st.button('Gestionar deportistas',key='inicio_gestion'):st.switch_page(paginas['gestion'])
        with b:
            st.markdown('**Clasificaciones**')
            st.caption('Subir resultados y resolver las identidades que requieren revisión.')
            if st.button('Importar una clasificación',key='inicio_importar'):st.switch_page(paginas['importar'])
