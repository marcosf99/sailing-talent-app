from datetime import date
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

from app import posibles_transiciones as vista
from services import actividad_optimist as s

UNIDAD=dict(id_unidad=10,dni='D1',nombre='Ana Lago',id_club=1,club='Vigo',id_federacion=1,
    federacion='Galicia',fecha_nacimiento=None,fecha_inicio=date(2024,1,1),
    ultima_optimist=date(2025,5,3),limite_edad=None,primera_posterior=date(2025,9,1),
    ultima_otra_clase=date(2026,5,1),clases_posteriores=['ILCA 4'],posible_transicion=True,
    sin_actividad_reciente=True,motivos=['Posible transición','Nacimiento pendiente'],permite_cierre=True,version='v1')
SCRIPT='''
from app import posibles_transiciones
def lectura(clave,funcion,*args):return funcion(*args)
posibles_transiciones.mostrar('supabase','motor',lectura)
'''


class PosiblesTransicionesInterfaz(unittest.TestCase):
    def setUp(self):
        parches=[patch.object(s,'revisar',return_value=[dict(UNIDAD)]),
                 patch.object(s,'cerrar_en_proveedor',return_value=1)]
        self.m=[p.start() for p in parches]
        self.addCleanup(lambda:[p.stop() for p in reversed(parches)])
        self.at=AppTest.from_string(SCRIPT,default_timeout=10)

    def seleccionar(self,fecha=None):
        def editar(marco,**opciones):
            copia=marco.copy()
            copia.loc[0,'Cerrar']=True
            copia.loc[0,'Fecha de cierre']=fecha
            return copia
        parche=patch.object(vista.st,'data_editor',side_effect=editar)
        parche.start();self.addCleanup(parche.stop)

    def confirmar(self):
        next(c for c in self.at.checkbox if c.label.startswith('Confirmo')).check().run()

    def test_vista_real_sin_guardar_ni_proponer_fecha_de_cierre(self):
        self.at.run()
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(len(self.at.dataframe),1)
        self.assertTrue(self.at.button(key='actividad_optimist_cerrar').disabled)
        self.m[1].assert_not_called()

    def test_fecha_ausente_identifica_regatista_y_no_escribe(self):
        self.seleccionar()
        self.at.run();self.confirmar()
        self.at.button(key='actividad_optimist_cerrar').click().run()
        self.assertEqual(len(self.at.exception),0)
        self.assertIn('Ana Lago · unidad 10',self.at.error[0].value)
        self.m[1].assert_not_called()

    def test_cierre_explicito_envia_fecha_y_version(self):
        self.seleccionar(date(2025,6,1))
        self.at.run()
        self.assertTrue(self.at.button(key='actividad_optimist_cerrar').disabled)
        self.confirmar()
        self.at.button(key='actividad_optimist_cerrar').click().run()
        self.assertEqual(len(self.at.exception),0)
        self.m[1].assert_called_once_with('supabase',[dict(id_unidad=10,fecha_fin=date(2025,6,1),version='v1')],confirmar=True)
        self.assertIn('1 unidad(es)',self.at.success[0].value)

    def test_conflicto_visible_y_error_tecnico_sin_credenciales(self):
        self.seleccionar(date(2025,6,1))
        self.at.run();self.confirmar()
        self.m[1].side_effect=s.ConflictoError('Ana Lago: cambiaron los resultados.')
        self.at.button(key='actividad_optimist_cerrar').click().run()
        self.assertIn('Ana Lago',self.at.error[0].value)
        self.m[1].side_effect=OSError('CLAVE_PRIVADA')
        self.at.button(key='actividad_optimist_cerrar').click().run()
        self.assertNotIn('CLAVE_PRIVADA',self.at.error[0].value)

    def test_unidad_anomala_solo_se_muestra_para_revision(self):
        self.m[0].return_value=[{**UNIDAD,'permite_cierre':False}]
        self.at.run()
        self.assertEqual(len(self.at.exception),0)
        self.assertTrue(any('miembros o roles' in a.value for a in self.at.warning))
        self.assertFalse(any(b.key=='actividad_optimist_cerrar' for b in self.at.button))
        self.m[1].assert_not_called()

    def test_sin_unidades_y_filtro_de_nacimiento_pendiente(self):
        self.m[0].return_value=[]
        self.at.run()
        self.assertEqual(len(self.at.exception),0)
        self.assertTrue(any('No hay unidades abiertas' in a.value for a in self.at.info))
        self.m[1].assert_not_called()
