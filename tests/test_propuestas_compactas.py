from datetime import date
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services import convocatorias
from app import propuestas_compactas as c
from test_convocatorias import evidencia,FECHA
from test_propuestas_visuales import SCRIPT


def perfiles(filas,rol='Patron'):
    return convocatorias.proponer(filas,destino='470',fecha=FECHA,rol=rol,exigir_rol=False)['propuestas']


class SeleccionCompacta(unittest.TestCase):
    def test_identidad_no_nombre_y_preserva_selecciones_fuera_de_la_pagina(self):
        ps=perfiles([evidencia('D1'),evidencia('D2')])
        self.assertEqual(c.actualizar_seleccion(['OCULTO','D1'],ps,['D2::420']),['OCULTO','D2'])
        self.assertEqual(c.actualizar_seleccion(['D1','OCULTO'],ps,['D1::420']),['D1','OCULTO'])
        with self.assertRaises(ValueError):c.actualizar_seleccion([],ps,['OTRO::420'])

    def test_limite_global_de_tres_y_sin_duplicar_por_procedencias(self):
        ps=perfiles([evidencia('D1'),evidencia('D2'),evidencia('D3'),evidencia('D4')])
        with self.assertRaises(ValueError):c.actualizar_seleccion(['OCULTO'],ps,['D1::420','D2::420','D3::420'])
        duplicados=[ps[0],dict(ps[0],clase='29er')]
        self.assertEqual(c.actualizar_seleccion([],duplicados,['D1::420','D1::29er']),['D1'])

    def test_datos_ausentes_no_cero_y_simulacion_junto_al_valor(self):
        p=perfiles([evidencia(fecha_nacimiento_simulada=True,medicion_simulada=True,
            altura=180,fecha_medicion=date(2026,1,1))],rol='Tripulante')
        m=c.marco_candidatos(p,[],'Tripulante')
        self.assertIn('simulada',m.iloc[0]['Edad'])
        self.assertEqual(m.iloc[0]['Origen de la medida'],'Simulada')
        p[0].update(altura=None,edad=None,regatas=0)
        m=c.marco_candidatos(p,[],'Tripulante')
        self.assertIsNone(m.iloc[0]['Altura (cm)'])
        self.assertIsNone(m.iloc[0]['Índice'])
        self.assertTrue(m.iloc[0]['Edad'].startswith('Pendiente'))


class VistaCompacta(unittest.TestCase):
    def setUp(self):
        self.filas=[evidencia('D'+str(i),nombre='Ana'+str(i),puesto=i) for i in range(1,8)]
        for p in [patch.object(convocatorias,'contexto',return_value=[dict(nombre='420',ultima=FECHA,regatas=1)]),
                  patch.object(convocatorias,'cargar_evidencias',side_effect=lambda *a,**k:self.filas)]:
            p.start();self.addCleanup(p.stop)
        self.at=AppTest.from_string(SCRIPT).run()
        self.at.button(key='olimpica_barco_470').click().run()
        next(b for b in self.at.button if b.label=='Buscar candidatos').click().run()

    def aplicar(self,ediciones):
        # Igual que el navegador: el editor devuelve las ediciones al enviar el formulario.
        clave=next(k for k in self.at.session_state.filtered_state if k.startswith('olimpica_tabla_') and not k.startswith('olimpica_tabla_form_') and k!='olimpica_tabla_mas_datos')
        self.at.session_state[clave]={'edited_rows':ediciones,'added_rows':[],'deleted_rows':[]}
        next(b for b in self.at.button if b.label=='Aplicar selección').click().run()
        self.assertEqual(len(self.at.exception),0)

    def test_tabla_inicial_y_detalle_sin_cargar_comparacion(self):
        from app import datos
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(self.at.radio(key='olimpica_presentacion').value,'Vista compacta')
        self.assertEqual(len(self.at.dataframe[0].value),6)
        self.assertFalse(any(e.label.startswith('Perfil seleccionado:') for e in self.at.expander))
        with patch.object(datos,'comparar') as leer:
            self.at.button(key='olimpica_ver_tabla').click().run()
            self.assertEqual(len(self.at.exception),0)
            self.assertTrue(any(e.label.startswith('Perfil seleccionado: Ana1') for e in self.at.expander))
            leer.assert_not_called()

    def test_seleccion_en_editor_se_conserva_entre_paginas_y_tarjetas(self):
        self.aplicar({0:{'Comparar':True},1:{'Comparar':True}})
        self.assertEqual(self.at.session_state['olimpica_lista'],['D1','D2'])
        self.at.button(key='olimpica_siguiente').click().run()
        self.aplicar({0:{'Comparar':True}})
        self.assertEqual(self.at.session_state['olimpica_lista'],['D1','D2','D7'])
        self.at.radio(key='olimpica_presentacion').set_value('Tarjetas').run()
        self.assertEqual(self.at.session_state['olimpica_lista'],['D1','D2','D7'])
        self.at.button(key='olimpica_elegir_D7::420').click().run()
        self.at.radio(key='olimpica_presentacion').set_value('Vista compacta').run()
        self.assertFalse(self.at.dataframe[0].value.iloc[0]['Comparar'])

    def test_limite_no_aplica_parcialmente_y_desmarcar_solo_afecta_a_visibles(self):
        self.aplicar({0:{'Comparar':True},1:{'Comparar':True},2:{'Comparar':True},3:{'Comparar':True}})
        self.assertEqual(self.at.session_state['olimpica_lista'],[])
        self.assertTrue(any('hasta tres' in e.value for e in self.at.error))
        self.aplicar({0:{'Comparar':True}})
        self.at.button(key='olimpica_siguiente').click().run()
        self.aplicar({0:{'Comparar':True}})
        self.aplicar({0:{'Comparar':False}})
        self.assertEqual(self.at.session_state['olimpica_lista'],['D1'])

    def test_tripulantes_altura_antes_indice_y_solo_seleccion_editable(self):
        self.filas=[evidencia(altura=180,fecha_medicion=date(2026,1,1),medicion_simulada=True)]
        self.at.selectbox(key='olimpica_rol_470').set_value('Tripulante').run()
        next(b for b in self.at.button if b.label=='Buscar candidatos').click().run()
        self.assertEqual(len(self.at.exception),0)
        editor=next(d for d in self.at.dataframe if 'Comparar' in d.value.columns)
        tabla=editor.value
        self.assertLess(list(tabla.columns).index('Altura (cm)'),list(tabla.columns).index('Índice'))
        self.assertEqual(tabla.iloc[0]['Origen de la medida'],'Simulada')
        import json
        configuracion=json.loads(editor.proto.columns)
        self.assertFalse(configuracion['Comparar'].get('disabled',False))
        self.assertTrue(configuracion['Regatista']['disabled'])
