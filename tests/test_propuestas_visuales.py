from datetime import date
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services import convocatorias
from test_convocatorias import evidencia,FECHA

SCRIPT='''
from datetime import date
from app import propuestas_olimpicas
def lectura(clave,funcion,*args):return funcion(*args)
propuestas_olimpicas.mostrar('supabase',date(2026,11,1),'motor',lectura)
'''


class PropuestasVisuales(unittest.TestCase):
    def setUp(self):
        # Siete personas en una cohorte; otra en una cohorte distinta.
        self.filas=[evidencia('D'+str(i),nombre='Ana'+str(i),puesto=i) for i in range(1,8)]+[evidencia('D8',nombre='Luz',fecha_nacimiento=date(2004,1,1))]
        pp=[patch.object(convocatorias,'contexto',return_value=[dict(nombre='420',ultima=date(2026,5,1),regatas=1)]),
            patch.object(convocatorias,'cargar_evidencias',side_effect=lambda *a,**k:self.filas)]
        for p in pp:p.start();self.addCleanup(p.stop)
        self.at=AppTest.from_string(SCRIPT)

    def abrir(self):
        self.at.run()
        self.at.button(key='olimpica_barco_470').click().run()
        next(b for b in self.at.button if b.label=='Buscar candidatos').click().run()
        self.at.radio(key='olimpica_presentacion').set_value('Tarjetas').run()
        self.assertEqual(len(self.at.exception),0)
        return self.at

    def test_pagina_de_tarjetas_no_excluye_los_perfiles_restantes(self):
        at=self.abrir()
        self.assertEqual(len([b for b in at.button if b.label=='Ver perfil']),6)
        at.button(key='olimpica_siguiente').click().run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(len([b for b in at.button if b.label=='Ver perfil']),1)
        self.assertTrue(any('Página 2 de 2' in c.value for c in at.caption))

    def test_seleccion_se_conserva_entre_paginas_grupos_y_busquedas(self):
        at=self.abrir()
        at.button(key='olimpica_elegir_D1::420').click().run()
        at.button(key='olimpica_siguiente').click().run()
        at.button(key='olimpica_elegir_D7::420').click().run()
        self.assertEqual(at.session_state['olimpica_lista'],['D1','D7'])
        at.selectbox(key='olimpica_grupo_vista').set_value(('420','22–23 años')).run()
        self.assertEqual(at.session_state['olimpica_lista'],['D1','D7'])
        at.text_input(key='olimpica_busqueda_vista').set_value('No existe').run()
        self.assertEqual(at.session_state['olimpica_lista'],['D1','D7'])
        self.assertFalse(at.button(key='olimpica_comparar_lista').disabled)

    def test_maximo_tres_y_cambiar_objetivo_reinicia_lista(self):
        at=self.abrir()
        for i in range(1,4):at.button(key=f'olimpica_elegir_D{i}::420').click().run()
        self.assertTrue(at.button(key='olimpica_elegir_D4::420').disabled)
        at.button(key='olimpica_barco_ILCA 6').click().run()
        # Una nueva búsqueda en otra embarcación conserva las reglas del destino.
        at.button(key='olimpica_barco_470').click().run()
        at.checkbox(key='olimpica_exigir_470_Patron').uncheck()
        next(b for b in at.button if b.label=='Buscar candidatos').click().run()
        self.assertEqual(at.session_state['olimpica_lista'],[])

    def test_detalle_solo_al_pedirlo_y_fecha_evaluacion_visible(self):
        at=self.abrir()
        self.assertFalse(any(e.label.startswith('Perfil seleccionado:') for e in at.expander))
        at.button(key='olimpica_ver_D1::420').click().run()
        self.assertTrue(any(e.label.startswith('Perfil seleccionado: Ana1') for e in at.expander))
        self.assertTrue(any('Evaluación: 01/11/2026' in i.value for i in at.info))
        self.assertTrue(any(e.label=='Por qué observar y qué comprobar' for e in at.expander))
        self.assertTrue(any('Resultado que más aporta' in c.value for c in at.caption))

    def test_comparacion_solo_al_solicitarla_y_con_lista_visible(self):
        from app import datos,candidatos,consulta_informes,comparacion_deportiva
        with patch.object(datos,'comparar',return_value=[dict(dni='D1',nombre='Ana1',apellidos='Perez'),dict(dni='D2',nombre='Ana2',apellidos='Perez')]) as leer,\
            patch.object(candidatos,'mostrar_comparacion_fisica'),patch.object(consulta_informes,'mostrar_comparacion'),patch.object(comparacion_deportiva,'mostrar') as deportivo:
            at=self.abrir()
            for i in [1,2]:at.button(key=f'olimpica_elegir_D{i}::420').click().run()
            leer.assert_not_called()
            at.button(key='olimpica_comparar_lista').click().run()
            self.assertEqual(len(at.exception),0)
            leer.assert_called_once_with('motor',['D1','D2'],FECHA)
            self.assertEqual([t.label for t in at.tabs],['Vista general','Resultados','Antropometría','Informes'])
            deportivo.assert_called_once()


class Inicio(unittest.TestCase):
    def test_entradas_por_tarea_y_permisos(self):
        script='''
from app import inicio
inicio.mostrar(dict(regatistas='consulta',seguimiento='agenda',propuestas='olimpica',comparar='comparar',gestion='gestion',importar='importar'),False)
'''
        with patch('streamlit.switch_page') as navegar:
            at=AppTest.from_string(script).run()
            self.assertEqual(len(at.exception),0)
            self.assertEqual(len(at.button),4)
            at.button(key='inicio_propuestas').click().run()
            navegar.assert_called_once_with('olimpica')
            self.assertNotIn('inicio_gestion',[b.key for b in at.button])
