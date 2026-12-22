"""Lista corta por procedencia y edad, con evidencias consultables."""
from datetime import date
from calendar import monthrange
from collections import defaultdict
import pandas as pd
import streamlit as st
from services import convocatorias
from services.contexto_deportivo import ALTURAS_TRIPULANTES
from app import datos


def mostrar(proveedor,fecha,motor,lectura):
    st.title('Propuestas de transición olímpica')
    st.write('Elige una embarcación y un puesto para explorar perfiles con resultados registrados.')
    st.caption('Son propuestas para observación técnica. El índice resume resultados; no predice talento ni sustituye la decisión de una convocatoria.')
    contexto=lectura((proveedor,'contexto_olimpico',fecha),convocatorias.contexto,motor,fecha)
    catalogo=[c['nombre'] for c in contexto]
    destino=st.selectbox('Embarcación olímpica',list(convocatorias.DESTINOS),key='olimpica_destino')
    config=convocatorias.DESTINOS[destino]
    rol=st.selectbox('Puesto', ['Patron','Tripulante'] if config['doble'] else ['Patron'],
        format_func=lambda v:'Patrón' if v=='Patron' else v,key='olimpica_rol_'+destino)
    if rol=='Tripulante':
        st.caption('Se prioriza la franja de altura; dentro de cada franja, sexo y cohorte se usan los resultados. Peso y envergadura no intervienen.')
        with st.expander('Alturas de referencia para tripulantes'):
            st.dataframe(pd.DataFrame([{'Embarcación':d,'Sexo':s,'Mínima (cm)':a,'Recomendada (cm)':f'> {b}','Altura que suma (cm)':f'> {c}'} for (d,s),(a,b,c) in ALTURAS_TRIPULANTES.items() if d==destino]),hide_index=True)
            st.caption('Referencia aportada por el usuario; no es una regla de elegibilidad. Los umbrales recomendada y que suma son estrictos (>). Sin una altura registrada no se atribuye una franja.')
    fuentes=st.multiselect('Clases de procedencia',catalogo,
        default=catalogo if rol=='Tripulante' else [c for c in config['procedencias'] if c in catalogo],key='olimpica_fuentes_'+destino+'_'+rol)
    if not fuentes:
        st.info('Selecciona las clases de procedencia que quieres estudiar. No se presupone una ruta de transición para esta embarcación.')
        return
    ultimas=[c['ultima'] for c in contexto if c['nombre'] in fuentes and c['ultima']]
    referencia=max(ultimas) if ultimas else fecha
    with st.form('propuesta_olimpica'):
        a,b=st.columns(2)
        hasta=a.date_input('Evaluar a fecha de',value=referencia,max_value=fecha,key='olimpica_fecha_'+destino)
        meses=b.selectbox('Periodo de resultados',['Todo el historial',12,24,36,60],
            format_func=lambda v:v if isinstance(v,str) else f'Últimos {v} meses')
        sexo=st.selectbox('Sexo del puesto',[None,'Femenino','Masculino'],
            format_func=lambda v:v or 'Ambos, sin formar parejas') if not config['sexo'] else config['sexo']
        if config['sexo']:st.caption('Evento olímpico: '+config['sexo'].lower()+'.')
        if config['doble'] and not config['sexo']:
            st.caption('470 y Nacra 17 son eventos mixtos. Esta pantalla estudia puestos individuales; no forma una tripulación automáticamente.')
        exigir=st.checkbox('Exigir experiencia registrada en el mismo puesto',value=rol=='Patron',key='olimpica_exigir_'+destino+'_'+rol) if config['doble'] else False
        categoria=st.selectbox('Categoría de edad de la convocatoria',[None,17,19,21,23],
            format_func=lambda v:'Absoluta / sin límite de categoría seleccionado' if v is None else f'Sub{v}',key='olimpica_categoria_'+destino+'_'+rol)
        st.caption('El plazo de la categoría de edad se muestra separado del límite de la clase de procedencia, cuando esté definido. Una edad simulada solo permite ensayar este filtro.')
        usar_edad=st.checkbox('Delimitar edad de la convocatoria')
        a,b=st.columns(2)
        minima=a.number_input('Edad mínima',0,120,14)
        maxima=b.number_input('Edad máxima',0,120,25)
        cupo=st.number_input('Perfiles por franja de altura, sexo y edad' if rol=='Tripulante' else 'Perfiles por grupo de procedencia y edad',1,30,5)
        aplicar=st.form_submit_button('Generar propuestas',type='primary')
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
    aplicada=st.session_state.get('olimpica_aplicada')
    if not aplicada or aplicada[0]!=firma:
        st.info('Configura el objetivo y pulsa Generar propuestas.');return
    p=aplicada[1]
    st.caption(f"Resultados del {p['desde']:%d/%m/%Y} al {p['hasta']:%d/%m/%Y}. Edad y mediciones referidas a esa fecha. Cambia la fecha para evaluar una convocatoria actual.")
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
    disponibles={}
    listas=st.tabs(['Para observación','Datos por confirmar'])
    for tab,estado in zip(listas,('Para observación','Por confirmar')):
        with tab:
            grupos=defaultdict(list)
            for candidato in propuestas:
                if candidato['estado']==estado:
                    grupo=(candidato['franja_altura']+' · '+(candidato.get('sexo') or 'Sexo pendiente'),candidato['grupo_edad']) if rol=='Tripulante' else (candidato['clase'],candidato['grupo_edad'])
                    grupos[grupo].append(candidato)
            if not grupos:st.info('No hay perfiles en este apartado con los criterios aplicados.')
            for (clase,edad),personas in grupos.items():
                st.subheader(clase+' · '+edad)
                st.caption(f'{len(personas)} perfiles compatibles; se muestran {min(p["cupo"],len(personas))}.')
                for persona in personas[:p['cupo']]:
                    disponibles[persona['dni']]=persona
                    with st.container(border=True):
                        st.markdown('**'+persona['nombre']+' '+persona['apellidos']+'**')
                        st.caption((persona.get('club') or 'Club pendiente')+' · '+(persona.get('federacion') or 'Federación pendiente'))
                        a,b,c=st.columns(3)
                        a.metric('Índice de resultados',f"{persona['indice']:.1f}" if persona['regatas'] else 'Sin resultados')
                        b.metric('Regatas',persona['regatas'])
                        c.metric('Edad',persona['edad'] if persona['edad'] is not None else 'Pendiente')
                        if persona.get('edad_simulada'):st.caption('Edad simulada · verificar antes de una convocatoria real')
                        if persona.get('medicion_simulada'):st.warning('Antropometría simulada: esta franja de altura solo sirve para ensayos.')
                        mejor=persona['mejor']
                        if rol=='Tripulante':st.write('Altura registrada: '+(str(persona['altura'])+' cm' if persona.get('altura') is not None else 'Pendiente')+' · '+persona['franja_altura'])
                        if mejor:st.write(f"Mejor evidencia: {mejor['puesto']}.º · {mejor['competicion']} · {mejor['nivel']} · {mejor['fecha_inicio']:%d/%m/%Y}")
                        else:st.caption('Sin resultados en el periodo: la propuesta se basa en la altura registrada, no en un rendimiento supuesto.')
                        mostrar_experiencia(persona)
                        if persona['pendientes']:st.warning(' · '.join(persona['pendientes']))
                        if persona['adaptacion']:st.caption('Requiere valorar adaptación al puesto solicitado.')
                        with st.expander('Resultados y contexto físico'):
                            st.dataframe(pd.DataFrame([{'Regata':r['competicion'],'Fecha':r['fecha_inicio'],'Nivel':r['nivel'],'Puesto':r['puesto']} for r in persona['evidencias']]),hide_index=True)
                            st.write('Última medición: '+str(persona.get('fecha_medicion') or 'Sin registrar'))
                            st.write(' · '.join(f'{etiqueta}: {persona.get(campo) if persona.get(campo) is not None else "Pendiente"} {unidad}' for campo,etiqueta,unidad in [('altura','Altura','cm'),('peso','Peso','kg'),('envergadura','Envergadura','cm')]))
    st.subheader('Comparar la lista corta')
    seleccion=st.multiselect('Elige hasta tres perfiles',list(disponibles),max_selections=3,
        format_func=lambda d:disponibles[d]['nombre']+' '+disponibles[d]['apellidos']+' · '+d)
    if seleccion:
        from app import candidatos,consulta_informes
        comparados=lectura((proveedor,'comparar',p['hasta'],tuple(seleccion)),datos.comparar,motor,seleccion,p['hasta'])
        if comparados:
            st.dataframe(candidatos.tabla_comparacion(comparados),hide_index=True,width='stretch')
            from app import comparacion_deportiva
            comparacion_deportiva.mostrar(proveedor,p['hasta'],motor,lectura,comparados)
            candidatos.mostrar_comparacion_fisica(proveedor,p['hasta'],motor,lectura,comparados)
            consulta_informes.mostrar_comparacion(proveedor,p['hasta'],motor,lectura,comparados)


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
