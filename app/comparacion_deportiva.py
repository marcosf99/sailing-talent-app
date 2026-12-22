"""Comparador de resultados bajo criterios deportivos explícitos."""
from datetime import date
from calendar import monthrange
import pandas as pd
import altair as alt
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError
from services import comparacion_deportiva as servicio
from services.deportistas import ValidacionError,ConflictoError
from app import acceso


def mostrar(proveedor,fecha,motor,lectura,personas):
    st.subheader('Comparación deportiva')
    documentos=tuple(p['dni'] for p in personas)
    clave='comparar_deportivo_'+proveedor+'_'+'_'.join(documentos)
    try:
        filas=lectura((proveedor,'comparacion_deportiva',fecha,documentos),servicio.cargar,motor,documentos,fecha)
    except (SQLAlchemyError,OSError):
        st.warning('No se pudo consultar la comparación deportiva. Comprueba la conexión y la migración 010 de contexto de flota.');return
    filas=servicio.preparar(filas,fecha)
    if not filas:st.info('No hay resultados deportivos hasta esta fecha para los perfiles seleccionados.');return
    clases=sorted({r['clase'] for r in filas})
    if st.session_state.get(clave+'_clase') not in clases:st.session_state.pop(clave+'_clase',None)
    clase=st.selectbox('Clase a comparar',clases,key=clave+'_clase')
    rs=[r for r in filas if r['clase']==clase]
    roles=sorted({r.get('rol') for r in rs},key=lambda r:(r is None,r!='Patron',r or ''))
    niveles=sorted({r['nivel'] for r in rs if r['nivel'] in ('Internacional','Nacional','Autonomico')},key=lambda n:('Internacional','Nacional','Autonomico').index(n))
    if not niveles:st.info('Falta confirmar el nivel de estas regatas para compararlas.');return
    a,b=st.columns(2)
    if st.session_state.get(clave+'_rol') not in roles:st.session_state.pop(clave+'_rol',None)
    rol=a.selectbox('Puesto en la embarcación',roles,format_func=lambda r:'Patrón' if r=='Patron' else r or 'Sin puesto registrado',key=clave+'_rol')
    if st.session_state.get(clave+'_nivel') not in niveles:st.session_state.pop(clave+'_nivel',None)
    nivel=b.selectbox('Nivel de las regatas',niveles,format_func=lambda n:'Autonómico' if n=='Autonomico' else n,key=clave+'_nivel')
    rs=[r for r in rs if r.get('rol')==rol and r['nivel']==nivel]
    if not rs:st.info('No hay resultados con esta combinación de clase, puesto y nivel.');return
    cohortes=sorted({r['cohorte'] for r in rs},key=lambda c:(-len({r['dni'] for r in rs if r['cohorte']==c}),c[0] is None,-(c[0] or 0),c[1]))
    if st.session_state.get(clave+'_cohorte') not in cohortes:st.session_state.pop(clave+'_cohorte',None)
    cohorte=st.selectbox('Edad al competir',cohortes,format_func=servicio.etiqueta_cohorte,key=clave+'_cohorte')
    st.caption('Franjas de dos años en la fecha de cada regata. Inicialmente se propone la franja con más regatistas de la selección representados; las edades simuladas se separan de las registradas.')
    if cohorte[0] is None:st.warning('Nacimiento pendiente: se muestran los resultados sin atribuirles equivalencia por edad.')
    elif cohorte[1]:st.warning('Comparación con edades simuladas: sirve para ensayos y requiere verificar los nacimientos antes de decidir una convocatoria.')
    periodo=st.selectbox('Periodo deportivo',['Todo el historial','Últimos 24 meses'],key=clave+'_periodo')
    desde=None
    if periodo!='Todo el historial':
        ano=fecha.year-2;desde=date(ano,fecha.month,min(fecha.day,monthrange(ano,fecha.month)[1]))
    seleccion=servicio.seleccionar(filas,clase=clase,rol=rol,nivel=nivel,cohorte=cohorte,desde=desde)
    if rol is None:st.caption('El puesto no está documentado: confirma el rol antes de extraer conclusiones técnicas.')
    representados={r['dni'] for r in seleccion}
    faltan=[p['nombre']+' '+p['apellidos'] for p in personas if p['dni'] not in representados]
    if faltan:st.info('Sin resultados en esta selección: '+'; '.join(faltan)+'. Se mantienen en el resumen sin puntuación.')
    tabla_resumen=pd.DataFrame(servicio.resumen(seleccion,personas))
    if nivel=='Internacional':tabla_resumen=tabla_resumen.drop(columns=['Mediana relativa (0–100)','Regatas con flota confirmada'])
    st.dataframe(tabla_resumen,hide_index=True,width='stretch')
    st.caption('La participación indica cuánta evidencia hay; no suma una ventaja deportiva. La experiencia es tiempo desde la primera regata conocida de la clase hasta cada resultado, no los años reales de práctica. No se modifica el índice existente.')
    if len(representados)<2:st.info('Solo hay evidencia de un perfil, o de ninguno, en esta combinación; no permite una comparación entre los seleccionados.')
    if not seleccion:return
    if nivel=='Internacional':
        relativa=False
        st.caption('Internacionales: puesto general publicado, sin ajuste por número de participantes ni posición relativa de flota.')
    else:
        medida=st.radio('Cómo representar el resultado',['Puesto general','Posición relativa en la flota'],horizontal=True,key=clave+'_medida')
        relativa=medida=='Posición relativa en la flota'
        st.caption('Posición relativa = 100 × (puesto − 1) / (flota total − 1): 0 es el primer puesto y 100 el último. Requiere flota completa y fuente confirmadas; no estima la calidad de rivales ni altera los puestos.')
    puntos=[r for r in seleccion if r.get('puesto') and r['puesto']>0 and (not relativa or r['relativa'] is not None)]
    if relativa and len(puntos)<len(seleccion):st.info(f'{len(seleccion)-len(puntos)} resultados no tienen una flota válida para representarlos de forma relativa; siguen disponibles en el detalle.')
    if puntos:
        marco=pd.DataFrame([{'Regatista':r['nombre']+' '+r['apellidos']+' · '+r['dni'],'Fecha':r['fecha_inicio'],
            'Regata':r['competicion'],'Resultado':r['relativa'] if relativa else r['puesto'],'Puesto':r['puesto'],
            'Flota total':r.get('participantes_flota') if nivel!='Internacional' else None,
            'Edad al competir':str(r['edad'])+(' · simulada' if r.get('simulada') else '') if r['edad'] is not None else 'Pendiente',
            'Años desde primera regata conocida':r['anios_desde_primer_registro']} for r in puntos])
        pistas=['Regatista:N','Regata:N',alt.Tooltip('Fecha:T',format='%d/%m/%Y'),'Puesto:Q','Resultado:Q']
        if nivel!='Internacional':pistas.append('Flota total:Q')
        pistas+=['Edad al competir:N',alt.Tooltip('Años desde primera regata conocida:Q',format='.1f')]
        grafico=alt.Chart(marco).mark_point(filled=True,size=95).encode(
            x=alt.X('Fecha:T',axis=alt.Axis(format='%m/%Y'),title='Fecha de la regata'),
            y=alt.Y('Resultado:Q',title='Posición relativa (0 mejor, 100 último)' if relativa else 'Puesto general',scale=alt.Scale(reverse=True,zero=False)),
            color='Regatista:N',shape='Regatista:N',tooltip=pistas).properties(height=280).interactive()
        st.altair_chart(grafico,use_container_width=True)
    comunes=servicio.compartidas(seleccion,personas)
    with st.expander('Regatas compartidas entre los perfiles'):
        if comunes:st.dataframe(pd.DataFrame(comunes),hide_index=True,width='stretch')
        else:st.info('No hay regatas compartidas con estos filtros. Comparar campeonatos distintos requiere valorar su contexto.')
        st.caption('Se conservan los puestos empatados; no se calculan victorias entre deportistas a partir de participaciones distintas.')
    with st.expander('Detalle de los resultados comparados'):
        detalle=pd.DataFrame([{'Regatista':r['nombre']+' '+r['apellidos'],'Regata':r['competicion'],'Fecha':r['fecha_inicio'],'Puesto':r['puesto'],
            'Posición relativa':r['relativa'],'Contexto de flota':r['motivo_flota'],'Flota total':r.get('participantes_flota') if nivel!='Internacional' else None,
            'Fuente de flota':r.get('fuente_flota') if nivel!='Internacional' else None,'Edad al competir':r['edad'],'Nacimiento simulado':bool(r.get('simulada'))} for r in seleccion])
        if nivel=='Internacional':detalle=detalle.drop(columns=['Posición relativa','Contexto de flota','Flota total','Fuente de flota'])
        st.dataframe(detalle,hide_index=True,width='stretch')
    if nivel!='Internacional' and acceso.puede_editar():editar_flota(proveedor,seleccion,clave)


def editar_flota(proveedor,filas,clave):
    with st.expander('Completar la flota total de una regata'):
        st.caption('Usa el total de embarcaciones de la misma clasificación general que publica el puesto. No uses el número de deportistas importados, el mayor puesto guardado ni el total de una categoría distinta.')
        eventos={r['id_competicion']:r for r in filas}
        if st.session_state.get(clave+'_evento_flota') not in eventos:st.session_state.pop(clave+'_evento_flota',None)
        identificador=st.selectbox('Regata para completar flota',list(eventos),format_func=lambda i:eventos[i]['competicion']+' · '+eventos[i]['fecha_inicio'].strftime('%d/%m/%Y'),key=clave+'_evento_flota')
        r=eventos[identificador]
        with st.form(clave+'_flota_'+str(identificador)):
            total=st.number_input('Total de embarcaciones en la clasificación general',min_value=1,max_value=100000,value=r.get('participantes_flota'),step=1,placeholder='Sin confirmar')
            fuente=st.text_input('Fuente del total de flota',value=r.get('fuente_flota') or '',max_chars=1000,placeholder='Documento, página o enlace a la clasificación oficial')
            confirmar=st.checkbox('He comprobado que es la flota completa de esa clasificación general.')
            guardar=st.form_submit_button('Guardar contexto de flota')
        if guardar:
            if not confirmar:st.error('Confirma la comprobación de la flota antes de guardar.');return
            try:servicio.guardar_flota_en_proveedor(proveedor,identificador,total,fuente,(r.get('participantes_flota'),r.get('fuente_flota')))
            except (ValidacionError,ConflictoError) as e:st.error(str(e))
            except (SQLAlchemyError,OSError):st.error('No se pudo confirmar el guardado. Actualiza los datos antes de reintentar.')
            else:st.session_state['lecturas']={};st.rerun()
