"""Lista corta por procedencia y edad, con evidencias consultables."""
from datetime import date
from calendar import monthrange
import pandas as pd
import streamlit as st
from services import convocatorias
from services.contexto_deportivo import ALTURAS_TRIPULANTES


def mostrar(proveedor,fecha,motor,lectura,*,pagina_consulta=None,pagina_seguimiento=None):
    st.title('Transición olímpica')
    st.write('Elige el destino, explora los candidatos y añade hasta tres regatistas a tu lista de comparación.')
    st.caption('Son propuestas para observación técnica. El índice resume resultados; no predice talento ni sustituye la decisión de una convocatoria.')
    contexto=lectura((proveedor,'contexto_olimpico',fecha),convocatorias.contexto,motor,fecha)
    catalogo=[c['nombre'] for c in contexto]
    st.markdown('**1. Elige la embarcación de destino**')
    if st.session_state.get('olimpica_destino') not in convocatorias.DESTINOS:st.session_state['olimpica_destino']=next(iter(convocatorias.DESTINOS))
    def elegir_destino(nombre):
        st.session_state['olimpica_destino']=nombre
        st.session_state.pop('olimpica_aplicada',None)
    columnas=st.columns(3)
    for i,nombre in enumerate(convocatorias.DESTINOS):
        with columnas[i%3]:
            st.button(nombre,key='olimpica_barco_'+nombre,width='stretch',type='primary' if st.session_state['olimpica_destino']==nombre else 'secondary',on_click=elegir_destino,args=(nombre,))
    destino=st.session_state['olimpica_destino']
    config=convocatorias.DESTINOS[destino]
    rol=st.selectbox('Puesto', ['Patron','Tripulante'] if config['doble'] else ['Patron'],
        format_func=lambda v:'Patrón' if v=='Patron' else v,key='olimpica_rol_'+destino)
    if rol=='Tripulante':
        st.caption('Se prioriza la franja de altura; dentro de cada franja, sexo y cohorte se usan los resultados. Peso y envergadura no intervienen.')
        with st.expander('Alturas de referencia para tripulantes'):
            st.dataframe(pd.DataFrame([{'Embarcación':d,'Sexo':s,'Mínima (cm)':a,'Recomendada (cm)':f'> {b}','Altura que suma (cm)':f'> {c}'} for (d,s),(a,b,c) in ALTURAS_TRIPULANTES.items() if d==destino]),hide_index=True)
            st.caption('Referencia aportada por el usuario; no es una regla de elegibilidad. Los umbrales recomendada y que suma son estrictos (>). Sin una altura registrada no se atribuye una franja.')
    previstas=[c for c in config['procedencias'] if c in catalogo]
    if rol=='Tripulante' and destino not in ('470','49er','49erFX'):previstas=catalogo
    with st.expander('Cambiar clases de procedencia',expanded=not previstas):
        fuentes=st.multiselect('Clases de procedencia',catalogo,default=previstas,key='olimpica_fuentes_'+destino+'_'+rol)
    st.caption('Procedencias seleccionadas: '+(', '.join(fuentes) if fuentes else 'ninguna')+'.')
    if not fuentes:
        st.info('Selecciona las clases de procedencia que quieres estudiar. No se presupone una ruta de transición para esta embarcación.')
        return
    with st.expander('2. Fecha y criterios de búsqueda',expanded=not bool(st.session_state.get('olimpica_aplicada'))):
        with st.form('propuesta_olimpica'):
            a,b=st.columns(2)
            hasta=a.date_input('Evaluar a fecha de',value=fecha,max_value=fecha,key='olimpica_fecha_'+destino)
            meses=b.selectbox('Periodo de resultados',['Todo el historial',12,24,36,60],format_func=lambda v:v if isinstance(v,str) else f'Últimos {v} meses')
            sexo=st.selectbox('Sexo del puesto',[None,'Femenino','Masculino'],format_func=lambda v:v or 'Ambos, sin formar parejas') if not config['sexo'] else config['sexo']
            if config['sexo']:st.caption('Evento olímpico: '+config['sexo'].lower()+'.')
            if config['doble'] and not config['sexo']:st.caption('Evento mixto: se estudian puestos individuales, sin formar parejas automáticamente.')
            with st.expander('Más criterios: edad y experiencia'):
                exigir=st.checkbox('Exigir experiencia registrada en el mismo puesto',value=rol=='Patron',key='olimpica_exigir_'+destino+'_'+rol) if config['doble'] else False
                categoria=st.selectbox('Categoría de edad de la convocatoria',[None,17,19,21,23],format_func=lambda v:'Sin límite de categoría seleccionado' if v is None else f'Sub{v}',key='olimpica_categoria_'+destino+'_'+rol)
                st.caption('Los plazos de clase y categoría de edad se muestran separados. Los nacimientos simulados solo permiten ensayos.')
                usar_edad=st.checkbox('Delimitar edad de la convocatoria')
                a,b=st.columns(2)
                minima=a.number_input('Edad mínima',0,120,14)
                maxima=b.number_input('Edad máxima',0,120,25)
            cupo=st.selectbox('Perfiles por página',[3,6,9,12],index=1)
            aplicar=st.form_submit_button('Buscar candidatos',type='primary')
    firma=(destino,tuple(fuentes),fecha,rol)
    if aplicar:
        if usar_edad and minima>maxima:
            st.error('La edad mínima supera la máxima.');return
        if meses=='Todo el historial':
            desde=date(1900,1,1)
        else:
            mes=hasta.year*12+hasta.month-1-meses
            desde=date(mes//12,mes%12+1,min(hasta.day,monthrange(mes//12,mes%12+1)[1]))
        st.session_state['olimpica_aplicada']=(firma,dict(hasta=hasta,desde=desde,rol=rol,sexo=sexo,
            exigir=exigir,minima=minima if usar_edad else None,maxima=maxima if usar_edad else None,cupo=cupo,categoria=categoria))
        st.rerun()
    aplicada=st.session_state.get('olimpica_aplicada')
    if not aplicada or aplicada[0]!=firma:
        st.info('Selecciona el puesto y pulsa Buscar candidatos. Puedes empezar con los criterios propuestos.');return
    p=aplicada[1]
    st.markdown('**3. Explora y prepara tu lista de comparación**')
    st.info(destino+' · '+('Patrón' if rol=='Patron' else rol)+' · '+(p['sexo'] or 'Ambos sexos')+(' · Sub'+str(p['categoria']) if p['categoria'] else '')+f" · Evaluación: {p['hasta']:%d/%m/%Y}")
    st.caption(('Todo el historial' if p['desde']==date(1900,1,1) else 'Desde '+p['desde'].strftime('%d/%m/%Y'))+f" hasta {p['hasta']:%d/%m/%Y}. Edad y mediciones se consultan a esa fecha.")
    aplicados=['Procedencias: '+', '.join(fuentes),'Edad: '+(f"{p['minima']}–{p['maxima']} años" if p['minima'] is not None else 'sin rango adicional')]
    if config['doble']:aplicados.append('Exige experiencia en el puesto' if p['exigir'] else 'Permite estudiar un cambio de puesto')
    st.caption('Criterios aplicados · '+' · '.join(aplicados))
    if rol=='Tripulante':
        def leer_tripulantes(*args):return convocatorias.cargar_evidencias(*args,incluir_sin_resultados=True)
        evidencias=lectura((proveedor,'evidencias_tripulantes',tuple(fuentes),p['desde'],p['hasta']),leer_tripulantes,motor,fuentes,p['desde'],p['hasta'])
    else:
        evidencias=lectura((proveedor,'evidencias_olimpicas',tuple(fuentes),p['desde'],p['hasta']),convocatorias.cargar_evidencias,motor,fuentes,p['desde'],p['hasta'])
    resultado=convocatorias.proponer(evidencias,destino=destino,fecha=p['hasta'],rol=p['rol'],sexo=p['sexo'],
        edad_min=p['minima'],edad_max=p['maxima'],exigir_rol=p['exigir'],categoria_sub=p['categoria'])
    propuestas=resultado['propuestas']
    if not propuestas:
        st.info('No hay resultados compatibles. Amplía el periodo, revisa las clases de procedencia o permite estudiar un cambio de puesto.');return
    if any(v.get('edad_simulada') for v in propuestas):
        st.info('Hay propuestas con edades simuladas. Se agrupan por separado para ensayar el seguimiento; hay que verificar los nacimientos antes de valorar una convocatoria real.')
    st.caption(f"{len({v['dni'] for v in propuestas})} regatistas con evidencias compatibles · {sum(v['estado']=='Por confirmar' for v in propuestas)} perfiles de procedencia con datos por confirmar.")
    st.caption('Cada tripulante aparece una vez, agrupado por franja de altura, sexo y cohorte de dos años. Los datos ausentes se mantienen pendientes.' if rol=='Tripulante' else 'Se comparan por separado las clases de procedencia y las franjas de dos años. Una persona puede aparecer en varias procedencias. Los datos ausentes se mantienen pendientes.')
    with st.expander('Criterio del orden'):
        if rol=='Tripulante':st.write('Primero: altura que suma, recomendada y mínima. Dentro de cada franja, sexo y cohorte se ordena por el índice de resultados. La falta de altura o sexo queda por confirmar; estar por debajo de la mínima requiere revisión. No se asigna ventaja adicional por ser cada vez más alto ni se usan los pesos de la tabla.')
        st.write('Índice por resultado: 1.000 internacional, 100 nacional o 10 autonómico, multiplicado por el coeficiente de la clase y dividido entre la raíz del puesto. Los top 10 nacionales e internacionales llevan ×1,25. El índice final es el 70 % del mejor resultado más el 30 % de la media de todos los nacionales e internacionales; si no hay, se usan los autonómicos. Los empates usan mejor resultado y fecha reciente. No ajusta por tamaño de flota ni calidad de rivales.')
        from services.indice_resultados import COEFICIENTES_CLASE
        st.caption('Coeficientes: '+' · '.join(f'{clase} ×{coef:g}' for clase,coef in COEFICIENTES_CLASE.items())+'. Otras clases: ×1.')
    from app import propuestas_vista
    propuestas_vista.mostrar(proveedor,motor,lectura,propuestas,rol,p,firma,pagina_consulta=pagina_consulta,pagina_seguimiento=pagina_seguimiento)


def mostrar_experiencia(persona):
    for experiencia in persona['experiencias']:
        inicio=experiencia['primera'];anios=experiencia['anios_registrados']
        st.caption(experiencia['clase']+(': primer resultado '+inicio.strftime('%d/%m/%Y')+f' · {anios:.1f} años desde ese registro' if inicio else ': inicio por confirmar'))
        for campo,etiqueta in [('limite_clase','Límite de la clase'),('limite_categoria','Categoría de edad de la convocatoria')]:
            horizonte=experiencia[campo]
            if horizonte:
                estado='Finalizada' if horizonte['finalizada'] else f"{horizonte['temporadas']} temporadas de calendario, incluida la actual"
                st.caption(f"{etiqueta}: {horizonte['fin']:%d/%m/%Y} · {estado}"+(' · simulación' if horizonte['simulado'] else ''))
            elif campo=='limite_clase':st.caption('Sin límite de edad configurado para esta clase. En 420, 15–18 es un rango habitual, no un cierre obligatorio.')
    st.caption('El primer resultado no indica necesariamente cuándo empezó a navegar: la experiencia registrada es un mínimo observado, no una penalización por ser nuevo.')
