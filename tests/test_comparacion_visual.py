from datetime import date
from decimal import Decimal
import json
import unittest
from unittest.mock import patch
import pyarrow as pa
from streamlit.testing.v1 import AppTest
from services import perfiles_visuales as s
from app import candidatos,comparacion_deportiva,consulta_informes

FECHA=date(2026,12,22)
def persona(dni='D1',**cambios):
    return dict(dict(dni=dni,nombre=dni,apellidos='Prueba',edad=18,fecha_nacimiento=date(2008,1,1),fecha_nacimiento_simulada=False,
        altura=Decimal('170'),peso=Decimal('60'),envergadura=Decimal('174'),fecha_medicion=date(2026,10,1),medicion_simulada=False),**cambios)


class Diferencias(unittest.TestCase):
    def test_signos_referencia_y_valores_ausentes(self):
        a=persona();b=persona('D2',altura=Decimal('174.5'))
        self.assertEqual(s.diferencia(b,a,'altura')[0],4.5)
        self.assertEqual(s.diferencia(a,b,'altura')[0],-4.5)
        self.assertEqual(s.diferencia(a,a,'altura'),(0,'Referencia'))
        self.assertIsNone(s.diferencia(persona(altura=None),a,'altura')[0])
        self.assertIsNone(s.diferencia(a,persona(altura=None),'altura')[0])

    def test_datos_de_origen_distinto_no_generan_diferencia(self):
        a=persona();b=persona('D2',medicion_simulada=True,fecha_nacimiento_simulada=True)
        self.assertIsNone(s.diferencia(b,a,'altura')[0])
        self.assertIsNone(s.diferencia(b,a,'edad')[0])
        self.assertEqual(s.diferencia(b,persona(medicion_simulada=True),'peso')[0],0)

    def test_fechas_no_inventadas_y_edad_sin_nacimiento(self):
        a=persona();b=persona('D2',fecha_medicion=date(2026,10,3))
        self.assertIn('2 días',s.diferencia(b,a,'altura')[1])
        self.assertIsNone(s.diferencia(persona(fecha_medicion=None),a,'altura')[0])
        self.assertIsNone(s.diferencia(persona(fecha_nacimiento=None),a,'edad')[0])
        for invalido in [float('nan'),float('inf'),True,None]:self.assertIsNone(s.numero(invalido))


SCRIPT='''
import streamlit as st
from datetime import date
from app import comparacion_visual
def lectura(clave,funcion,*args):return funcion(*args)
comparacion_visual.mostrar('supabase',date(2026,12,22),'motor',lectura,st.session_state['personas'])
'''
CLAVE='comparar_referencia_supabase_D1_D2_D3'


class Interfaz(unittest.TestCase):
    def setUp(self):
        self.personas=[persona(),persona('D2',altura=174,fecha_medicion=date(2026,10,3)),persona('D3',altura=None,peso=None,envergadura=None,fecha_medicion=None)]
        for p in (patch.object(candidatos,'mostrar_comparacion_fisica'),patch.object(comparacion_deportiva,'mostrar'),patch.object(consulta_informes,'mostrar_comparacion')):
            p.start();self.addCleanup(p.stop)
        self.at=AppTest.from_string(SCRIPT)
        self.at.session_state['personas']=self.personas

    def puntos(self):
        proto=self.at.get('arrow_vega_lite_chart')[0].proto
        return [r for d in proto.datasets for r in pa.ipc.open_stream(d.data.data).read_all().to_pylist() if 'Diferencia' in r]

    def test_tarjetas_y_diferencias_cambian_con_referencia(self):
        at=self.at.run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual([t.label for t in at.tabs],['Vista general','Resultados','Antropometría','Informes'])
        self.assertEqual([r['Diferencia'] for r in self.puntos()],[0,4])
        self.assertTrue(any('fechas distintas' in i.value for i in at.info))
        at.selectbox(key=CLAVE).set_value('D2').run()
        self.assertEqual([r['Diferencia'] for r in self.puntos()],[-4,0])
        self.assertEqual(len(at.exception),0)

    def test_no_se_representan_ausencias_como_ceros(self):
        self.at.run()
        self.assertFalse(any('D3' in r['Regatista'] for r in self.puntos()))
        self.assertTrue(any('Dato pendiente' in c.value for c in self.at.caption))
        self.assertTrue(any(m.value=='Pendiente' for m in self.at.metric))

    def test_colores_estables_al_cambiar_referencia_y_medida(self):
        self.at.run()
        spec=lambda:json.loads(self.at.get('arrow_vega_lite_chart')[0].proto.spec)['layer'][1]['encoding']['color']['scale']
        colores=spec()
        self.at.selectbox(key=CLAVE).set_value('D2').run()
        self.at.selectbox(key=CLAVE+'_medida').set_value('peso').run()
        self.assertEqual(spec(),colores)
        self.assertEqual(colores['range'],list(s.PALETA))

    def test_simulacion_visible_y_origen_mixto_sin_diferencias(self):
        self.at.session_state['personas']=[self.personas[0],dict(self.personas[1],medicion_simulada=True,fecha_nacimiento_simulada=True),self.personas[2]]
        at=self.at.run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('Antropometría simulada' in w.value for w in at.warning))
        self.assertEqual(len(at.get('arrow_vega_lite_chart')),0)
        self.assertTrue(any('Orígenes distintos' in c.value for c in at.caption))
