"""Seguimiento operativo, con permisos y registro de decisiones del técnico."""
from datetime import date
import pandas as pd
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError
from app import acceso
from services import informes,planes_seguimiento as planes
from services.deportistas import ValidacionError,ConflictoError


def mostrar(proveedor,motor,lectura,dni,*,expandido=False):
    with st.expander('Seguimiento y próxima acción',expanded=expandido):
        if st.session_state.pop('plan_guardado',False):st.success('Seguimiento guardado; historial conservado.')
        st.caption('Plan de trabajo vigente, independiente de la fecha de consulta deportiva. No implica una convocatoria ni una valoración automática de talento.')
        try:
            historial=lectura((proveedor,'seguimiento',dni),planes.historial,motor,dni)
            actual=historial[0] if historial else None
            if actual:
                st.write('**'+actual['estado']+' · Prioridad '+actual['prioridad']+'**')
                st.write('Responsable: '+(actual['nombre_responsable'] or 'Sin asignar'))
                st.write('Motivo: '+actual['motivo'])
                if actual['proxima_accion']:st.write('Próxima acción: '+actual['proxima_accion'])
                if actual['fecha_revision']:
                    st.write('Revisión: '+actual['fecha_revision'].strftime('%d/%m/%Y'))
                    if actual['fecha_revision']<date.today():st.warning('Revisión vencida: actualiza la próxima acción tras revisarla.')
                st.caption('Versión '+str(actual['version'])+' · Actualizado por '+actual['actualizado_por']+' · '+str(actual['actualizado_en']))
            else:st.info('Este regatista todavía no tiene un plan de seguimiento.')
            if st.button('Actualizar seguimiento',key='plan_actualizar_'+dni):
                st.session_state['lecturas']={};st.rerun()
            if acceso.puede_editar():
                tecnicos=lectura((proveedor,'tecnicos'),informes.listar_tecnicos,motor)
                mapa={t['dni']:t['nombre']+' '+t['apellidos'] for t in tecnicos}
                original=actual or dict(estado=planes.ESTADOS[0],prioridad='Normal',responsable=None,motivo='',proxima_accion='',fecha_revision=date.today(),version=0)
                clave=f"plan_{proveedor}_{dni}_{original['version']}"
                estado=st.selectbox('Estado del seguimiento',planes.ESTADOS,index=planes.ESTADOS.index(original['estado']),key=clave+'_estado')
                with st.form(clave):
                    responsable=st.selectbox('Técnico responsable',[None]+list(mapa),index=([None]+list(mapa)).index(original['responsable']),format_func=lambda d:mapa[d] if d else 'Sin asignar',key=clave+'_responsable')
                    prioridad=st.selectbox('Prioridad de trabajo',planes.PRIORIDADES,index=planes.PRIORIDADES.index(original['prioridad']))
                    motivo=st.text_area('Motivo y observaciones',value=original['motivo'],max_chars=2000)
                    if estado!='Cerrado':
                        accion=st.text_area('Próxima acción',value=original['proxima_accion'] or '',max_chars=1000)
                        revision=st.date_input('Fecha de próxima revisión',value=original['fecha_revision'] or date.today(),format='DD/MM/YYYY')
                    else:
                        accion=None;revision=None
                        st.caption('Al cerrar se retiran la acción y fecha pendientes del plan vigente. Las versiones anteriores se conservan.')
                    guardar=st.form_submit_button('Guardar seguimiento',type='primary')
                if guardar:
                    try:
                        planes.guardar_en_proveedor(proveedor,dict(dni_deportista=dni,responsable=responsable,estado=estado,prioridad=prioridad,motivo=motivo,proxima_accion=accion,fecha_revision=revision),original['version'])
                    except (ValidacionError,ConflictoError) as e:st.error(str(e))
                    except (SQLAlchemyError,OSError):st.error('No se pudo confirmar el guardado. Actualiza el seguimiento antes de reintentar.')
                    else:
                        st.session_state['lecturas']={}
                        st.session_state['plan_guardado']=True
                        st.rerun()
            if historial:
                with st.expander('Historial de decisiones'):
                    st.dataframe(pd.DataFrame([{'Versión':r['version'],'Estado':r['estado'],'Responsable':r['nombre_responsable'] or 'Sin asignar','Prioridad':r['prioridad'],'Motivo':r['motivo'],'Próxima acción':r['proxima_accion'],'Revisión':r['fecha_revision'],'Usuario':r['actualizado_por'],'Guardado':str(r['actualizado_en'])} for r in historial]),hide_index=True,width='stretch')
        except (SQLAlchemyError,OSError):
            st.error('No se pudo consultar el seguimiento. Revisa la conexión y que esté aplicada la migración 009.')
