"""Completar nacimientos consecutivos en el mismo editor, sin datos reales."""
import copy
from datetime import date
import unittest
from unittest.mock import patch
from sqlalchemy import create_engine,event,text
from streamlit.testing.v1 import AppTest
from app import datos,gestion_deportistas as g,acceso
from services import deportistas as s
from services import nacimientos
import pandas as pd
from test_gestion_interfaz import SCRIPT


class NacimientosConsecutivos(unittest.TestCase):
    def setUp(self):
        self.fichas={d:dict(dni=d,nombre=n,apellidos='Lago',fecha_nacimiento=f,sexo=None,id_club=c)
            for d,n,f,c in [('TEMP-A','Ana',None,1),('TEMP-B','Berta',None,1),
                            ('TEMP-C','Carlos',None,2),('TEMP-D','David',date(2011,2,3),1)]}
        clubes=[dict(id_club=1,nombre='Club A',federacion='Galicia',id_federacion=1),
                dict(id_club=2,nombre='Club B',federacion='Baleares',id_federacion=2)]
        def buscar(motor,texto='',fed=None,club=None,dato='Todas las fichas',excluir=()):
            return [dict(f,club=clubes[f['id_club']-1]['nombre']) for f in self.fichas.values()
                if f['dni'] not in excluir and (dato!='Sin fecha de nacimiento' or f['fecha_nacimiento'] is None)
                and (club is None or f['id_club']==club) and (fed is None or f['id_club']==fed)]
        def guardar(proveedor,campos,original):
            self.assertEqual(self.fichas[original['dni']],original)
            self.fichas.pop(original['dni'])
            self.fichas[campos['dni']]=copy.deepcopy(campos)
            return campos['dni']
        parches=[patch.object(datos,'cargar_clubes',return_value=clubes),
            patch.object(datos,'cargar_federaciones',return_value=[dict(id_federacion=1,nombre='Galicia'),dict(id_federacion=2,nombre='Baleares')]),
            patch.object(datos,'buscar',side_effect=lambda m,t,c:buscar(m,t,club=c)),
            patch.object(s,'buscar_para_gestion',side_effect=buscar),
            patch.object(g,'cargar_original',side_effect=lambda m,d:copy.deepcopy(self.fichas[d])),
            patch.object(s,'guardar_en_proveedor',side_effect=guardar),
            patch.object(acceso,'puede_editar',return_value=True)]
        self.m=[p.start() for p in parches]
        for p in parches:self.addCleanup(p.stop)
        self.at=AppTest.from_string(SCRIPT,default_timeout=15)

    def iniciar(self):
        self.at.run()
        self.at.button(key='gestion_completar_nacimientos').click().run()
        self.at.radio(key='gestion_carga_nacimientos_supabase').set_value('Una ficha cada vez').run()
        self.assertEqual(len(self.at.exception),0)

    def test_tabla_por_defecto_no_escribe_y_solo_guarda_celdas_completadas(self):
        def editar(marco,**kwargs):
            self.assertEqual(kwargs['num_rows'],'fixed')
            marco=marco.copy()
            marco.loc['TEMP-A','Fecha de nacimiento']=pd.Timestamp('2011-04-05')
            return marco
        def guardar(proveedor,cambios):
            self.assertEqual(proveedor,'supabase')
            self.assertEqual(cambios,[dict(dni='TEMP-A',nacimiento=date(2011,4,5))])
            self.fichas['TEMP-A']['fecha_nacimiento']=date(2011,4,5)
            return dict(actualizadas=1,cerradas=[],incidencias=[])
        self.at.run()
        with patch.object(nacimientos,'guardar_en_proveedor',side_effect=guardar) as guardado:
            self.at.button(key='gestion_completar_nacimientos').click().run()
            self.assertEqual(self.at.radio(key='gestion_carga_nacimientos_supabase').value,'Tabla por lotes')
            self.assertEqual(len(self.at.date_input),0)
            guardado.assert_not_called()
            with patch.object(g.st,'data_editor',side_effect=editar):
                next(b for b in self.at.button if b.label=='Guardar fechas del lote').click().run()
            self.assertEqual(len(self.at.exception),0)
            guardado.assert_called_once()
            self.assertIsNone(self.fichas['TEMP-B']['fecha_nacimiento'])
            self.assertTrue(any('1 fechas de nacimiento guardadas' in x.value for x in self.at.success))

    def test_tabla_vacia_y_usuario_consulta_no_guardan(self):
        self.at.run();self.at.button(key='gestion_completar_nacimientos').click().run()
        with patch.object(nacimientos,'guardar_en_proveedor') as guardar:
            next(b for b in self.at.button if b.label=='Guardar fechas del lote').click().run()
            self.assertTrue(any('No has introducido' in x.value for x in self.at.info))
            self.m[6].return_value=False
            next(b for b in self.at.button if b.label=='Guardar fechas del lote').click().run()
            guardar.assert_not_called()

    def test_tabla_aplica_filtros_de_federacion_y_club(self):
        self.at.run();self.at.button(key='gestion_completar_nacimientos').click().run()
        self.at.selectbox(key='gestion_filtro_fed_supabase').set_value(2).run()
        self.at.selectbox(key='gestion_filtro_club_supabase').set_value(2).run()
        with patch.object(g.st,'data_editor',side_effect=lambda marco,**kwargs:marco) as editor:
            self.at.run()
        self.assertEqual(list(editor.call_args.args[0].index),['TEMP-C'])

    def guardar(self):
        next(b for b in self.at.button if b.label=='Guardar y siguiente').click().run()
        self.assertEqual(len(self.at.exception),0)

    def test_iniciar_filtra_pendientes_y_no_escribe_ni_inventa_fecha(self):
        self.iniciar()
        self.assertEqual(self.at.radio(key='gestion_modo').value,'Editar ficha')
        self.assertEqual(self.at.selectbox(key='gestion_filtro_dato_supabase').value,'Sin fecha de nacimiento')
        self.assertEqual(len(self.at.date_input),1)
        self.assertIsNone(self.at.date_input[0].value)
        self.assertTrue(next(b for b in self.at.button if b.label=='Guardar y siguiente').disabled)
        self.assertTrue(self.at.selectbox(key='gestion_filtro_dato_supabase').disabled)
        self.m[5].assert_not_called()

    def test_guardar_avanza_conservando_filtros_y_datos_anteriores(self):
        self.iniciar()
        self.at.selectbox(key='gestion_filtro_fed_supabase').set_value(1).run()
        self.at.selectbox(key='gestion_filtro_club_supabase').set_value(1).run()
        self.at.session_state['edad_revisada_supabase']='hoy'
        self.at.session_state['edad_revisada_cloudsql']='hoy'
        self.at.date_input[0].set_value(date(2011,4,5)).run()
        self.guardar()
        self.assertEqual(self.fichas['TEMP-A']['fecha_nacimiento'],date(2011,4,5))
        self.assertEqual(self.at.selectbox(key='gestion_documento').value,'TEMP-B')
        self.assertEqual(self.at.selectbox(key='gestion_filtro_club_supabase').value,1)
        self.assertEqual(self.at.selectbox(key='gestion_filtro_fed_supabase').value,1)
        self.assertIsNone(self.at.date_input[0].value)
        self.assertEqual(self.m[5].call_args.args[1],dict(self.fichas['TEMP-A']))
        self.assertNotIn('edad_revisada_supabase',self.at.session_state)
        self.assertEqual(self.at.session_state['edad_revisada_cloudsql'],'hoy')

    def test_aplazar_y_retomar_no_guarda_fechas(self):
        self.iniciar()
        for _ in range(3):self.at.button(key='gestion_aplazar_nacimiento').click().run()
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(len(self.at.date_input),0)
        self.at.button(key='gestion_retomar_nacimientos').click().run()
        self.assertEqual(self.at.selectbox(key='gestion_documento').value,'TEMP-A')
        self.m[5].assert_not_called()

    def test_completar_ultimo_del_grupo_no_abre_una_ficha_con_fecha(self):
        self.iniciar()
        self.at.selectbox(key='gestion_filtro_club_supabase').set_value(1).run()
        for nacimiento in (date(2011,4,5),date(2012,5,6)):
            self.at.date_input[0].set_value(nacimiento).run()
            self.guardar()
        self.assertEqual(len(self.at.date_input),0)
        self.assertTrue(any('No quedan fechas' in m.value for m in self.at.success))
        self.assertIsNone(self.fichas['TEMP-C']['fecha_nacimiento'])
        self.assertEqual(self.fichas['TEMP-D']['fecha_nacimiento'],date(2011,2,3))

    def test_conflicto_conserva_fecha_escrita_y_no_avanza(self):
        self.iniciar()
        self.at.date_input[0].set_value(date(2011,4,5)).run()
        self.m[5].side_effect=s.ConflictoError('La ficha cambió; recarga antes de guardar.')
        self.guardar()
        self.assertEqual(self.at.selectbox(key='gestion_documento').value,'TEMP-A')
        self.assertEqual(self.at.date_input[0].value,date(2011,4,5))
        self.assertIsNone(self.fichas['TEMP-A']['fecha_nacimiento'])
        self.assertTrue(any('recarga' in e.value for e in self.at.error))

    def test_limites_edad_solo_se_muestran_sin_escribir(self):
        self.iniciar()
        self.at.date_input[0].set_value(date(2009,4,5)).run()
        self.assertTrue(any('31/12/2024' in c.value and '31/12/2026' in c.value for c in self.at.caption))
        self.m[5].assert_not_called()

    def test_cambiar_de_grupo_no_oculta_aplazadas_de_otro_club(self):
        self.iniciar()
        self.at.selectbox(key='gestion_filtro_club_supabase').set_value(1).run()
        self.at.button(key='gestion_aplazar_nacimiento').click().run()
        self.at.selectbox(key='gestion_filtro_club_supabase').set_value(2).run()
        self.assertEqual(self.at.selectbox(key='gestion_documento').value,'TEMP-C')
        self.at.selectbox(key='gestion_filtro_club_supabase').set_value(1).run()
        self.assertEqual(self.at.selectbox(key='gestion_documento').value,'TEMP-A')
        self.m[5].assert_not_called()

    def test_cambiar_otro_dato_utiliza_el_mismo_guardado_de_ficha(self):
        self.iniciar()
        next(t for t in self.at.text_input if t.label=='Nombre *').set_value('Ana María').run()
        self.at.date_input[0].set_value(date(2011,4,5)).run()
        self.guardar()
        self.assertEqual(self.fichas['TEMP-A']['nombre'],'Ana María')
        self.assertEqual(self.fichas['TEMP-A']['fecha_nacimiento'],date(2011,4,5))
        self.m[5].assert_called_once()

    def test_callback_vuelve_a_comprobar_el_permiso_antes_de_escribir(self):
        self.iniciar()
        self.at.date_input[0].set_value(date(2011,4,5)).run()
        self.m[6].return_value=False
        self.guardar()
        self.m[5].assert_not_called()
        self.assertIsNone(self.fichas['TEMP-A']['fecha_nacimiento'])

    def test_salir_recupera_el_editor_y_acceso_directo_sale_de_la_cola(self):
        self.iniciar()
        self.at.button(key='gestion_salir_nacimientos').click().run()
        self.assertTrue(any(b.label=='Guardar cambios' for b in self.at.button))
        self.at.button(key='gestion_completar_nacimientos').click().run()
        self.at.session_state['gestion_ficha_solicitada']=('supabase','TEMP-D')
        self.at.run()
        self.assertEqual(self.at.date_input[0].value,date(2011,2,3))
        self.assertTrue(any(b.label=='Guardar cambios' for b in self.at.button))


class ConsultaNacimientos(unittest.TestCase):
    def test_aplazadas_se_excluyen_antes_del_limite(self):
        motor=create_engine('sqlite:///:memory:');self.addCleanup(motor.dispose)
        event.listen(motor,'before_cursor_execute',lambda c,cu,q,p,ctx,m:(q.replace('public.',''),p),retval=True)
        with motor.begin() as c:
            c.exec_driver_sql('CREATE TABLE federacion(id_federacion INTEGER,nombre TEXT)')
            c.exec_driver_sql('CREATE TABLE club(id_club INTEGER,nombre TEXT,id_federacion INTEGER)')
            c.exec_driver_sql('CREATE TABLE deportista(dni TEXT PRIMARY KEY,nombre TEXT,apellidos TEXT,fecha_nacimiento DATE,sexo TEXT,id_club INTEGER)')
            c.execute(text('INSERT INTO deportista(dni,nombre,apellidos) VALUES (:dni,:nombre,:apellidos)'),
                [dict(dni=f'TEMP-{i:04}',nombre='Ana',apellidos=f'Lago {i:04}') for i in range(503)])
        excluidas=tuple(f'TEMP-{i:04}' for i in range(501))
        filas=s.buscar_para_gestion(motor,dato='Sin fecha de nacimiento',excluir=excluidas)
        self.assertEqual([f['dni'] for f in filas],['TEMP-0501','TEMP-0502'])
