"""Tabla de candidatos: solo la selección temporal es editable."""
from hashlib import sha256
import pandas as pd
import streamlit as st


def clave(persona):return persona['dni']+'::'+persona['clase']


def actualizar_seleccion(actuales,visibles,elegidos):
    """Reemplaza solo esta página; conserva personas ocultas y limita a tres."""
    por_clave={clave(p):p['dni'] for p in visibles}
    if any(c not in por_clave for c in elegidos):raise ValueError('La selección ya no corresponde a esta página. Actualiza la vista.')
    ids_visibles=set(por_clave.values())
    ids_elegidos={por_clave[c] for c in elegidos}
    nuevos=list(dict.fromkeys([d for d in actuales if d not in ids_visibles or d in ids_elegidos]+[por_clave[c] for c in elegidos]))
    if len(nuevos)>3:
        raise ValueError('Puedes comparar hasta tres regatistas. Hay selecciones en otras páginas o grupos; retira alguna o desmarca candidatos de esta página.')
    return nuevos


def marco_candidatos(visibles,seleccionados,rol):
    filas=[]
    for p in visibles:
        experiencias=p.get('experiencias',[])
        experiencia=' · '.join(e['clase']+': '+f"{e['anios_registrados']:.1f} años" for e in experiencias if e.get('anios_registrados') is not None)
        tendencias=p.get('explicacion',{}).get('tendencias',[])
        t=tendencias[0] if tendencias else None
        progresion=(f"{t['media_anterior']:g} → {t['media_reciente']:g} · {t['clase_tendencia']} · {t['nivel_tendencia']} · "+
            ('Patrón' if t['rol_tendencia']=='Patron' else t['rol_tendencia'])) if t else 'Sin bloque comparable'
        pendientes=list(p.get('pendientes',[]))
        pendientes+=p.get('explicacion',{}).get('acciones',[])
        if p.get('edad_simulada'):pendientes.append('Verificar nacimiento simulado')
        if p.get('medicion_simulada'):pendientes.append('Verificar antropometría simulada')
        fila={'Comparar':p['dni'] in seleccionados,'Regatista':p['nombre']+' '+p['apellidos'],
            'Edad':('Pendiente' if p.get('edad') is None else str(p['edad'])+' años')+(' · simulada' if p.get('edad_simulada') else ''),
            'Experiencia registrada':experiencia or 'Sin registros',
            'Índice':float(p['indice']) if p.get('regatas') else None,
            'Progresión de puestos':progresion,'Club':p.get('club') or 'Pendiente',
            'Procedencia':p['clase'],'Rol registrado':', '.join('Patrón' if r=='Patron' else r for r in p.get('roles',[])) or 'Pendiente',
            'Por completar':' · '.join(dict.fromkeys(pendientes)) or 'Sin comprobaciones pendientes',
            'Estado':p['estado'],'Regatas':p.get('regatas',0),'Última regata':p.get('ultima')}
        if rol=='Tripulante':
            fila.update({'Altura (cm)':float(p['altura']) if p.get('altura') is not None else None,
                'Referencia de altura':p.get('franja_altura') or 'Pendiente',
                'Origen de la medida':'Simulada' if p.get('medicion_simulada') else 'Registrada' if p.get('fecha_medicion') else 'Pendiente',
                'Fecha de medición':p.get('fecha_medicion')})
        filas.append(fila)
    marco=pd.DataFrame(filas,index=[clave(p) for p in visibles])
    return marco


def mostrar(visibles,lista,rol,contexto):
    st.caption('Marca los candidatos y pulsa Aplicar selección antes de cambiar de página o vista. Puedes comparar hasta tres personas entre todas las páginas y grupos. Desmarcar solo retira los de esta página.')
    detalle=st.checkbox('Mostrar más datos en la tabla',key='olimpica_tabla_mas_datos')
    marco=marco_candidatos(visibles,lista,rol)
    principales=['Comparar','Regatista','Edad']
    if rol=='Tripulante':principales+=['Altura (cm)','Referencia de altura','Origen de la medida','Fecha de medición']
    principales+=['Índice','Progresión de puestos','Experiencia registrada','Procedencia','Club','Por completar']
    columnas=principales+([c for c in marco if c not in principales] if detalle else [])
    firma=sha256(repr((contexto,tuple(lista),tuple(marco.index),detalle)).encode()).hexdigest()[:20]
    with st.form('olimpica_tabla_form_'+firma):
        editado=st.data_editor(marco[columnas],key='olimpica_tabla_'+firma,hide_index=True,num_rows='fixed',
            width='stretch',disabled=[c for c in columnas if c!='Comparar'],
            column_config={'Comparar':st.column_config.CheckboxColumn('Comparar',width='small'),
                'Índice':st.column_config.NumberColumn(format='%.1f',width='small'),
                'Altura (cm)':st.column_config.NumberColumn(format='%.1f',width='small'),
                'Fecha de medición':st.column_config.DateColumn(format='DD/MM/YYYY'),
                'Última regata':st.column_config.DateColumn(format='DD/MM/YYYY'),
                'Experiencia registrada':st.column_config.TextColumn(help='Tiempo desde el primer resultado conocido hasta la fecha de evaluación. No acredita el inicio real ni la continuidad en la clase.'),
                'Progresión de puestos':st.column_config.TextColumn(help='Media de las dos regatas anteriores → media de las dos recientes de la misma clase, nivel y rol. Un puesto menor es mejor; no ajusta por flota o rivales.')})
        aplicar=st.form_submit_button('Aplicar selección',type='primary')
    if aplicar:
        try:
            elegidos=[c for c in editado.index if editado.at[c,'Comparar']==True]
            nuevos=actualizar_seleccion(lista,visibles,elegidos)
        except ValueError as exc:st.error(str(exc))
        else:
            st.session_state['olimpica_lista']=nuevos
            perfiles=st.session_state.setdefault('olimpica_lista_perfiles',{})
            for p in visibles:
                if clave(p) in elegidos:perfiles[p['dni']]=clave(p)
            st.session_state.pop('olimpica_comparando',None)
            st.rerun()
    st.caption('Edades y medidas simuladas se identifican junto al valor. La experiencia es registrada y las casillas solo modifican tu lista temporal de comparación.')
    claves=[clave(p) for p in visibles];por_clave={clave(p):p for p in visibles}
    if st.session_state.get('olimpica_perfil_tabla') not in claves:st.session_state.pop('olimpica_perfil_tabla',None)
    perfil=st.selectbox('Perfil para consultar',claves,
        format_func=lambda c:por_clave[c]['nombre']+' '+por_clave[c]['apellidos']+' · '+(por_clave[c].get('club') or 'Club pendiente')+' · '+por_clave[c]['clase'],key='olimpica_perfil_tabla')
    if st.button('Ver perfil seleccionado',key='olimpica_ver_tabla'):st.session_state['olimpica_detalle']=perfil
