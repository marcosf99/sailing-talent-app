"""Acceso por sesión; contraseñas derivadas, permisos comprobados en el servidor."""
import hashlib
import hmac
import secrets
from threading import Lock
from time import monotonic

import streamlit as st

ITERACIONES = 600_000
SESION_MAXIMA = 8 * 3600
INACTIVIDAD_MAXIMA = 30 * 60


def derivar(contrasena):
    sal = secrets.token_hex(16)
    valor = hashlib.pbkdf2_hmac('sha256', contrasena.encode(), bytes.fromhex(sal), ITERACIONES)
    return f'pbkdf2_sha256${ITERACIONES}${sal}${valor.hex()}'


def verificar(contrasena, resumen):
    try:
        algoritmo, vueltas, sal, esperado = resumen.split('$')
        if algoritmo != 'pbkdf2_sha256' or not 600_000 <= int(vueltas) <= 1_000_000:
            return False
        if len(bytes.fromhex(sal)) != 16 or len(bytes.fromhex(esperado)) != 32:
            return False
        obtenido = hashlib.pbkdf2_hmac('sha256', contrasena.encode(), bytes.fromhex(sal), int(vueltas))
        return hmac.compare_digest(obtenido, bytes.fromhex(esperado))
    except (ValueError, TypeError, AttributeError):
        return False


def usuarios():
    try:
        cuentas = st.secrets['acceso']['usuarios']
        resultado = {}
        for nombre, datos in cuentas.items():
            rol = datos['rol']
            resumen = datos['password_hash']
            if not nombre or rol not in ('consulta', 'editor'):
                return {}
            algoritmo, vueltas, sal, valor = resumen.split('$')
            if (algoritmo != 'pbkdf2_sha256' or not 600_000 <= int(vueltas) <= 1_000_000
                    or len(bytes.fromhex(sal)) != 16 or len(bytes.fromhex(valor)) != 32):
                return {}
            resultado[nombre] = {'rol': rol, 'password_hash': resumen}
        return resultado
    except (KeyError, FileNotFoundError, ValueError, TypeError, AttributeError):
        return {}


def huella(cuenta):
    return hashlib.sha256((cuenta['rol'] + cuenta['password_hash']).encode()).hexdigest()


def identidad():
    sesion = st.session_state.get('_acceso', {})
    cuenta = usuarios().get(sesion.get('usuario'))
    ahora = monotonic()
    if (cuenta and sesion.get('huella') == huella(cuenta)
            and 0 <= ahora - sesion.get('inicio', 0) < SESION_MAXIMA
            and 0 <= ahora - sesion.get('actividad', 0) < INACTIVIDAD_MAXIMA):
        return {'usuario': sesion['usuario'], 'rol': cuenta['rol']}
    return None


def puede_editar():
    persona = identidad()
    return bool(persona and persona['rol'] == 'editor')


def exigir_edicion():
    if not puede_editar():
        st.error('Esta operación requiere una cuenta con permiso de edición.')
        st.stop()


def cerrar_sesion():
    # Eliminar también fichas, búsquedas, formularios y datos personales cacheados.
    for clave in list(st.session_state):
        del st.session_state[clave]


class Intentos:
    """Límite compartido entre sesiones de este proceso; se reinicia al reiniciar el servidor."""
    def __init__(self):
        self.lock = Lock()
        self.fallos = {}

    def permitir(self, usuario):
        ahora = monotonic()
        with self.lock:
            recientes = [t for t in self.fallos.get(usuario, []) if ahora - t < 300]
            if len(recientes) >= 5:
                return False
            self.fallos[usuario] = recientes + [ahora]
            return True

    def limpiar(self, usuario):
        with self.lock:
            self.fallos.pop(usuario, None)


@st.cache_resource
def limite():
    return Intentos()


def iniciar_sesion():
    persona = identidad()
    if persona:
        st.session_state['_acceso']['actividad'] = monotonic()
        a, b = st.columns([5, 1])
        a.caption(f"Sesión: {persona['usuario']} · {'Consulta y edición' if persona['rol'] == 'editor' else 'Solo consulta'}")
        b.button('Cerrar sesión', key='cerrar_sesion', on_click=cerrar_sesion)
        return persona
    if '_acceso' in st.session_state:
        cerrar_sesion()
        st.rerun()
    # Actualizar las rutas también sin sesión: st.stop por sí solo conserva
    # en el navegador el menú registrado durante el último acceso válido.
    st.navigation([
        st.Page(pantalla_acceso, title='Iniciar sesión', default=True),
    ], position='hidden').run()
    st.stop()


def pantalla_acceso():
    st.title('Sailing Talent')
    st.subheader('Iniciar sesión')
    cuentas = usuarios()
    if not cuentas:
        st.error('El acceso aún no está configurado. El administrador debe añadir las cuentas en Secrets.')
        st.stop()

    def entrar():
        nombre = st.session_state.get('acceso_usuario', '').strip()
        contrasena = st.session_state.pop('acceso_password', '')
        cuenta = cuentas.get(nombre)
        # Los nombres desconocidos comparten un contador para no crear entradas ilimitadas.
        clave = nombre if cuenta else '_desconocido'
        if not limite().permitir(clave):
            st.session_state['_error_acceso'] = 'Demasiados intentos. Espera cinco minutos antes de volver a intentarlo.'
            return
        resumen = cuenta['password_hash'] if cuenta else next(iter(cuentas.values()))['password_hash']
        valido = verificar(contrasena, resumen)
        if cuenta and valido:
            cerrar_sesion()
            ahora = monotonic()
            st.session_state['_acceso'] = dict(usuario=nombre, huella=huella(cuenta), inicio=ahora, actividad=ahora)
            limite().limpiar(clave)
        else:
            st.session_state['_error_acceso'] = 'Usuario o contraseña incorrectos.'

    with st.form('inicio_sesion'):
        st.text_input('Usuario', key='acceso_usuario', max_chars=100)
        st.text_input('Contraseña', type='password', key='acceso_password', max_chars=256)
        st.form_submit_button('Entrar', on_click=entrar)
    if st.session_state.get('_error_acceso'):
        st.error(st.session_state['_error_acceso'])
    st.stop()
