"""Información para decidir a quién seguir, con el contexto de cada resultado."""
import pandas as pd
import streamlit as st
from services import seguimiento
from services.indice_resultados import COEFICIENTES_CLASE
from app import candidatos


def mostrar_lista(filas,fecha,*,orden='Resultados ponderados',desde=None,clases=()):
    st.subheader('Explorar regatistas')
    # La base ordena antes del límite; no reordenar aquí un subconjunto alfabético.
    with st.expander('Cómo se ordenan los resultados'):
        st.write('Cada resultado recibe 1.000 puntos de índice si es internacional, 100 si es nacional y 10 si es autonómico, multiplicados por el coeficiente de su clase y divididos entre la raíz cuadrada del puesto general. Después se eligen los tres mejores, que aportan el 100 %, 50 % y 25 % de su valor.')
        st.write('Coeficientes de clase: '+' · '.join(f'{clase} ×{coef:g}' for clase,coef in COEFICIENTES_CLASE.items())+'. Las clases sin coeficiente específico usan ×1.')
        st.write('En empate se compara el mejor resultado individual, después el mejor puesto internacional, nacional y autonómico, y finalmente la fecha más reciente. Si persiste, se usa un identificador estable sin atribuir superioridad deportiva.')
        st.caption('Ejemplo en Optimist: un 4.º internacional aporta 500; en 420, 1.000; en ILCA 6, 1.500. A igual clase y puesto, un resultado internacional vale diez veces uno nacional. No se suman los puntos publicados por regatas distintas. Las participaciones sin puesto no puntúan.')
    contexto=('Desde '+desde.strftime('%d/%m/%Y')) if desde else 'Todo el historial'
    st.caption(contexto+' hasta '+fecha.strftime('%d/%m/%Y')+' · '+(', '.join(clases) if clases else 'Todas las clases')+'.')
    st.caption(f'{len(filas)} fichas · {sum(p.get("fecha_nacimiento") is None for p in filas)} sin fecha de nacimiento. Selecciona debajo un regatista para abrir su historial.')
    tarjetas=st.columns(3)
    for i,p in enumerate(filas):
        with tarjetas[i%3].container(border=True):
            st.markdown('**'+p['nombre']+' '+p['apellidos']+'**')
            st.caption(p.get('club') or 'Club pendiente')
            st.write(p.get('clases_navegadas') or p.get('clases_activas') or 'Sin trayectoria registrada')
            st.caption(candidatos.edad_en_medicion(p.get('fecha_nacimiento'),fecha))
            indice=f"{float(p.get('indice_resultados') or 0):.2f}".replace('.',',')
            st.markdown(f'Índice de resultados: **{indice}**')
            st.write(' · '.join(f'{etiqueta}: {p.get(campo) or "—"}' for campo,etiqueta in
                [('mejor_internacional','Mejor internacional'),('mejor_nacional','Mejor nacional')]))
            if p.get('participaciones'):
                st.caption(f'{p["participaciones"]} regatas en el periodo · Última: {p.get("ultima_regata")}')
            else:
                st.caption('Sin resultados en el periodo seleccionado. La ficha se muestra por los filtros de búsqueda o su trayectoria histórica, sin valoración deportiva en este periodo.')
            if st.button('Abrir historial',key='consulta_abrir_'+p['dni']):
                st.session_state['regatista']=p['dni']
    marco=pd.DataFrame([{
        'Regatista':p['nombre']+' '+p['apellidos'],
        'Índice de resultados':round(float(p.get('indice_resultados') or 0),2),
        'Resultados valorados':p.get('resultados_valorados',0),'Club':p.get('club') or 'Sin club',
        'Federación':p.get('federacion') or 'Sin federación',
        'Año nacimiento':p['fecha_nacimiento'].year if p.get('fecha_nacimiento') else None,
        'Edad':candidatos.edad_en_medicion(p.get('fecha_nacimiento'),fecha),
        'Clases de su trayectoria':p.get('clases_navegadas') or p.get('clases_activas') or 'Sin trayectoria registrada',
        'Clases activas':p.get('clases_activas') or 'Sin unidad activa',
        'Regatas':p.get('participaciones',0),'Nacionales':p.get('nacionales',0),
        'Internacionales':p.get('internacionales',0),'Mejor autonómico':p.get('mejor_autonomico'),'Mejor nacional':p.get('mejor_nacional'),
        'Mejor internacional':p.get('mejor_internacional'),'Última regata':p.get('ultima_regata'),
    } for p in filas])
    for col in ('Año nacimiento','Regatas','Nacionales','Internacionales','Mejor nacional','Mejor internacional','Mejor autonómico','Resultados valorados'):
        marco[col]=pd.to_numeric(marco[col],errors='coerce').astype('Int64')
    detalle=st.checkbox('Mostrar todas las columnas deportivas',key='consulta_detalle_deportivo')
    columnas=None if detalle else ['Regatista','Índice de resultados','Año nacimiento','Club',
        'Clases de su trayectoria','Clases activas','Mejor internacional','Mejor nacional','Regatas']
    with st.expander('Ver tabla de resultados'):
        st.dataframe(marco,hide_index=True,width='stretch',column_order=columnas,
            column_config={'Índice de resultados':st.column_config.NumberColumn(format='%.2f',
                help='Tres mejores resultados ponderados por nivel, clase y puesto dentro del periodo y las clases seleccionados.')})
    st.caption('El índice, los recuentos y los mejores puestos usan el periodo y las clases seleccionados. Cada competición cuenta una vez por regatista; en dobles ambos miembros comparten el resultado. Es un orden de resultados registrados, no una estimación del talento: no ajusta por edad, tamaño de flota ni calidad de participantes. Usa los años de nacimiento para comparar edades similares.')
    return filas


def mostrar_resumen(contenido,fecha):
    filas=seguimiento.resumen_deportivo(contenido['resultados'],fecha)
    st.subheader('Resumen deportivo por año, clase y nivel')
    if not filas:
        st.info('Aún no hay resultados para construir un resumen deportivo.');return
    marco=pd.DataFrame(filas).rename(columns=dict(temporada='Año',clase='Clase',nivel='Nivel',
        regatas='Regatas',mejor_puesto='Mejor puesto',podios='Podios',ultima_regata='Última regata'))
    marco['Mejor puesto']=pd.to_numeric(marco['Mejor puesto'],errors='coerce').astype('Int64')
    st.dataframe(marco,hide_index=True,width='stretch')
    st.caption('Año natural de inicio de la regata. No se suman puntos de pruebas distintas ni se compara un puesto autonómico con uno internacional. El historial puede estar incompleto.')
