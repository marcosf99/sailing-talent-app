from datetime import date
import copy
import unittest
from streamlit.testing.v1 import AppTest
from services import trayectoria_visual as s

FECHA=date(2026,12,22)
def contenido():
    return dict(ficha=dict(dni='D1',fecha_nacimiento=date(2009,6,1)),
        resultados=[dict(id_competicion=1,clase='Optimist',competicion='Campeonato',fecha_inicio=date(2022,7,1),fecha_fin=date(2022,7,3),posicion_general=5,nivel='Nacional',rol='Patron',puntos=20),
            dict(id_competicion=2,clase='420',competicion='Mundial',fecha_inicio=date(2025,7,1),fecha_fin=date(2025,7,3),posicion_general=20,nivel='Internacional',rol='Tripulante')],
        trayectoria=[dict(id_unidad=3,clase='ILCA 6',fecha_inicio=date(2026,1,1),dni_miembro='D1',rol='Patron')],
        mediciones=[dict(id_registro=7,fecha=date(2024,1,1),altura=175,peso=None)],
        informes=[dict(id_informe=9,fecha=date(2026,1,1),nombre_tecnico='Eva',apellidos_tecnico='Lago',fortalezas='Buen control')])


class Trayectoria(unittest.TestCase):
    def test_fuentes_distingue_regatas_unidades_mediciones_informes(self):
        c=contenido();antes=copy.deepcopy(c)
        r=s.preparar(c,FECHA,sub=19)
        self.assertEqual([e['clase'] for e in r['etapas']],['Optimist','420','ILCA 6'])
        self.assertEqual({e['tipo'] for e in r['eventos']},set(s.TIPOS))
        self.assertIsNone(r['etapas'][2]['primera'])
        self.assertEqual(r['etapas'][2]['regatas'],0)
        self.assertEqual(c,antes)

    def test_no_datos_futuros_y_no_infiere_abandono(self):
        r=s.preparar(contenido(),date(2023,1,1))
        self.assertEqual(len(r['etapas']),1)
        self.assertEqual({e['tipo'] for e in r['eventos']},{'Primera regata','Top 10'})
        self.assertNotIn('abandono',r['etapas'][0])

    def test_resultado_duplicado_entre_unidades_cuenta_una_vez(self):
        c=contenido();c['resultados'].append(dict(c['resultados'][0],id_unidad=4,posicion_general=7))
        r=s.preparar(c,FECHA)
        self.assertEqual(r['etapas'][0]['regatas'],1)
        self.assertEqual(len([e for e in r['eventos'] if e['tipo']=='Top 10']),1)
        self.assertEqual(r['etapas'][0]['mejor_nacional'],5)

    def test_simulacion_edad_y_plazos_separados(self):
        r=s.preparar(contenido(),FECHA,simulada=True,sub=19)
        opt,barco=r['etapas'][:2]
        self.assertEqual(opt['limite_clase']['fin'],date(2024,12,31))
        self.assertEqual(opt['limite_categoria']['fin'],date(2027,12,31))
        self.assertIsNone(barco['limite_clase'])
        self.assertTrue(all('simulada' in e['edad'] for e in r['eventos']))
        self.assertEqual(s.edad(None,FECHA),'Sin edad disponible')
        self.assertEqual(s.edad(date(2027,1,1),FECHA),'Sin edad disponible')

    def test_filtrar_conserva_contexto_fisico_no_lo_atribuye_a_una_clase(self):
        eventos=s.preparar(contenido(),FECHA)['eventos']
        filtrados=s.filtrar(eventos,clases=['420'])
        self.assertEqual({e['tipo'] for e in filtrados},{'Primera regata','Medición','Informe'})
        self.assertTrue(any(e['tipo']=='Regata' for e in s.filtrar(eventos,todas_regatas=True)))
        self.assertEqual(s.filtrar(eventos,tipos=[]),[])
        self.assertEqual(len(s.filtrar(eventos,anio=2022)),2)

    def test_primera_regata_no_se_reemplaza_por_inicio_de_unidad(self):
        c=contenido();c['trayectoria'].append(dict(clase='420',fecha_inicio=date(2024,1,1),rol='Patron',dni_miembro='OTRA'))
        e=s.preparar(c,FECHA)['etapas'][1]
        self.assertEqual(e['primera'],date(2025,7,1))
        self.assertEqual(e['roles'],['Tripulante'])


class Interfaz(unittest.TestCase):
    def app(self):
        # Los datos del ensayo viajan en la sesión, sin consultas ni escrituras.
        at=AppTest.from_string('''
from datetime import date
import streamlit as st
from app import trayectoria_visual
trayectoria_visual.mostrar(st.session_state['datos'],date(2026,12,22),simulada=True)
''')
        at.session_state['datos']=contenido()
        return at

    def test_grafico_detalle_y_plazos_visibles(self):
        at=self.app().run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(len(at.get('arrow_vega_lite_chart')),1)
        self.assertTrue(any('simulados' in x.value for x in at.info))
        self.assertTrue(any('Primera regata:' in x.value for x in at.markdown))
        self.assertTrue(any('Buen control' in x.value for x in at.text))

    def test_filtrar_a_un_ano_y_cambiar_de_hito(self):
        at=self.app().run()
        at.selectbox(key='trayectoria_visual_D1_anio').set_value(2022).run()
        self.assertEqual(len(at.exception),0)
        selector=at.selectbox(key='trayectoria_visual_D1_hito')
        self.assertEqual(len(selector.options),2)
        self.assertTrue(all('2022' in v for v in selector.options))
        at.multiselect(key='trayectoria_visual_D1_tipos').set_value([]).run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(len(at.get('arrow_vega_lite_chart')),0)

    def test_recorrido_menor_limpia_clase_y_ano_que_ya_no_existen(self):
        at=self.app().run()
        at.multiselect(key='trayectoria_visual_D1_clases').set_value(['ILCA 6'])
        at.selectbox(key='trayectoria_visual_D1_anio').set_value(2026).run()
        c=contenido();c['trayectoria']=[];c['informes']=[]
        at.session_state['datos']=c
        at.run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(at.multiselect(key='trayectoria_visual_D1_clases').value,[])
        self.assertIsNone(at.selectbox(key='trayectoria_visual_D1_anio').value)
