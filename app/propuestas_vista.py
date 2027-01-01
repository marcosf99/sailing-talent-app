"""Vista compacta o tarjetas paginadas con una lista corta compartida."""
from collections import defaultdict
from math import ceil
import unicodedata
import pandas as pd
import streamlit as st


def normalizar(texto):return ''.join(c for c in unicodedata.normalize('NFKD',texto.casefold()) if not unicodedata.combining(c))


def mostrar(proveedor,motor,lectura,propuestas,rol,criterios,firma,*,pagina_consulta=None,pagina_seguimiento=None):
    catalogo={}
    for p in propuestas:catalogo.setdefault(p['dni'],p)
    contexto=(proveedor,firma,tuple(sorted((k,v) for k,v in criterios.items() if k!='cupo')))
    if st.session_state.get('olimpica_contexto_lista')!=contexto:
        st.session_state['olimpica_contexto_lista']=contexto
        st.session_state['olimpica_lista']=[]
        st.session_state['olimpica_lista_perfiles']={}
        st.session_state.pop('olimpica_detalle',None)
        st.session_state.pop('olimpica_comparando',None)
    lista=[d for d in st.session_state.get('olimpica_lista',[]) if d in catalogo]
    st.session_state['olimpica_lista']=lista
    a,b,c=st.columns(3)
    a.metric('Regatistas encontrados',len(catalogo))
    b.metric('Perfiles por confirmar',sum(p['estado']=='Por confirmar' for p in propuestas))
    c.metric('En la lista de comparación',f'{len(lista)} / 3')
    st.subheader('Explora los candidatos')
    st.caption('Elige un grupo para comparar trayectorias próximas. El orden se conserva dentro del grupo; no se establece una clasificación global entre edades o procedencias distintas.')
    a,b=st.columns([2,3])
    estado=a.radio('Qué perfiles ver',['Todos','Para observación','Datos por confirmar'],horizontal=True,key='olimpica_estado_vista')
    busqueda=b.text_input('Buscar entre las propuestas',placeholder='Nombre, apellidos o club',key='olimpica_busqueda_vista')
    vista=st.radio('Presentación',['Vista compacta','Tarjetas'],horizontal=True,key='olimpica_presentacion')
    grupos=defaultdict(list)
    for p in propuestas:
        if estado!='Todos' and p['estado']!=('Por confirmar' if estado=='Datos por confirmar' else estado):continue
        if normalizar(busqueda.strip()) not in normalizar(p['nombre']+' '+p['apellidos']+' '+(p.get('club') or '')):continue
        grupo=(p['franja_altura']+' · '+(p.get('sexo') or 'Sexo pendiente'),p['grupo_edad']) if rol=='Tripulante' else (p['clase'],p['grupo_edad'])
        grupos[grupo].append(p)
    visibles=[]
    if grupos:
        opciones=list(grupos)
        if st.session_state.get('olimpica_grupo_vista') not in opciones:st.session_state.pop('olimpica_grupo_vista',None)
        grupo=st.selectbox('Grupo comparable: altura, sexo y edad' if rol=='Tripulante' else 'Grupo comparable: procedencia y edad',opciones,
            format_func=lambda g:g[0]+' · '+g[1]+f' ({len(grupos[g])} perfiles)',key='olimpica_grupo_vista')
        personas=grupos[grupo]
        por_pagina=criterios['cupo']
        paginas=max(1,ceil(len(personas)/por_pagina))
        filtro=(contexto,estado,busqueda,grupo,por_pagina)
        if st.session_state.get('olimpica_filtro_pagina')!=filtro:
            st.session_state['olimpica_filtro_pagina']=filtro;st.session_state['olimpica_pagina_vista']=1
        numero=min(paginas,st.session_state.get('olimpica_pagina_vista',1))
        st.session_state['olimpica_pagina_vista']=numero
        anterior,centro,siguiente=st.columns([1,3,1])
        if anterior.button('Anterior',disabled=numero==1,key='olimpica_anterior'):
            st.session_state['olimpica_pagina_vista']=numero-1;st.rerun()
        centro.caption(f'Página {numero} de {paginas} · {len(personas)} perfiles en este grupo · {len(opciones)} grupos disponibles')
        if siguiente.button('Siguiente',disabled=numero==paginas,key='olimpica_siguiente'):
            st.session_state['olimpica_pagina_vista']=numero+1;st.rerun()
        visibles=personas[(numero-1)*por_pagina:numero*por_pagina]
        if vista=='Vista compacta':
            from app import propuestas_compactas
            propuestas_compactas.mostrar(visibles,lista,rol,(filtro,numero))
        else:
            columnas=st.columns(min(3,len(visibles)))
            for i,p in enumerate(visibles):
                clave=p['dni']+'::'+p['clase']
                with columnas[i%len(columnas)].container(border=True):
                    st.markdown('**'+p['nombre']+' '+p['apellidos']+'**')
                    st.caption(p.get('club') or 'Club pendiente')
                    st.caption((str(p['edad'])+' años' if p['edad'] is not None else 'Edad pendiente')+' · '+('Datos por confirmar' if p['estado']=='Por confirmar' else 'Para observación'))
                    if rol=='Tripulante':
                        st.markdown('**'+p['franja_altura']+'**')
                        st.write(str(p['altura'])+' cm' if p.get('altura') is not None else 'Altura pendiente')
                    else:st.markdown(f"**Índice: {p['indice']:.1f}**")
                    if p['mejor']:
                        r=p['mejor'];st.write(f"{r['puesto']}.º · {r['nivel']} · {r['clase']}")
                    else:st.caption('Sin resultados en el periodo')
                    if rol=='Tripulante':st.caption(f"Índice: {p['indice']:.1f}" if p['regatas'] else 'Índice sin resultados')
                    simulados=[]
                    if p.get('edad_simulada'):simulados.append('Edad simulada')
                    if p.get('medicion_simulada'):simulados.append('Medición simulada')
                    if simulados:st.caption(' · '.join(simulados)+' · ensayo')
                    if p.get('explicacion'):
                        from app import senales_seguimiento
                        senales_seguimiento.mostrar(p,criterios['hasta'],explicacion=p['explicacion'])
                    if p['pendientes']:st.caption('Pendiente: '+' · '.join(p['pendientes']))
                    if st.button('Ver perfil',key='olimpica_ver_'+clave,width='stretch'):st.session_state['olimpica_detalle']=clave
                    elegida=p['dni'] in lista
                    if st.button('Quitar de comparación' if elegida else 'Añadir a comparación',key='olimpica_elegir_'+clave,
                        disabled=not elegida and len(lista)>=3,width='stretch',type='primary' if elegida else 'secondary'):
                        st.session_state['olimpica_lista']=[d for d in lista if d!=p['dni']] if elegida else lista+[p['dni']]
                        st.session_state.setdefault('olimpica_lista_perfiles',{})[p['dni']]=clave
                        st.session_state.pop('olimpica_comparando',None);st.rerun()
    else:st.info('No hay perfiles con esta búsqueda o estado. Cambia esos filtros; tu lista para comparar se conserva.')
    claves_visibles={p['dni']+'::'+p['clase'] for p in visibles}
    if st.session_state.get('olimpica_detalle') not in claves_visibles:st.session_state.pop('olimpica_detalle',None)
    detalle_contenedor=st.container()
    st.divider()
    st.subheader(f'Lista para comparar · {len(lista)} de 3')
    st.caption('Añade perfiles desde la tabla o las tarjetas. La lista se mantiene al cambiar de grupo, página o búsqueda; se reinicia al aplicar otro objetivo o criterios.')
    if lista:
        for columna,dni in zip(st.columns(len(lista)),lista):
            with columna.container(border=True):
                perfil=st.session_state.get('olimpica_lista_perfiles',{}).get(dni)
                p=next((p for p in propuestas if p['dni']+'::'+p['clase']==perfil),catalogo[dni])
                st.markdown('**'+p['nombre']+' '+p['apellidos']+'**')
                st.caption(p['clase']+' · '+p['grupo_edad'])
                if st.button('Retirar',key='olimpica_retirar_'+dni):
                    st.session_state['olimpica_lista']=[d for d in lista if d!=dni]
                    st.session_state.pop('olimpica_comparando',None);st.rerun()
    if st.button('Comparar seleccionados',disabled=len(lista)<2,type='primary',key='olimpica_comparar_lista'):
        st.session_state['olimpica_comparando']=tuple(lista)
    if len(lista)<2:st.caption('Selecciona al menos dos regatistas para abrir la comparación.')
    if tuple(lista)==st.session_state.get('olimpica_comparando') and len(lista)>=2:
        from app import datos,comparacion_visual
        comparados=lectura((proveedor,'comparar',criterios['hasta'],tuple(lista)),datos.comparar,motor,lista,criterios['hasta'])
        if comparados:
            comparacion_visual.mostrar(proveedor,criterios['hasta'],motor,lectura,comparados)
        else:st.info('No se pudieron recuperar los perfiles de la lista. Actualiza los datos.')
    por_clave={p['dni']+'::'+p['clase']:p for p in propuestas}
    detalle=por_clave.get(st.session_state.get('olimpica_detalle'))
    if detalle:
        from app.propuestas_olimpicas import mostrar_experiencia
        with detalle_contenedor.expander('Perfil seleccionado: '+detalle['nombre']+' '+detalle['apellidos'],expanded=True):
            st.write((detalle.get('club') or 'Club pendiente')+' · '+(detalle.get('federacion') or 'Federación pendiente'))
            if detalle['mejor']:
                r=detalle['mejor'];st.write(f"Por qué aparece: {r['puesto']}.º en {r['competicion']} · {r['nivel']} · {r['fecha_inicio']:%d/%m/%Y}.")
            if rol=='Tripulante':st.write('Referencia física: '+detalle['franja_altura']+'.')
            if detalle.get('explicacion'):
                e=detalle['explicacion']
                st.markdown('**Motivos de la propuesta**')
                for motivo in e['motivos']:st.write(motivo)
                for limite in e['limites']:st.caption(limite)
                for t in e['tendencias']:
                    st.caption(t['clase_tendencia']+' · '+t['nivel_tendencia']+' · '+('Patrón' if t['rol_tendencia']=='Patron' else t['rol_tendencia']))
                    st.dataframe(pd.DataFrame(t['evidencias_tendencia']).rename(columns={'competicion':'Regata','fecha':'Fecha','puesto':'Puesto','bloque':'Bloque'}),hide_index=True,width='stretch')
            if detalle['pendientes']:st.warning(' · '.join(detalle['pendientes']))
            if detalle.get('edad_simulada'):st.warning('Edad simulada: verificar el nacimiento antes de una convocatoria real.')
            if detalle.get('medicion_simulada'):st.warning('Antropometría simulada: no describe el físico real.')
            if detalle['adaptacion']:st.caption('Requiere valorar adaptación al puesto solicitado.')
            mostrar_experiencia(detalle)
            st.dataframe(pd.DataFrame([{'Regata':r['competicion'],'Fecha':r['fecha_inicio'],'Nivel':r['nivel'],'Puesto':r['puesto']} for r in detalle['evidencias']]),hide_index=True,width='stretch')
            st.caption('Última medición: '+str(detalle.get('fecha_medicion') or 'Sin registrar'))
            if pagina_consulta is not None and st.button('Abrir ficha completa',key='olimpica_abrir_ficha'):
                st.session_state['consulta_ficha_directa']=(proveedor,detalle['dni']);st.switch_page(pagina_consulta)
            if pagina_seguimiento is not None and st.button('Abrir seguimiento',key='olimpica_abrir_seguimiento'):
                st.session_state['plan_ficha_solicitada']=(proveedor,detalle['dni']);st.switch_page(pagina_seguimiento)
