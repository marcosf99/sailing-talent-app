"""Gestión de programas y periodos de pertenencia desde un único listado."""
from datetime import date

import pandas as pd
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError
from app import datos
from services import informes, programas as servicio


def _guardar(proveedor, operacion, *args, **kwargs):
    try:
        identificador = servicio.guardar_en_proveedor(proveedor, operacion, *args, **kwargs)
    except (servicio.ValidacionError, servicio.ConflictoError) as error:
        st.error(str(error))
        return
    except (SQLAlchemyError, KeyError, OSError):
        st.error('No se pudo confirmar el guardado. Actualiza el listado antes de reintentar.')
        return
    st.session_state['lecturas'] = {}
    st.session_state['programas_version'] = st.session_state.get('programas_version', 0) + 1
    for clave in list(st.session_state):
        if clave.startswith('programas_original_'):
            del st.session_state[clave]
    if operacion == 'programa':
        st.session_state['programas_destino'] = identificador
    st.session_state['programas_guardado'] = 'Programa guardado correctamente.' if operacion == 'programa' else 'Pertenencia guardada correctamente.'
    st.rerun()


def _formulario(proveedor, original, federaciones, clases, tecnicos, version):
    nuevo = original is None
    base = original or dict(nombre='', nivel='', descripcion='', fecha_inicio=date.today(), fecha_fin=None,
                            federacion_id=None, clase_id=None, tecnico_id=None)
    clave = f"{proveedor}_{'nuevo' if nuevo else original['programa_id']}_{version}"
    with st.form('programas_form_' + clave):
        nombre = st.text_input('Nombre del programa *', value=base['nombre'], max_chars=150)
        a, b = st.columns(2)
        fmap = {f['id_federacion']: f['nombre'] for f in federaciones}
        cmap = {c['id_clase']: c['nombre'] for c in clases}
        tmap = {t['dni']: t['nombre'] + ' ' + t['apellidos'] + ' · ' + t['dni'] for t in tecnicos}
        def elegir(contenedor, etiqueta, mapa, campo):
            opciones = [None] + list(mapa)
            return contenedor.selectbox(etiqueta, opciones,
                index=opciones.index(base[campo]) if base[campo] in opciones else 0,
                format_func=lambda i: 'Selecciona una opción' if i is None else mapa[i])
        federacion = elegir(a, 'Federación responsable *', fmap, 'federacion_id')
        clase = elegir(b, 'Clase del programa *', cmap, 'clase_id')
        tecnico = elegir(st, 'Técnico responsable *', tmap, 'tecnico_id')
        st.caption('Cada programa tiene un técnico responsable. Puedes asignarlo o sustituirlo aquí; debe tener una ficha de técnico registrada.')
        nivel = st.text_input('Nivel del programa *', value=base['nivel'], max_chars=100,
            placeholder='Ej.: Autonómico, N3, 2032')
        a, b = st.columns(2)
        inicio = a.date_input('Inicio del programa *', value=base['fecha_inicio'], min_value=date(1900, 1, 1),
                              max_value=date(2100, 12, 31), format='DD/MM/YYYY')
        fin = b.date_input('Cierre del programa (opcional)', value=base['fecha_fin'], min_value=date(1900, 1, 1),
                          max_value=date(2100, 12, 31), format='DD/MM/YYYY')
        descripcion = st.text_area('Descripción del programa', value=base['descripcion'] or '')
        cerrar = False
        if not nuevo:
            cerrar = st.checkbox('Cerrar también las pertenencias abiertas',
                help='Al guardar un cierre de programa, las pertenencias abiertas terminarán en esa misma fecha. Las que ya tienen cierre no se modifican.')
        st.caption('Deja el cierre vacío si el programa continúa. Cambiar de técnico sustituye al responsable actual; no registra un historial de entrenadores.')
        guardar = st.form_submit_button('Crear programa' if nuevo else 'Guardar programa', type='primary')
    if guardar:
        _guardar(proveedor, 'programa', dict(nombre=nombre, federacion_id=federacion, clase_id=clase,
            tecnico_id=tecnico, nivel=nivel, fecha_inicio=inicio, fecha_fin=fin, descripcion=descripcion),
            original=original, cerrar_pertenencias=cerrar)


def _miembros(proveedor, motor, lectura, programa, version):
    ident = programa['programa_id']
    filas = lectura((proveedor, 'programas_miembros', ident, version), servicio.listar_miembros, motor, ident)
    hoy = date.today()
    if filas:
        st.dataframe(pd.DataFrame([{'Deportista': f['nombre'] + ' ' + f['apellidos'],
            'Club': f['club'] or 'Sin club', 'Inicio': f['fecha_inicio'], 'Cierre': f['fecha_fin'],
            'Estado': 'Pendiente de inicio' if f['fecha_inicio'] > hoy else 'Finalizada' if f['fecha_fin'] and f['fecha_fin'] < hoy else 'Activa',
            'Motivo de salida': f['motivo_salida']} for f in filas]), hide_index=True, width='stretch')
    else:
        st.info('Este programa todavía no tiene deportistas registrados.')
    st.subheader('Añadir deportista al programa')
    with st.form('programas_buscar_' + str(ident)):
        texto = st.text_input('Buscar deportista por nombre o club')
        buscar = st.form_submit_button('Buscar deportista')
    ktexto = 'programas_busqueda_' + str(ident)
    if buscar:
        st.session_state[ktexto] = texto.strip()
    busqueda = st.session_state.get(ktexto, '')
    personas = lectura((proveedor, 'buscar', (busqueda, None)), datos.buscar, motor, busqueda, None)
    if len(personas) > 500:
        st.warning('Se muestran las primeras 500 fichas. Precisa la búsqueda.')
        personas = personas[:500]
    if personas:
        mapa = {p['dni']: p for p in personas}
        with st.form(f'programas_alta_{ident}_{version}'):
            dni = st.selectbox('Deportista que se incorporará', [None] + list(mapa),
                format_func=lambda d: 'Selecciona un deportista' if d is None else
                    f"{mapa[d]['nombre']} {mapa[d]['apellidos']} · {mapa[d].get('club') or 'Sin club'} · {d}")
            a, b = st.columns(2)
            inicio = a.date_input('Fecha de incorporación *', value=max(hoy, programa['fecha_inicio']) if programa['fecha_fin'] is None else programa['fecha_inicio'],
                min_value=date(1900, 1, 1), max_value=date(2100, 12, 31), format='DD/MM/YYYY')
            fin = b.date_input('Fecha de salida (opcional)', value=programa['fecha_fin'],
                min_value=date(1900, 1, 1), max_value=date(2100, 12, 31), format='DD/MM/YYYY')
            motivo = st.text_input('Motivo de salida (opcional)', max_chars=250)
            guardar = st.form_submit_button('Añadir deportista', type='primary')
        if guardar:
            _guardar(proveedor, 'pertenencia', ident, dict(deportista_id=dni, fecha_inicio=inicio, fecha_fin=fin, motivo_salida=motivo))
    else:
        st.info('No se han encontrado fichas. Busca otro nombre o crea la ficha en Gestión de deportistas.')
    if filas:
        with st.expander('Editar las fechas de pertenencia de un deportista'):
            mapa = {f['pertenencia_id']: f for f in filas}
            seleccionado = st.selectbox('Periodo de pertenencia', list(mapa),
                format_func=lambda i: f"{mapa[i]['nombre']} {mapa[i]['apellidos']} · Desde {mapa[i]['fecha_inicio'].strftime('%d/%m/%Y')} · Periodo {i}")
            clave = f'programas_original_periodo_{ident}_{seleccionado}_{version}'
            original = st.session_state.setdefault(clave, dict(mapa[seleccionado]))
            with st.form(f'programas_periodo_{ident}_{seleccionado}_{version}'):
                a, b = st.columns(2)
                inicio = a.date_input('Incorporación del periodo', value=original['fecha_inicio'],
                    min_value=date(1900, 1, 1), max_value=date(2100, 12, 31), format='DD/MM/YYYY')
                fin = b.date_input('Salida del periodo (opcional)', value=original['fecha_fin'],
                    min_value=date(1900, 1, 1), max_value=date(2100, 12, 31), format='DD/MM/YYYY')
                motivo = st.text_input('Motivo de salida del periodo', value=original['motivo_salida'] or '', max_chars=250)
                guardar = st.form_submit_button('Guardar pertenencia')
            if guardar:
                _guardar(proveedor, 'pertenencia', ident, dict(deportista_id=original['deportista_id'],
                    fecha_inicio=inicio, fecha_fin=fin, motivo_salida=motivo), original=original)


def mostrar(proveedor, motor, lectura):
    st.title('Programas de tecnificación')
    st.write('Crea programas, asigna su responsable y gestiona las incorporaciones y salidas de deportistas.')
    st.caption('Los cambios se guardan únicamente en ' + ('Supabase.' if proveedor == 'supabase' else 'Google Cloud SQL.'))
    destino = st.session_state.pop('programas_destino', None)
    if destino:
        st.session_state['programas_accion'] = 'Gestionar programa'
        st.session_state['programas_seleccion'] = destino
    mensaje = st.session_state.pop('programas_guardado', None)
    if mensaje:
        st.success(mensaje)
    if st.button('Recargar programas', key='programas_recargar'):
        st.session_state['lecturas'] = {}
        st.session_state['programas_version'] = st.session_state.get('programas_version', 0) + 1
    version = st.session_state.get('programas_version', 0)
    programas = lectura((proveedor, 'programas', version), servicio.listar_programas, motor)
    federaciones = lectura((proveedor, 'federaciones'), datos.cargar_federaciones, motor)
    clases = lectura((proveedor, 'clases'), datos.cargar_clases, motor)
    tecnicos = lectura((proveedor, 'tecnicos'), informes.listar_tecnicos, motor)
    if 'programas_accion' not in st.session_state:
        st.session_state['programas_accion'] = 'Gestionar programa' if programas else 'Crear programa'
    modo = st.radio('Operación de programas', ['Gestionar programa', 'Crear programa'],
                    horizontal=True, key='programas_accion')
    if not tecnicos:
        st.warning('No hay técnicos registrados. Es necesario registrar un técnico antes de crear un programa.')
    if modo == 'Crear programa':
        _formulario(proveedor, None, federaciones, clases, tecnicos, version)
        return
    if not programas:
        st.info('Todavía no hay programas. Selecciona Crear programa para dar de alta el primero.')
        return
    mapa = {p['programa_id']: p for p in programas}
    if st.session_state.get('programas_seleccion') not in mapa:
        st.session_state.pop('programas_seleccion', None)
    ident = st.selectbox('Programa de tecnificación', list(mapa), key='programas_seleccion',
        format_func=lambda i: f"{mapa[i]['nombre']} · {mapa[i]['clase']} · {mapa[i]['federacion']} · {mapa[i]['fecha_inicio'].strftime('%d/%m/%Y')}")
    clave = f'programas_original_ficha_{proveedor}_{ident}_{version}'
    original = st.session_state.setdefault(clave, dict(mapa[ident]))
    st.caption('Responsable actual: ' + original['tecnico'])
    ficha, miembros = st.tabs(['Datos y técnico responsable', 'Deportistas del programa'])
    with ficha:
        _formulario(proveedor, original, federaciones, clases, tecnicos, version)
    with miembros:
        _miembros(proveedor, motor, lectura, original, version)
