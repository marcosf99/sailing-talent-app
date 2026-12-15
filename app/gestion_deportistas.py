"""Formularios de alta y edición. Solo envían cambios al pulsar Guardar."""
from datetime import date
from datetime import datetime
import hashlib

import streamlit as st
import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import datos
from services import deportistas
from app import datos_pendientes, duplicados


ERRORES_CONEXION = (SQLAlchemyError, KeyError, OSError)


def _iniciar_nacimientos(proveedor):
    st.session_state['gestion_nacimientos_'+proveedor]=True
    st.session_state['gestion_aplazadas_'+proveedor]=[]
    st.session_state['gestion_nacimientos_guardados_'+proveedor]=0
    st.session_state['gestion_modo']='Editar ficha'
    st.session_state['gestion_filtro_dato_'+proveedor]='Sin fecha de nacimiento'
    filtros=dict(st.session_state.get('gestion_filtros_'+proveedor,{}))
    filtros['dato']='Sin fecha de nacimiento'
    st.session_state['gestion_filtros_'+proveedor]=filtros
    st.session_state.pop('gestion_acceso_directo',None)
    _limpiar_editor()


def _limpiar_editor():
    st.session_state.pop('gestion_original',None)
    st.session_state.pop('gestion_documento',None)
    st.session_state['gestion_version']=st.session_state.get('gestion_version',0)+1


def _aplazar_nacimiento(proveedor,dni):
    st.session_state['gestion_aplazadas_'+proveedor]=list(set(
        st.session_state.get('gestion_aplazadas_'+proveedor,[]))|{dni})
    _limpiar_editor()


def _retomar_nacimientos(proveedor):
    st.session_state['gestion_aplazadas_'+proveedor]=[]
    st.session_state['gestion_carga_nacimientos_'+proveedor]='Una ficha cada vez'
    _limpiar_editor()


def _salir_nacimientos(proveedor):
    st.session_state['gestion_nacimientos_'+proveedor]=False


def _recargar_ficha():
    st.session_state['lecturas']={}
    st.session_state.pop('gestion_original',None)
    st.session_state['gestion_version']=st.session_state.get('gestion_version',0)+1


def _guardar_ficha(proveedor,campos,original,*,avanzar=False):
    try:
        resultado=deportistas.guardar_en_proveedor(proveedor,campos,original)
    except (deportistas.ValidacionError,deportistas.ConflictoError) as error:
        st.session_state['gestion_error']=str(error)
        return False
    except ERRORES_CONEXION:
        st.session_state['gestion_error']='No se pudo confirmar el guardado. Comprueba la conexión y busca el documento antes de reintentar; evita crear una ficha duplicada.'
        return False
    st.session_state['lecturas']={}
    if original is not None and campos['fecha_nacimiento']!=original['fecha_nacimiento']:
        st.session_state.pop('edad_revisada_'+proveedor,None)
    st.session_state.pop('gestion_original',None)
    st.session_state['gestion_version']=st.session_state.get('gestion_version',0)+1
    if st.session_state.get('gestion_acceso_directo'):
        st.session_state['gestion_acceso_directo']=(proveedor,resultado)
    etiqueta='Supabase' if proveedor=='supabase' else 'Google Cloud SQL'
    if avanzar:
        st.session_state['gestion_nacimientos_guardados_'+proveedor]=st.session_state.get('gestion_nacimientos_guardados_'+proveedor,0)+1
        st.session_state.pop('gestion_documento',None)
        st.session_state['gestion_guardado']=f"Fecha de nacimiento de {campos['nombre']} {campos['apellidos']} guardada en {etiqueta}."
    else:
        st.session_state['gestion_guardado']=f'Ficha {resultado} guardada en {etiqueta}.'
    return True


def _guardar_nacimiento_actual(proveedor,clave,original):
    # Los callbacks se ejecutan antes de la página: comprobar el permiso aquí.
    from app import acceso
    acceso.exigir_edicion()
    campos={c:st.session_state['gestion_'+w+'_'+clave] for c,w in (
        ('dni','dni'),('nombre','nombre'),('apellidos','apellidos'),
        ('fecha_nacimiento','nacimiento'),('sexo','sexo'),('id_club','club'))}
    if campos['fecha_nacimiento'] is None:
        st.session_state['gestion_error']='Introduce una fecha completa o deja la ficha para después.'
        return
    _guardar_ficha(proveedor,campos,original,avanzar=True)


def mensaje_guardado():
    mensaje = st.session_state.pop('calidad_guardado', None)
    if mensaje:
        st.success(mensaje)


def acceso_edicion(proveedor,dni,pagina,*,etiqueta='Editar ficha',clave='abrir_ficha'):
    """Accesos a una única pantalla; no guardan ni duplican formularios."""
    if st.button(etiqueta,key=clave,disabled=pagina is None):
        st.session_state['gestion_ficha_solicitada']=(proveedor,dni)
        st.switch_page(pagina)


def cargar_original(motor, dni):
    with motor.connect() as conexion:
        fila = conexion.execute(text("""
            SELECT dni, nombre, apellidos, fecha_nacimiento, sexo, id_club
            FROM public.deportista WHERE dni=:dni
        """), {"dni": dni}).mappings().first()
        return dict(fila) if fila else None


def buscar_fichas(proveedor, motor, lectura, clubes, federaciones):
    """Un listado para localizar cualquier ficha o priorizar datos pendientes."""
    guardados = st.session_state.get('gestion_filtros_' + proveedor, {})
    opciones_fed = {f['id_federacion']: f['nombre'] for f in federaciones}
    opciones_fed[-1] = 'Sin federación'
    a, b = st.columns(2)
    kfed = 'gestion_filtro_fed_' + proveedor
    fed = a.selectbox('Federación para buscar', [None] + list(opciones_fed),
        index=([None] + list(opciones_fed)).index(guardados.get('fed')) if guardados.get('fed') in opciones_fed else 0,
        format_func=lambda f: 'Todas las federaciones' if f is None else opciones_fed[f], key=kfed)
    opciones_club = {c['id_club']: c['nombre'] for c in clubes if fed is None or c['id_federacion'] == fed}
    if fed in (None, -1):
        opciones_club[-1] = 'Sin club'
    kclub = 'gestion_filtro_club_' + proveedor
    if st.session_state.get(kclub) not in opciones_club:
        st.session_state.pop(kclub, None)
    club = b.selectbox('Club para buscar', [None] + list(opciones_club),
        index=([None] + list(opciones_club)).index(guardados.get('club')) if guardados.get('club') in opciones_club else 0,
        format_func=lambda c: 'Todos los clubes' if c is None else opciones_club[c], key=kclub)
    opciones = ['Todas las fichas', 'Sin fecha de nacimiento', 'Sin DNI', 'Ambos datos', 'Cualquier dato pendiente']
    dato = st.selectbox('Datos de la ficha', opciones,
        index=opciones.index(guardados.get('dato', 'Todas las fichas')), key='gestion_filtro_dato_' + proveedor,
        disabled=bool(st.session_state.get('gestion_nacimientos_'+proveedor)))
    st.caption('Prioriza «Sin fecha de nacimiento» para completar los datos necesarios para estudiar la evolución por edad.')
    with st.form('gestion_busqueda'):
        busqueda = st.text_input('Buscar ficha por nombre o club', value=guardados.get('texto', ''), key='gestion_texto')
        enviado = st.form_submit_button('Buscar ficha')
    if enviado:
        st.session_state['gestion_busqueda_aplicada'] = busqueda.strip()
        st.session_state.pop('gestion_documento', None)
        st.session_state.pop('gestion_original', None)
    texto = st.session_state.get('gestion_busqueda_aplicada', guardados.get('texto', ''))
    st.session_state['gestion_filtros_' + proveedor] = dict(fed=fed, club=club, dato=dato, texto=texto)
    completando=bool(st.session_state.get('gestion_nacimientos_'+proveedor))
    if completando:
        contexto=(fed,club,texto)
        if st.session_state.get('gestion_nacimientos_contexto_'+proveedor)!=contexto:
            st.session_state['gestion_aplazadas_'+proveedor]=[]
            st.session_state['gestion_nacimientos_contexto_'+proveedor]=contexto
        aplazadas=tuple(sorted(st.session_state.get('gestion_aplazadas_'+proveedor,[])))
        personas=lectura((proveedor,'gestion_nacimientos',texto,fed,club,aplazadas),
            deportistas.buscar_para_gestion,motor,texto,fed,club,'Sin fecha de nacimiento',aplazadas)
    elif fed is None and club is None and dato == 'Todas las fichas':
        personas = lectura((proveedor, 'buscar', (texto, None)), datos.buscar, motor, texto, None)
    else:
        personas = lectura((proveedor, 'gestion_fichas', texto, fed, club, dato),
            deportistas.buscar_para_gestion, motor, texto, fed, club, dato)
    if len(personas) > 500:
        st.warning('Se muestran las primeras 500 fichas que cumplen los filtros. Precisa la búsqueda.')
        personas = personas[:500]
    if not personas:
        if completando and aplazadas:
            st.info('Las fichas restantes se han dejado para después. No se ha modificado su fecha.')
            st.button('Revisar las fichas aplazadas',on_click=_retomar_nacimientos,args=(proveedor,),key='gestion_retomar_nacimientos')
        elif completando:
            st.success('No quedan fechas de nacimiento pendientes con estos filtros. Puedes elegir otro club o federación.')
        else:
            st.info('No se han encontrado fichas. Cambia la búsqueda o añade un deportista.')
        return []
    catalogo = {c['id_club']: c for c in clubes}
    nombres_fed = {f['id_federacion']: f['nombre'] for f in federaciones}
    filas = []
    for p in personas:
        c = catalogo.get(p['id_club'], {})
        f = c.get('id_federacion')
        filas.append({**p, 'id_federacion': f, 'federacion': nombres_fed.get(f),
            'sin_dni': p['dni'].upper().startswith(('TEMP-', 'TEST-', 'STDEMO', 'PRUEBA')),
            'sin_nacimiento': p.get('fecha_nacimiento') is None})
    a, b = st.columns(2)
    a.metric('Fechas de nacimiento pendientes', sum(p['sin_nacimiento'] for p in filas))
    b.metric('Documentos pendientes', sum(p['sin_dni'] for p in filas))
    st.caption(f'{len(filas)} fichas en el listado. Los totales corresponden a los filtros actuales.')
    with st.expander('Ver listado y resumen por federación y club'):
        st.dataframe(pd.DataFrame([{'Regatista': p['nombre'] + ' ' + p['apellidos'],
            'Club': p.get('club') or 'Sin club', 'Identificador': p['dni'],
            'Nacimiento pendiente': 'Sí' if p['sin_nacimiento'] else 'No',
            'DNI pendiente': 'Sí' if p['sin_dni'] else 'No'} for p in filas]), hide_index=True, width='stretch')
        st.dataframe(pd.DataFrame(datos_pendientes.agrupar(filas)), hide_index=True, width='stretch')
    return filas


def tabla_nacimientos(proveedor,personas,pantalla):
    from app import acceso
    from services import nacimientos
    filas=[p for p in personas if p.get('fecha_nacimiento') is None]
    if not filas:
        st.success('No quedan fechas pendientes en este grupo.');return
    st.caption('Introduce o pega las fechas confirmadas en la columna Fecha de nacimiento. Las celdas vacías seguirán pendientes. Guarda el lote antes de cambiar los filtros.')
    marco=pd.DataFrame([{'Identificador':p['dni'],'Regatista':p['nombre']+' '+p['apellidos'],
        'Federación':p.get('federacion') or 'Sin federación','Club':p.get('club') or 'Sin club'} for p in filas]).set_index('Identificador',drop=False)
    marco['Fecha de nacimiento']=pd.Series(pd.NaT,index=marco.index,dtype='datetime64[ns]')
    contexto=hashlib.sha256('|'.join(marco.index).encode()).hexdigest()[:16]
    clave=f'gestion_lote_nacimiento_{proveedor}_{contexto}_{st.session_state.get("gestion_version",0)}'
    with st.form('gestion_form_lote_nacimientos'):
        editadas=st.data_editor(marco,key=clave,hide_index=True,num_rows='fixed',width='stretch',
            disabled=['Identificador','Regatista','Federación','Club'],column_config={
                'Fecha de nacimiento':st.column_config.DateColumn(format='DD/MM/YYYY',
                    min_value=date(1900,1,1),max_value=date.today())})
        guardar=st.form_submit_button('Guardar fechas del lote',type='primary')
    if not guardar:return
    acceso.exigir_edicion()
    cambios=[]
    for dni,fecha in editadas['Fecha de nacimiento'].items():
        if pd.isna(fecha):continue
        if isinstance(fecha,datetime):fecha=fecha.date()
        if dni not in marco.index:
            st.error('La selección cambió. Recarga el listado antes de guardar.');return
        cambios.append(dict(dni=dni,nacimiento=fecha))
    if not cambios:
        st.info('No has introducido ninguna fecha. Las fichas siguen pendientes.');return
    try:
        resultado=nacimientos.guardar_en_proveedor(proveedor,cambios)
    except (deportistas.ValidacionError,deportistas.ConflictoError) as error:
        st.error(str(error));return
    except ERRORES_CONEXION:
        st.error('No se pudo confirmar el guardado. Recarga los datos antes de reintentar.');return
    st.session_state['lecturas']={}
    st.session_state.pop('edad_revisada_'+proveedor,None)
    _limpiar_editor()
    st.session_state['gestion_guardado']=f"{resultado['actualizadas']} fechas de nacimiento guardadas. {len(resultado['cerradas'])} unidades cerradas por edad."
    st.session_state['gestion_incidencias_nacimientos']=resultado['incidencias']
    pantalla.empty();st.rerun()


def mostrar(proveedor, motor, lectura):
    pantalla=st.empty()
    with pantalla.container():
        _mostrar(proveedor,motor,lectura,pantalla)


def _mostrar(proveedor,motor,lectura,pantalla):
    st.title("Gestión de deportistas")
    st.write("Añade regatistas o actualiza sus datos personales y su club.")
    etiqueta_proveedor = "Supabase" if proveedor == "supabase" else "Google Cloud SQL"
    st.info(f"Los cambios se guardarán únicamente en {etiqueta_proveedor}. La otra base no se sincroniza automáticamente.")
    st.caption("Si aún no conoces el DNI, deja el documento vacío: se asignará un identificador provisional TEMP-. Después puedes sustituirlo por el DNI en Editar ficha, conservando el historial.")
    solicitud=st.session_state.pop('gestion_ficha_solicitada',None)
    if solicitud and solicitud[0]==proveedor:
        _salir_nacimientos(proveedor)
        st.session_state['gestion_modo']='Editar ficha'
        st.session_state['gestion_acceso_directo']=solicitud
        st.session_state.pop('gestion_original',None)
        st.session_state['gestion_version']=st.session_state.get('gestion_version',0)+1
    mensaje = st.session_state.pop("gestion_guardado", None)
    if mensaje:
        st.success(mensaje)
    for incidencia in st.session_state.pop('gestion_incidencias_nacimientos',[]):
        st.warning(incidencia)
    error=st.session_state.pop('gestion_error',None)
    if error:st.error(error)
    mensaje_guardado()
    if st.session_state.get('gestion_nacimientos_'+proveedor):
        st.button('Volver a la edición habitual',on_click=_salir_nacimientos,args=(proveedor,),key='gestion_salir_nacimientos')
    else:
        st.button('Completar fechas de nacimiento',on_click=_iniciar_nacimientos,args=(proveedor,),key='gestion_completar_nacimientos')
    duplicados.mostrar(proveedor, motor, lectura)
    clubes = lectura((proveedor, "clubes"), datos.cargar_clubes, motor)
    federaciones = lectura((proveedor, "federaciones"), datos.cargar_federaciones, motor)
    nombres_federacion = {f["id_federacion"]: f["nombre"] for f in federaciones}
    nombres_club = {c["id_club"]: f'{c["nombre"]} · {c["federacion"]}' for c in clubes}
    modo = st.radio("Operación", ["Añadir deportista", "Editar ficha"], index=1, horizontal=True, key="gestion_modo")
    if modo!='Editar ficha':_salir_nacimientos(proveedor)
    completando=bool(st.session_state.get('gestion_nacimientos_'+proveedor))
    original = None
    if modo == "Editar ficha":
        directo=st.session_state.get('gestion_acceso_directo')
        if directo and directo[0]!=proveedor:
            st.session_state.pop('gestion_acceso_directo',None)
            directo=None
        if directo:
            dni=directo[1]
            st.caption('Ficha abierta desde la consulta o la lista de datos pendientes.')
            if st.button('Buscar otra ficha',key='gestion_buscar_otra'):
                st.session_state.pop('gestion_acceso_directo',None)
                st.session_state.pop('gestion_original',None)
                st.rerun()
        else:
            personas = buscar_fichas(proveedor, motor, lectura, clubes, federaciones)
            if not personas:
                return
            if completando:
                carga=st.radio('Cómo completar las fechas',['Tabla por lotes','Una ficha cada vez'],
                    key='gestion_carga_nacimientos_'+proveedor,horizontal=True)
                if carga=='Tabla por lotes':
                    tabla_nacimientos(proveedor,personas,pantalla)
                    return
                aplazadas=set(st.session_state.get('gestion_aplazadas_'+proveedor,[]))
                personas=[p for p in personas if p.get('fecha_nacimiento') is None and p['dni'] not in aplazadas]
                if not personas:
                    st.info('Las fichas restantes de este grupo se han dejado para después. No se ha modificado su fecha.')
                    st.button('Revisar las fichas aplazadas',on_click=_retomar_nacimientos,args=(proveedor,),key='gestion_retomar_nacimientos')
                    return
                st.caption(f"{len(personas)} fichas pendientes de revisar en el listado · {st.session_state.get('gestion_nacimientos_guardados_'+proveedor,0)} fechas guardadas en esta sesión de trabajo.")
            mapa = {p["dni"]: p for p in personas}
            if st.session_state.get("gestion_documento") not in mapa:
                st.session_state.pop("gestion_documento", None)
            dni = st.selectbox("Ficha que deseas editar", list(mapa), key="gestion_documento",
                               format_func=lambda d: f'{mapa[d]["nombre"]} {mapa[d]["apellidos"]} · {d}')
        clave_original = (proveedor, dni)
        st.button("Recargar ficha",on_click=_recargar_ficha)
        guardado = st.session_state.get("gestion_original")
        if guardado is None or guardado[0] != clave_original:
            original = cargar_original(motor, dni)
            if original is None:
                st.warning("Esta ficha ya no existe. Actualiza los datos.")
                return
            st.session_state["gestion_original"] = (clave_original, original)
        else:
            original = guardado[1]
        if directo or completando:st.subheader(original['nombre']+' '+original['apellidos'])
        if completando:
            st.caption(nombres_club.get(original['id_club'],'Sin club'))
    else:
        st.session_state.pop('gestion_acceso_directo',None)
    base = original or {"dni": "", "nombre": "", "apellidos": "", "fecha_nacimiento": None, "sexo": None, "id_club": None}
    if base["id_club"] is not None and base["id_club"] not in nombres_club:
        st.error("El club de esta ficha no está disponible. Actualiza los datos antes de editarla.")
        return
    version = st.session_state.get("gestion_version", 0)
    clave = f'{proveedor}_{base["dni"] or "nuevo"}_{version}'
    # Widgets normales: cambiar de federación actualiza los clubes al instante
    # y conserva el resto del borrador. La escritura sigue ligada al botón.
    with st.container(border=True):
        nacimiento = st.date_input('Fecha de nacimiento' if completando else "Fecha de nacimiento (opcional)", value=base["fecha_nacimiento"],
            min_value=date(1900, 1, 1), max_value=date.today(), format="DD/MM/YYYY", key="gestion_nacimiento_" + clave)
        if completando:
            st.caption('Introduce la fecha completa que hayas confirmado. Si no la conoces, deja la ficha para después; no se asigna ninguna fecha por defecto.')
            if nacimiento is not None:
                from services.edad_clases import limite_edad
                optimist=limite_edad('Optimist',nacimiento).strftime('%d/%m/%Y')
                ilca=limite_edad('ILCA 4',nacimiento).strftime('%d/%m/%Y')
                st.caption(f'Límites por edad: Optimist hasta {optimist}; ILCA 4 hasta {ilca}. Al guardar se revisarán los cierres de sus unidades, si corresponde.')
            st.button('Dejar para después',on_click=_aplazar_nacimiento,args=(proveedor,base['dni']),key='gestion_aplazar_nacimiento')
        detalle=st.expander('Otros datos de la ficha',expanded=not completando)
        with detalle:
            a, b = st.columns(2)
            documento = a.text_input("DNI / documento", value=base["dni"], max_chars=20, key="gestion_dni_" + clave,
                                 help="Opcional al crear: vacío genera un identificador provisional. Al editar, conserva el identificador o escribe el DNI conocido.")
            nombre = b.text_input("Nombre *", value=base["nombre"], max_chars=100, key="gestion_nombre_" + clave)
            apellidos = st.text_input("Apellidos *", value=base["apellidos"], max_chars=150, key="gestion_apellidos_" + clave)
            sexos = [None, "Femenino", "Masculino"]
            sexo = st.selectbox("Sexo", sexos, index=sexos.index(base["sexo"]), format_func=lambda s: s or "Sin registrar", key="gestion_sexo_" + clave)
            federacion_original = next(
                (c["id_federacion"] for c in clubes if c["id_club"] == base["id_club"]), None
            )
            opciones_federacion = [None] + list(nombres_federacion)
            federacion = st.selectbox(
                "Federación", opciones_federacion,
                index=opciones_federacion.index(federacion_original),
                format_func=lambda f: "Todas las federaciones" if f is None else nombres_federacion[f],
                key="gestion_federacion_" + clave,
            )
            filtrados = [c for c in clubes if federacion is None or c["id_federacion"] == federacion]
            opciones = [None] + [c["id_club"] for c in filtrados]
            club_inicial = base["id_club"] if base["id_club"] in opciones else None
            club = st.selectbox(
                "Club", opciones, index=opciones.index(club_inicial),
                format_func=lambda c: "Sin club" if c is None else nombres_club[c],
                key="gestion_club_" + clave,
            )
            if federacion is not None and not filtrados:
                st.info("No hay clubes registrados en esta federación.")
            st.caption("Si eliges Sin club, el deportista no quedará vinculado a ninguna federación.")
            st.caption("* Campos obligatorios. Comprueba los datos antes de guardar.")
        if completando:
            st.button('Guardar y siguiente',type='primary',key='gestion_guardar_'+clave,
                disabled=nacimiento is None,on_click=_guardar_nacimiento_actual,args=(proveedor,clave,original))
            return
        guardar = st.button("Guardar cambios" if original else "Crear deportista",type="primary",key="gestion_guardar_" + clave)
    if not guardar:
        return
    campos = dict(dni=documento, nombre=nombre, apellidos=apellidos,
                  fecha_nacimiento=nacimiento, sexo=sexo, id_club=club)
    with st.spinner('Guardando ficha…'):
        if not _guardar_ficha(proveedor,campos,original):
            st.error(st.session_state.pop('gestion_error'))
            return
    pantalla.empty()
    st.rerun()
