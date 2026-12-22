from pathlib import Path
from time import monotonic
import unittest
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest
from app import acceso, datos
from services import edad_clases

HASH = acceso.derivar('contraseña-de-prueba')
CUENTAS = {nombre: {'rol': nombre, 'password_hash': HASH} for nombre in ('consulta', 'editor')}
SCRIPT = '''
import streamlit as st
from app import acceso
persona = acceso.iniciar_sesion()
st.write('Contenido privado')
if acceso.puede_editar():
    st.button('Guardar cambios')
'''


class TestAcceso(unittest.TestCase):
    def setUp(self):
        for clave in ('consulta', 'editor', '_desconocido'):
            acceso.limite().limpiar(clave)
        self.at = AppTest.from_string(SCRIPT, default_timeout=15)
        self.at.secrets['acceso'] = {'usuarios': CUENTAS}

    def entrar(self, usuario='consulta', password='contraseña-de-prueba'):
        self.at.text_input(key='acceso_usuario').set_value(usuario)
        self.at.text_input(key='acceso_password').set_value(password)
        next(b for b in self.at.button if b.label == 'Entrar').click().run()

    def test_hash_no_acepta_claro_o_formato_invalido(self):
        self.assertTrue(acceso.verificar('contraseña-de-prueba', HASH))
        for h in ('contraseña-de-prueba', HASH.replace('600000', '1'), 'pbkdf2_sha256$999999999$x$y'):
            self.assertFalse(acceso.verificar('contraseña-de-prueba', h))
        self.assertFalse(acceso.verificar('incorrecta', HASH))

    def test_anonimo_no_ve_datos(self):
        self.at.run()
        self.assertEqual(len(self.at.exception), 0)
        self.assertEqual(len(self.at.markdown), 0)
        self.assertEqual(len(self.at.text_input), 2)

    def test_consulta_no_puede_guardar(self):
        self.at.run()
        self.entrar()
        self.assertEqual(len(self.at.exception), 0)
        self.assertIn('Contenido privado', [m.value for m in self.at.markdown])
        self.assertEqual([b.label for b in self.at.button], ['Cerrar sesión'])
        self.assertNotIn('acceso_password', self.at.session_state.filtered_state)

    def test_editor_puede_guardar_y_logout_borra_datos(self):
        self.at.run()
        self.entrar('editor')
        self.assertIn('Guardar cambios', [b.label for b in self.at.button])
        self.at.session_state['lecturas'] = {'dato_privado': 'ficha'}
        self.at.button(key='cerrar_sesion').click().run()
        self.assertNotIn('lecturas', self.at.session_state.filtered_state)
        self.assertNotIn('_acceso', self.at.session_state.filtered_state)
        self.assertEqual(len(self.at.text_input), 2)

    def test_error_generico_y_limite_compartido(self):
        self.at.run()
        for _ in range(5):
            self.entrar(password='incorrecta')
            self.assertEqual(self.at.error[0].value, 'Usuario o contraseña incorrectos.')
        otra = AppTest.from_string(SCRIPT)
        otra.secrets['acceso'] = {'usuarios': CUENTAS}
        self.at = otra.run()
        self.entrar()
        self.assertIn('Demasiados intentos', self.at.error[0].value)
        self.assertNotIn('_acceso', self.at.session_state.filtered_state)

    def test_configuracion_ausente_bloquea(self):
        self.at.secrets['acceso'] = {}
        self.at.run()
        self.assertEqual(len(self.at.exception), 0)
        self.assertIn('aún no está configurado', self.at.error[0].value)
        self.assertEqual(len(self.at.text_input), 0)

    def test_rol_invalido_bloquea(self):
        self.at.secrets['acceso'] = {'usuarios': {'intruso': {'rol': 'administrador', 'password_hash': HASH}}}
        self.at.run()
        self.assertEqual(len(self.at.text_input), 0)

    def test_cambio_clave_revoca_sesion(self):
        self.at.run()
        self.entrar()
        self.at.secrets['acceso'] = {'usuarios': {'consulta': {'rol': 'consulta', 'password_hash': acceso.derivar('otra')}}}
        self.at.run()
        self.assertNotIn('_acceso', self.at.session_state.filtered_state)
        self.assertEqual(len(self.at.text_input), 2)

    def test_caducidad_inactividad_y_duracion(self):
        for campo, segundos in (('actividad', acceso.INACTIVIDAD_MAXIMA), ('inicio', acceso.SESION_MAXIMA)):
            self.at.run()
            self.entrar()
            sesion = dict(self.at.session_state['_acceso'])
            sesion[campo] = monotonic() - segundos - 1
            self.at.session_state['_acceso'] = sesion
            self.at.run()
            self.assertNotIn('_acceso', self.at.session_state.filtered_state)

    def test_guardia_impide_ejecutar_operacion_editor(self):
        self.at = AppTest.from_string(SCRIPT + "\nacceso.exigir_edicion()\nst.write('ESCRITURA')")
        self.at.secrets['acceso'] = {'usuarios': CUENTAS}
        self.at.run()
        self.entrar()
        self.assertNotIn('ESCRITURA', [m.value for m in self.at.markdown])
        self.assertIn('permiso de edición', self.at.error[0].value)

    def test_main_bloquea_lecturas_anonimas_y_no_cierra_unidades_consulta(self):
        self.at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app/main.py'), default_timeout=20)
        self.at.secrets['acceso'] = {'usuarios': CUENTAS}
        with patch.object(datos, 'crear_motor_lectura', return_value='motor') as motor, \
             patch.object(datos, 'contar_nacimientos_simulados', return_value=0), \
             patch.object(datos, 'cargar_clubes', return_value=[]), \
             patch.object(datos, 'cargar_clases', return_value=[]), \
             patch.object(datos, 'buscar', return_value=[]), \
             patch.object(edad_clases, 'pendientes_por_edad') as cierres, \
             patch.object(st, 'navigation', wraps=st.navigation) as nav:
            self.at.run()
            motor.assert_not_called()
            self.assertEqual(nav.call_args.kwargs['position'], 'hidden')
            self.assertEqual(len(nav.call_args.args[0]), 1)
            self.assertEqual(nav.call_args.args[0][0].title, 'Iniciar sesión')
            self.entrar()
            self.assertEqual(len(self.at.exception), 0)
            cierres.assert_not_called()
            self.assertEqual(list(nav.call_args.args[0]), ['', 'Transición olímpica'])
            self.assertEqual(len(nav.call_args.args[0]['']), 3)

    def test_logout_editor_reemplaza_menu_por_login_sin_consultas(self):
        self.at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app/main.py'), default_timeout=20)
        self.at.secrets['acceso'] = {'usuarios': CUENTAS}
        with patch.object(datos, 'crear_motor_lectura', return_value='motor'), \
             patch.object(datos, 'contar_nacimientos_simulados', return_value=0), \
             patch.object(datos, 'cargar_clubes', return_value=[]) as clubes, \
             patch.object(datos, 'cargar_clases', return_value=[]), \
             patch.object(datos, 'buscar', return_value=[]), \
             patch.object(edad_clases, 'pendientes_por_edad', return_value=[]), \
             patch.object(st, 'navigation', wraps=st.navigation) as nav:
            self.at.run()
            self.entrar('editor')
            self.assertEqual(nav.call_args.kwargs['position'], 'top')
            self.assertIn('Clasificaciones', nav.call_args.args[0])
            clubes.reset_mock()
            self.at.button(key='cerrar_sesion').click().run()
            self.assertEqual(len(self.at.exception), 0)
            self.assertEqual(nav.call_args.kwargs['position'], 'hidden')
            self.assertEqual(len(nav.call_args.args[0]), 1)
            self.assertEqual(nav.call_args.args[0][0].title, 'Iniciar sesión')
            self.assertEqual(len(self.at.text_input), 2)
            clubes.assert_not_called()


if __name__ == '__main__':
    unittest.main()
