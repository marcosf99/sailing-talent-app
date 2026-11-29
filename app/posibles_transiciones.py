"""Revisión de actividad de Optimist y cierre manual por lotes."""
from datetime import date
import hashlib

import pandas as pd
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from services import actividad_optimist as servicio


def mostrar(proveedor,motor,lectura):
    st.subheader('Posibles transiciones desde Optimist')
    st.write('Revisa las unidades abiertas a partir de sus resultados registrados. Competir en otra clase es un indicio de transición; ambas pueden seguir activas.')
    hoy=date.today()
    st.caption(f'Gestión a fecha de hoy: {hoy:%d/%m/%Y}. La ausencia de resultados no confirma el abandono ni fija una fecha de cierre.')
    mensaje=st.session_state.pop('actividad_optimist_guardado',None)
    if mensaje:st.success(mensaje)
    meses=st.select_slider('Meses sin resultados de Optimist para señalar inactividad',
                           options=[6,12,18,24,36],value=12,key='actividad_optimist_meses')
    if st.button('Actualizar actividad',key='actividad_optimist_actualizar'):
        st.session_state['lecturas']={}
    try:
        unidades=lectura((proveedor,'actividad_optimist',hoy,meses),servicio.revisar,motor,hoy,meses)
    except (SQLAlchemyError,KeyError,OSError):
        st.error('No se pudo consultar la actividad de Optimist. Revisa la conexión y actualiza los datos.')
        return
    if not unidades:
        st.info('No hay unidades abiertas de Optimist para revisar.')
        return
    a,b,c=st.columns(3)
    a.metric('Unidades abiertas',len(unidades))
    b.metric('Posibles transiciones',sum(u['posible_transicion'] for u in unidades))
    c.metric('Nacimiento pendiente',sum(u['fecha_nacimiento'] is None for u in unidades))
    federaciones=sorted({u['federacion'] for u in unidades if u['federacion']})
    federacion=st.selectbox('Federación', ['Todas']+federaciones,key='actividad_optimist_federacion')
    filtradas=[u for u in unidades if federacion=='Todas' or u['federacion']==federacion]
    clubes=sorted({u['club'] for u in filtradas if u['club']})
    club=st.selectbox('Club',['Todos','Sin club']+clubes,key='actividad_optimist_club')
    texto=st.text_input('Buscar regatista',key='actividad_optimist_buscar').strip().casefold()
    solo_casos=st.checkbox('Mostrar solo casos para revisar',value=True,key='actividad_optimist_solo_casos')
    filtradas=[u for u in filtradas if (club=='Todos' or (club=='Sin club' and not u['club']) or club==u['club'])
               and texto in u['nombre'].casefold()
               and (not solo_casos or u['motivos']!=['Actividad reciente en Optimist'])]
    if not filtradas:
        st.info('No hay unidades que cumplan estos filtros.')
        return
    anomalias=[u for u in filtradas if not u['permite_cierre']]
    if anomalias:
        st.warning('Hay unidades con miembros o roles incorrectos. Revísalas individualmente antes de cerrarlas.')
        st.dataframe(pd.DataFrame([{'Unidad':u['id_unidad'],'Regatista':u['nombre'],'Motivo':' · '.join(u['motivos'])}
                                   for u in anomalias]),hide_index=True,width='stretch')
    revisables=[u for u in filtradas if u['permite_cierre']]
    if not revisables:return
    mapa={u['id_unidad']:u for u in revisables}
    marco=pd.DataFrame([{'Cerrar':False,'Unidad':u['id_unidad'],'Regatista':u['nombre'],
        'Club':u['club'],'Federación':u['federacion'],'Nacimiento':u['fecha_nacimiento'],
        'Última Optimist':u['ultima_optimist'],'Desde otra clase':u['primera_posterior'],
        'Clases posteriores':', '.join(u['clases_posteriores']),
        'Indicios':' · '.join(u['motivos']),'Fecha de cierre':None} for u in revisables])
    version=hashlib.sha256(str([(u['id_unidad'],u['version']) for u in revisables]).encode()).hexdigest()[:16]
    st.caption('Selecciona las unidades que realmente hayan finalizado y escribe su fecha de cierre. No se propone una fecha a partir de la última regata. El nacimiento pendiente se completa desde Gestión de deportistas.')
    editado=st.data_editor(marco,hide_index=True,width='stretch',
        key=f'actividad_optimist_editor_{proveedor}_{version}',
        disabled=[c for c in marco.columns if c not in ('Cerrar','Fecha de cierre')],
        column_config={
            'Cerrar':st.column_config.CheckboxColumn('Cerrar'),
            'Fecha de cierre':st.column_config.DateColumn('Fecha de cierre elegida',format='DD/MM/YYYY',min_value=date(1900,1,1),max_value=hoy),
            'Nacimiento':st.column_config.DateColumn(format='DD/MM/YYYY'),
            'Última Optimist':st.column_config.DateColumn(format='DD/MM/YYYY'),
            'Desde otra clase':st.column_config.DateColumn(format='DD/MM/YYYY')})
    seleccionadas=editado[editado['Cerrar']==True]
    confirmar=st.checkbox('Confirmo que estas unidades han finalizado y he revisado sus fechas de cierre.',
                           key=f'actividad_optimist_confirmar_{proveedor}_{version}')
    if st.button('Cerrar unidades seleccionadas',type='primary',key='actividad_optimist_cerrar',
                 disabled=seleccionadas.empty or not confirmar):
        decisiones=[]
        for _,fila in seleccionadas.iterrows():
            unidad=mapa[int(fila['Unidad'])]
            valor=fila['Fecha de cierre']
            if pd.isna(valor):
                st.error(f"{unidad['nombre']} · unidad {unidad['id_unidad']}: indica la fecha de cierre.")
                return
            fecha=valor.date() if isinstance(valor,pd.Timestamp) else valor
            decisiones.append(dict(id_unidad=unidad['id_unidad'],fecha_fin=fecha,version=unidad['version']))
        try:
            with st.spinner('Guardando cierres…'):
                total=servicio.cerrar_en_proveedor(proveedor,decisiones,confirmar=True)
        except (servicio.ValidacionError,servicio.ConflictoError) as error:
            st.error(str(error)+' No se cerró ninguna unidad del lote.')
            return
        except (SQLAlchemyError,KeyError,OSError):
            st.error('No se pudo confirmar el guardado. Actualiza la actividad antes de reintentar.')
            return
        st.session_state['lecturas']={}
        st.session_state['actividad_optimist_guardado']=f'{total} unidad(es) finalizada(s). Se conservan sus resultados e historial.'
        st.rerun()
