"""Una lista por embarcación y una cola de excepciones; sin escrituras al abrir."""
import pandas as pd
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError
from services import revision_lotes as servicio, resultados_importados as resultados
from services.deportistas import ValidacionError,ConflictoError


def _recuento_fichas(revision,filas):
    """Cuenta personas del lote, sin duplicarlas por embarcación o resultado."""
    personas={p['id_participante_importado']:p for p in revision['participantes']}
    nuevas={d['participante'] for f in filas for d in f['altas']}
    existentes={d['dni'] for f in filas for d in f['vinculos']}
    ids_filas={f['fila'] for f in filas}
    existentes.update(p['dni_deportista_confirmado'] for p in personas.values()
        if p['id_fila'] in ids_filas and p['dni_deportista_confirmado'])
    return len(existentes),len(nuevas)


def _guardar(proveedor,operacion,identificador,decisiones,version,campos,al_guardar):
    try:
        salida=servicio.guardar_en_proveedor(proveedor,operacion,identificador,decisiones,version,campos)
    except (ValidacionError,ConflictoError) as error:
        st.error(str(error));return
    except (SQLAlchemyError,KeyError,OSError):
        st.error('No se pudo confirmar el guardado. Pulsa Actualizar revisión antes de reintentar.');return
    if operacion=='clubes':
        mensaje=f"Clubes confirmados para {salida['participantes']} participantes. Las propuestas se han actualizado."
    else:
        mensaje=f"{salida['resultados_incorporados']} resultados guardados · {salida['vinculados']} fichas vinculadas · {salida['creados']} fichas nuevas."
        if salida['pendientes']:mensaje+=f" Quedan {salida['pendientes']} embarcaciones para revisar o guardar."
        if salida.get('incidencias'):
            st.session_state['revision_incidencias_guardado'] = salida['incidencias']
    al_guardar(mensaje)


def mostrar(proveedor,motor,lectura,revision,clubes,campos,al_guardar):
    """Devuelve los IDs del único caso que requiere el formulario individual."""
    imp=revision['importacion'];ident=imp['id_importacion']
    prefijo=f'revision_guiada_{proveedor}_{ident}'
    incidencias = st.session_state.pop('revision_incidencias_guardado', [])
    if incidencias:
        st.warning('Estas embarcaciones siguen pendientes. Las demás se han guardado completas.')
        st.dataframe(pd.DataFrame([{'Puesto':i['puesto'],'Participantes':i['nombres'],
            'Qué hay que revisar':i['motivo']} for i in incidencias]),hide_index=True,width='stretch')
    version=resultados.version_resultados(revision)
    try:
        resumen=lectura((proveedor,'revision_lotes',ident,version),servicio.cargar_resumen,motor,ident)
    except (SQLAlchemyError,KeyError,OSError,ValidacionError):
        st.error('No se pudo preparar la revisión. Pulsa Actualizar revisión.');return None
    with st.expander('Opciones de identificación'):
        umbral=st.number_input('Umbral de similitud para fichas nuevas',min_value=.65,max_value=.85,
            value=.75,step=.01,format='%.2f',key=prefijo+'_umbral')
        st.caption('Se mantiene el criterio 0,75. Las coincidencias ambiguas, nombres abreviados y equipos incompletos siguen pendientes.')
        if umbral>.75:st.warning('Un umbral más alto permite más altas, pero aumenta el riesgo de duplicados.')
    plan=servicio.plan_revision_rapida(revision,resumen,umbral,campos)
    if (plan['preparadas'] and not plan['error_regata'] and
            imp['estado'] in ('recibida','extraida','en_revision','parcialmente_importada')):
        try:
            plan=lectura((proveedor,'prevalidacion',ident,plan['version']),servicio.prevalidar_plan,
                motor,ident,plan['version'],umbral,campos)
        except (SQLAlchemyError,KeyError,OSError,ValidacionError,ConflictoError) as error:
            st.error(str(error) if isinstance(error,(ValidacionError,ConflictoError)) else
                'No se pudo comprobar el lote. Pulsa Actualizar revisión antes de guardar.')
            return None
    incorporadas=sum(f['estado']=='importada' for f in revision['filas'])
    existentes,nuevas=_recuento_fichas(revision,plan['preparadas'])
    st.subheader('Resumen de la importación')
    a,b,c,d=st.columns(4)
    a.metric('Fichas existentes',existentes)
    b.metric('Fichas nuevas',nuevas)
    c.metric('Resultados listos',len(plan['preparadas']))
    d.metric('Casos por revisar',len(plan['pendientes']))
    excluidas=sum(f['cumple_criterio'] is False for f in revision['filas'])
    if excluidas:
        st.caption(f'{excluidas} embarcaciones quedan fuera del criterio de incorporación de esta clasificación.')
    if incorporadas:
        st.caption(f'{incorporadas} resultados ya guardados en esta clasificación.')
    if imp['estado']=='completada':
        st.success('Clasificación completada. Los resultados están disponibles en las fichas de los regatistas.');return None
    if imp['estado'] not in ('recibida','extraida','en_revision','parcialmente_importada'):
        st.info('Esta clasificación no admite cambios de identidad.');return None
    if plan['error_regata']:
        st.info('Completa los datos de la regata antes de guardar: '+plan['error_regata'])
    filas=plan['preparadas']
    elegidas=[f['fila'] for f in filas]
    if filas:
        st.caption('Todo lo preparado se guardará junto: se vincularán las fichas existentes, se crearán las nuevas y se incorporarán sus resultados. Solo tienes que resolver los casos dudosos.')
        with st.expander('Ver resultados preparados o ajustar la selección'):
            marco=pd.DataFrame([{'Guardar':True,'Puesto':f['puesto'],'Participantes en la clasificación':f['nombres'],
                'Vincular a fichas existentes':f['fichas_existentes'] or '—',
                'Crear fichas nuevas':f['fichas_nuevas'] or '—','Puntos':f['puntos']}
                for f in filas],index=[f['fila'] for f in filas])
            editado=st.data_editor(marco,hide_index=True,width='stretch',num_rows='fixed',
                disabled=[col for col in marco if col!='Guardar'],key=prefijo+'_preparadas_'+plan['version'][:12],
                column_config={'Guardar':st.column_config.CheckboxColumn('Guardar')})
            elegidas=[int(i) for i,r in editado.iterrows() if r['Guardar']==True]
            st.caption('Las fichas nuevas reciben un identificador provisional TEMP-. DNI y nacimiento desconocidos siguen pendientes, sin impedir el alta.')
        if len(elegidas)!=len(filas):
            elegidas_set=set(elegidas)
            e,n=_recuento_fichas(revision,[f for f in filas if f['fila'] in elegidas_set])
            st.caption(f'Selección: {len(elegidas)} resultados · {e} fichas existentes · {n} fichas nuevas.')
    elif plan['pendientes']:
        st.info('Todavía no hay resultados listos. Resuelve los casos indicados debajo para prepararlos.')
    if filas:
        if st.button(f"Guardar {len(elegidas)} {'resultado preparado' if len(elegidas)==1 else 'resultados preparados'}",type='primary',
                disabled=not elegidas or bool(plan['error_regata']),key=prefijo+'_guardar'):
            _guardar(proveedor,'revision_rapida',ident,dict(filas=elegidas,umbral=umbral,version_plan=plan['version']),
                resumen['version'],campos,al_guardar)
    if not plan['pendientes']:
        if not plan['error_regata']:
            st.caption('No hay casos dudosos. Puedes guardar todos los resultados preparados con un solo botón.')
        return None
    st.divider()
    st.subheader('Solo falta revisar estos casos')
    st.caption('Estos casos quedan fuera del guardado y no bloquean los resultados listos. Cada caso corresponde a una embarcación completa.')
    casos={p['fila']:p for p in plan['pendientes']}
    clave_caso=prefijo+'_caso'
    if st.session_state.get(clave_caso) not in casos:st.session_state.pop(clave_caso,None)
    fila=st.selectbox('Caso que quieres resolver',list(casos),key=clave_caso,
        format_func=lambda i:f"Puesto {casos[i]['puesto']} · {casos[i]['nombres'] or 'Faltan participantes'}")
    caso=casos[fila]
    personas={p['id_participante_importado']:p for p in revision['participantes']}
    grupos=[g for g in resumen['grupos_club'] if any(p['id_fila']==fila for p in g['participantes'])]
    if grupos:
        st.write('Para crear fichas nuevas, identifica su club. La misma decisión se aplicará a las demás apariciones con ese texto. Si vas a vincular una ficha existente, puedes continuar con su identidad debajo.')
        etiquetas={c['id_club']:c['nombre']+' · '+c['federacion'] for c in clubes}
        inversa={v:k for k,v in etiquetas.items()}
        marco=pd.DataFrame([{'Club en el documento':' / '.join(g['textos']),
            'Club identificado':etiquetas.get(g['id_club_propuesto'],'Dejar pendiente'),
            'Participantes':len(g['participantes'])} for g in grupos],index=[g['normalizado'] for g in grupos])
        editado=st.data_editor(marco,hide_index=True,width='stretch',num_rows='fixed',
            disabled=['Club en el documento','Participantes'],key=prefijo+'_clubes_'+resumen['version'][:12]+'_'+str(fila),
            column_config={'Club identificado':st.column_config.SelectboxColumn('Club identificado',options=['Dejar pendiente']+list(inversa))})
        recordar=st.checkbox('Recordar estas equivalencias para próximas clasificaciones',value=True,key=prefijo+'_recordar_clubes')
        decisiones=[dict(normalizado=g['normalizado'],id_club=inversa[editado.loc[g['normalizado'],'Club identificado']],
            recordar=recordar,version=g['version']) for g in grupos if editado.loc[g['normalizado'],'Club identificado'] in inversa]
        if st.button('Guardar equivalencias de clubes',disabled=not decisiones,key=prefijo+'_guardar_clubes'):
            _guardar(proveedor,'clubes',ident,decisiones,None,None,al_guardar)
        st.caption('Puedes dejar sin identificar los clubes dudosos. Solo se guardan las equivalencias indicadas.')
    st.info(caso['motivo'])
    pendientes=[i for i in caso['participantes'] if not personas[i]['dni_deportista_confirmado']]
    return dict(fila=fila,participantes=pendientes or caso['participantes'])
