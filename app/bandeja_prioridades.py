"""Bandeja de señales deportivas y trabajo pendiente de la federación."""
from datetime import date
import pandas as pd
import streamlit as st
from app import datos,seguimiento_deportivo,senales_seguimiento
from services import seguimiento,planes_seguimiento as planes,informes,convocatorias
from services.contexto_deportivo import datos_por_completar


def mostrar(proveedor,fecha,motor,lectura,pagina_consulta=None):
    st.title('Prioridades y seguimiento')
    st.caption('Señales para decidir a quién observar y tareas para completar su valoración. Las propuestas automáticas no crean seguimientos ni convocatorias por sí solas.')
    if st.session_state.pop('plan_guardado',False):st.success('Seguimiento guardado; historial conservado.')
    solicitud=st.session_state.pop('plan_ficha_solicitada',None)
    if solicitud and solicitud[0]==proveedor:st.session_state['plan_acceso_directo']=solicitud
    directo=st.session_state.get('plan_acceso_directo')
    if directo and directo[0]==proveedor:
        persona=lectura((proveedor,'persona_directa',directo[1]),datos.cargar_persona_directa,motor,directo[1])
        if st.button('Volver a la bandeja',key='plan_volver_bandeja'):
            st.session_state.pop('plan_acceso_directo',None);st.rerun()
        if persona:
            st.subheader(persona['nombre']+' '+persona['apellidos'])
            seguimiento_deportivo.mostrar(proveedor,motor,lectura,directo[1],expandido=True)
        else:st.info('La ficha seleccionada ya no está disponible.')
        return
    seccion=st.radio('Bandeja',['Revisiones y acciones','Resultados destacados','Progresión','Completar datos','Posibles tripulantes'],horizontal=True,key='plan_bandeja')
    filas=[];personas={}
    if seccion=='Revisiones y acciones':
        st.caption('Agenda vigente a fecha de hoy, aunque la consulta deportiva esté situada en una temporada anterior. Primero revisiones vencidas; después prioridad de trabajo y fecha.')
        tecnicos=lectura((proveedor,'tecnicos'),informes.listar_tecnicos,motor)
        mapa={t['dni']:t['nombre']+' '+t['apellidos'] for t in tecnicos}
        a,b,c=st.columns(3)
        estado=a.selectbox('Estado',[None]+list(planes.ESTADOS),format_func=lambda x:x or 'Todos los activos',key='plan_filtro_estado')
        responsable=b.selectbox('Responsable',[None,'']+list(mapa),format_func=lambda x:'Todos los responsables' if x is None else mapa[x] if x else 'Sin asignar',key='plan_filtro_responsable')
        vencidas=c.checkbox('Solo revisiones vencidas',key='plan_filtro_vencidas')
        filas=lectura((proveedor,'agenda',date.today(),estado,responsable,vencidas),planes.listar,motor,hoy=date.today(),estado=estado,responsable=responsable,solo_vencidas=vencidas,limite=100)
        st.caption(f'{len(filas)} seguimientos mostrados · máximo 100 por selección. Un seguimiento sin responsable figura como Sin asignar.')
        for r in filas:
            personas[r['dni_deportista']]=dict(r,dni=r['dni_deportista'])
        if filas:
            st.dataframe(pd.DataFrame([{'Regatista':r['nombre']+' '+r['apellidos'],'Estado':r['estado'],'Responsable':r['nombre_responsable'] or 'Sin asignar','Prioridad':r['prioridad'],'Próxima acción':r['proxima_accion'],'Revisión':r['fecha_revision'],'Vencida':bool(r['fecha_revision'] and r['fecha_revision']<date.today() and r['estado']!='Cerrado')} for r in filas]),hide_index=True,width='stretch')
    else:
        clases=lectura((proveedor,'clases'),datos.cargar_clases,motor)
        elegidas=st.multiselect('Clases de resultados a estudiar',[c['nombre'] for c in clases],key='plan_clases')
        st.caption('Se utilizan resultados hasta la fecha de consulta. Sin elegir clases se estudia todo el archivo. Varias clases exigen experiencia en todas para las señales de resultados.')
        if seccion=='Posibles tripulantes':
            destino=st.selectbox('Embarcación de destino',['49er','49erFX','470','Nacra 17'],key='plan_destino')
            contexto=lectura((proveedor,'contexto_olimpico',fecha),convocatorias.contexto,motor,fecha)
            fuentes=elegidas or [r['nombre'] for r in contexto if r['regatas']]
            if fuentes:
                def cargar(*args):return convocatorias.cargar_evidencias(*args,incluir_sin_resultados=True)
                evidencias=lectura((proveedor,'bandeja_tripulantes',tuple(fuentes),fecha),cargar,motor,fuentes,date(1900,1,1),fecha)
                propuestas=convocatorias.proponer(evidencias,destino=destino,fecha=fecha,rol='Tripulante',exigir_rol=False)['propuestas']
                filas=[p for p in propuestas if p['nivel_altura'] is not None and p['nivel_altura']>=1][:12]
                pendientes=sum(p['nivel_altura'] is None for p in propuestas)
                st.caption(f'{pendientes} perfiles sin altura o sexo suficientes para asignar franja. Se muestran hasta 12 con altura mínima, recomendada o que suma. Las referencias son las aportadas al proyecto, no una regla de elegibilidad.')
                st.caption('Altura primero; dentro de cada franja, sexo y cohorte se usan resultados. Peso y envergadura no puntúan. Las clases aquí son procedencias alternativas; no se exige navegar en todas.')
        else:
            objetivo={'Completar datos':'Completar perfiles','Progresión':'Mejora de puestos'}.get(seccion,'Resultados destacados')
            orden='Mejora de puestos' if seccion=='Progresión' else 'Resultados ponderados'
            filas=lectura((proveedor,'bandeja_senales',objetivo,orden,tuple(elegidas),fecha),seguimiento.listar_regatistas,motor,fecha=fecha,clases=elegidas,objetivo=objetivo,orden=orden,limite=12)
            if seccion=='Progresión':
                st.caption('Hasta 12 perfiles con mejora de puestos, aunque no tengan top 10. Dos regatas recientes frente a las dos anteriores de la misma clase, nivel y rol, sin solapar periodos. Se ordenan por mejora de puestos; no se ajusta por flota o rivales.')
            else:
                st.caption('Hasta 12 perfiles ordenados por índice de resultados. Resultados destacados exige un top 10 nacional o internacional; Completar datos también admite mejora de puestos. Se estudia todo el historial hasta la fecha de consulta.')
        if filas:
            estados=lectura((proveedor,'planes_tarjetas',tuple(r['dni'] for r in filas)),planes.listar,motor,documentos=[r['dni'] for r in filas])
            por_dni={r['dni_deportista']:r for r in estados}
            columnas=st.columns(3)
            for i,r in enumerate(filas):
                personas[r['dni']]=r
                with columnas[i%3].container(border=True):
                    st.markdown('**'+r['nombre']+' '+r['apellidos']+'**')
                    st.caption(r.get('club') or 'Club pendiente')
                    if seccion=='Posibles tripulantes':
                        st.write(str(r['altura'])+' cm · '+r['franja_altura'])
                        st.caption('Índice: '+f"{r['indice']:.1f}" if r['regatas'] else 'Sin resultados valorados')
                        if r.get('edad_simulada'):st.caption('Edad simulada: verificar antes de decidir.')
                        if r.get('medicion_simulada'):st.caption('Altura simulada: perfil de prueba, pendiente de medición real.')
                        if r.get('explicacion'):senales_seguimiento.mostrar(r,fecha,explicacion=r['explicacion'])
                    else:
                        st.write('Índice de resultados: '+f"{float(r['indice_resultados']):.1f}")
                        senales_seguimiento.mostrar(r,fecha)
                        pendientes=datos_por_completar(r)
                        if pendientes:st.caption('Completar: '+' · '.join(pendientes))
                    plan=por_dni.get(r['dni'])
                    st.caption('Seguimiento: '+(plan['estado']+' · '+(plan['nombre_responsable'] or 'Sin asignar') if plan else 'Sin iniciar'))
                    if st.button('Revisar seguimiento',key='plan_elegir_'+r['dni']):st.session_state['plan_regatista']=r['dni']
    if not personas:
        st.info('No hay perfiles en esta selección. Puedes iniciar un seguimiento desde la ficha de cualquier regatista.');return
    if st.session_state.get('plan_regatista') not in personas:st.session_state.pop('plan_regatista',None)
    dni=st.selectbox('Regatista para revisar',list(personas),format_func=lambda d:personas[d]['nombre']+' '+personas[d]['apellidos'],key='plan_regatista')
    if pagina_consulta is not None and st.button('Abrir ficha deportiva',key='plan_abrir_ficha'):
        st.session_state['consulta_ficha_directa']=(proveedor,dni)
        st.switch_page(pagina_consulta)
    seguimiento_deportivo.mostrar(proveedor,motor,lectura,dni,expandido=True)
