from datetime import date
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from app import acceso
from services import comparacion_deportiva as s
from test_comparacion_deportiva import fila,FECHA

PERSONAS=[dict(dni=d,nombre=d,apellidos='Prueba') for d in ['D1','D2','D3']]
SCRIPT='''
from datetime import date
from app import comparacion_deportiva
def lectura(clave,funcion,*args):return funcion(*args)
comparacion_deportiva.mostrar('supabase',date(2026,12,22),'motor',lectura,
    [dict(dni=d,nombre=d,apellidos='Prueba') for d in ['D1','D2','D3']])
'''
CLAVE='comparar_deportivo_supabase_D1_D2_D3'


class ComparacionInterfaz(unittest.TestCase):
    def setUp(self):
        pp=[patch.object(s,'cargar',return_value=[fila(),fila('D2',puesto=20)]),
            patch.object(s,'guardar_flota_en_proveedor'),patch.object(acceso,'puede_editar',return_value=True)]
        self.m=[p.start() for p in pp]
        self.addCleanup(lambda:[p.stop() for p in reversed(pp)])
        self.at=AppTest.from_string(SCRIPT)

    def test_comparte_regatas_y_ausente_sin_puntuacion(self):
        at=self.at.run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('D3 Prueba' in i.value for i in at.info))
        self.assertEqual(len(at.dataframe[0].value),3)
        self.assertTrue(at.dataframe[0].value.iloc[2]['Mejor puesto']!=at.dataframe[0].value.iloc[2]['Mejor puesto'])
        self.assertTrue(any('Regata' in df.value.columns for df in at.dataframe))
        self.m[1].assert_not_called()

    def test_internacional_no_ofrece_ajuste_ni_edicion_de_flota(self):
        self.m[0].return_value=[fila(nivel='Internacional'),fila('D2',nivel='Internacional')]
        at=self.at.run()
        self.assertEqual(len(at.exception),0)
        self.assertFalse(any(r.label=='Cómo representar el resultado' for r in at.radio))
        self.assertFalse(any('flota' in b.label for b in at.button))
        self.assertTrue(any('sin ajuste' in c.value for c in at.caption))
        self.assertNotIn('Mediana relativa (0–100)',at.dataframe[0].value.columns)
        self.assertFalse(any('Flota total' in d.value.columns for d in at.dataframe))

    def test_nacional_sin_flota_no_inventa_porcentajes(self):
        self.m[0].return_value=[fila(participantes_flota=None,fuente_flota=None)]
        at=self.at.run()
        at.radio(key=CLAVE+'_medida').set_value('Posición relativa en la flota').run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(len(at.get('arrow_vega_lite_chart')),0)
        self.assertTrue(any('no tienen una flota válida' in i.value for i in at.info))

    def test_lectura_no_edita_y_guardado_requiere_confirmacion(self):
        self.m[2].return_value=False
        at=self.at.run()
        self.assertEqual(len(at.exception),0)
        self.assertFalse(any(b.label=='Guardar contexto de flota' for b in at.button))
        self.m[2].return_value=True;at.run()
        next(b for b in at.button if b.label=='Guardar contexto de flota').click().run()
        self.assertTrue(any('Confirma' in e.value for e in at.error))
        self.m[1].assert_not_called()

    def test_edades_simuladas_se_separan_con_advertencia(self):
        self.m[0].return_value=[fila(simulada=True),fila('D2',simulada=True),fila('D3')]
        at=self.at.run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('edades simuladas' in w.value for w in at.warning))
        self.assertEqual(at.dataframe[0].value.iloc[2]['Regatas de la selección'],0)
