"""Prioridad del nacimiento y guardado explícito, sin bases externas."""
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services import deportistas


class CalidadFichas(unittest.TestCase):
    def setUp(self):
        self.filas=[dict(dni='TEMP-1',nombre='Ana',apellidos='Pérez',id_federacion=1,
            federacion='Federación A',id_club=1,club='Club A',sin_dni=True,sin_nacimiento=True),
            dict(dni='TEMP-2',nombre='Luis',apellidos='Lago',id_federacion=2,
            federacion='Federación B',id_club=2,club='Club B',sin_dni=True,sin_nacimiento=False)]
        self.m=patch.object(deportistas,'datos_pendientes',side_effect=lambda m:self.filas)
        self.m.start();self.addCleanup(self.m.stop)
        self.at=AppTest.from_string('''from app.calidad_fichas import mostrar
def lectura(clave,funcion,*args):return funcion(*args)
mostrar('supabase','motor',lectura,pagina_edicion='pagina_gestion')
''')

    def test_prioriza_nacimiento_y_agrupa_sin_escribir(self):
        with patch.object(deportistas,'guardar_nacimiento_en_proveedor') as guardar:
            self.at.run()
            self.assertEqual(len(self.at.exception),0)
            self.assertEqual(self.at.selectbox(key='pendientes_dato_supabase_calidad').value,'Sin fecha de nacimiento')
            self.assertEqual(len(self.at.dataframe[1].value),1)
            self.assertEqual(self.at.metric[0].value,'1')
            guardar.assert_not_called()

    def test_acceso_al_editor_unico_sin_formulario_ni_escrituras(self):
        from app import gestion_deportistas
        with patch.object(gestion_deportistas.st,'switch_page') as navegar,patch.object(deportistas,'guardar_en_proveedor') as guardar:
            self.at.run()
            self.assertEqual(len(self.at.date_input),0)
            self.at.button(key='pendientes_editar_supabase').click().run()
            self.assertEqual(len(self.at.exception),0)
            navegar.assert_called_once_with('pagina_gestion')
            self.assertEqual(self.at.session_state['gestion_ficha_solicitada'],('supabase','TEMP-1'))
            guardar.assert_not_called()

    def test_acceso_tambien_para_documento_pendiente(self):
        from app import gestion_deportistas
        with patch.object(gestion_deportistas.st,'switch_page') as navegar:
            self.at.run()
            self.at.selectbox(key='pendientes_dato_supabase_calidad').set_value('Sin DNI').run()
            self.at.selectbox(key='calidad_persona_supabase').set_value('TEMP-2').run()
            self.at.button(key='pendientes_editar_supabase').click().run()
            self.assertEqual(len(self.at.exception),0)
            self.assertEqual(self.at.session_state['gestion_ficha_solicitada'],('supabase','TEMP-2'))
            navegar.assert_called_once()
