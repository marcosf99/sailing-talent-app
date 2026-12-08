from datetime import date
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from app import datos,gestion_deportistas as g
from services import deportistas as s

ORIGINAL=dict(dni='STDEMO0001',nombre='Alba',apellidos='Lago',fecha_nacimiento=date(2012,1,4),sexo='Femenino',id_club=1)
SCRIPT='''
import streamlit as st
from app import gestion_deportistas

def lectura(clave,funcion,*args):
    return funcion(*args)

gestion_deportistas.mostrar("supabase","motor",lectura)
'''
class TestFormularios(unittest.TestCase):
    def setUp(self):
        pp=[patch.object(datos,'cargar_clubes',return_value=[dict(id_club=1,nombre='Portosín',federacion='Galicia',id_federacion=1),dict(id_club=2,nombre='Palma',federacion='Baleares',id_federacion=2)]),patch.object(datos,'buscar',return_value=[{**ORIGINAL,'club':'Portosín'}]),patch.object(g,'cargar_original',return_value=ORIGINAL.copy()),patch.object(s,'guardar_en_proveedor',return_value='PRUEBA-001')]
        pp.append(patch.object(datos,'cargar_federaciones',return_value=[dict(id_federacion=1,nombre='Galicia'),dict(id_federacion=2,nombre='Baleares'),dict(id_federacion=3,nombre='Canarias')]))
        self.m=[p.start() for p in pp]
        self.addCleanup(lambda:[p.stop() for p in reversed(pp)])
        self.at=AppTest.from_string(SCRIPT,default_timeout=10)
        self.at.session_state['gestion_modo']='Añadir deportista'
    def campo(self,label):return next(x for x in self.at.text_input if x.label==label)
    def guardar(self):next(x for x in self.at.button if x.label in ('Crear deportista','Guardar cambios')).click().run()
    def test_nunca_guarda_al_abrir(self):
        self.at.run();self.assertEqual(len(self.at.exception),0);self.m[3].assert_not_called()
    def test_acceso_directo_no_repite_busqueda_ni_depende_del_limite_del_listado(self):
        self.m[1].return_value=[]
        self.at.session_state['gestion_ficha_solicitada']=('supabase',ORIGINAL['dni'])
        self.at.run()
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(self.at.radio(key='gestion_modo').value,'Editar ficha')
        self.assertEqual(self.campo('DNI / documento').value,ORIGINAL['dni'])
        self.m[1].assert_not_called()
        self.m[2].assert_called_once_with('motor',ORIGINAL['dni'])
        self.m[3].assert_not_called()
    def test_solicitud_de_otro_proveedor_no_abre_su_ficha(self):
        self.at.session_state['gestion_ficha_solicitada']=('cloudsql',ORIGINAL['dni'])
        self.at.run()
        self.assertEqual(self.at.radio(key='gestion_modo').value,'Añadir deportista')
        self.m[2].assert_not_called()
    def test_ficha_directa_eliminada_no_se_sustituye_por_otra(self):
        self.at.session_state['gestion_ficha_solicitada']=('supabase',ORIGINAL['dni'])
        self.m[2].return_value=None
        self.at.run()
        self.assertEqual(len(self.at.exception),0)
        self.assertTrue(any('ya no existe' in a.value for a in self.at.warning))
        self.m[1].assert_not_called()
        self.m[3].assert_not_called()
    def test_acceso_directo_conserva_ficha_tras_cambiar_documento(self):
        self.at.session_state['gestion_ficha_solicitada']=('supabase',ORIGINAL['dni'])
        self.m[2].side_effect=lambda m,d:{**ORIGINAL,'dni':d}
        self.m[3].return_value='12345678Z'
        self.at.run()
        self.campo('DNI / documento').set_value('12345678Z')
        self.guardar()
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(self.at.session_state['gestion_acceso_directo'],('supabase','12345678Z'))
        self.assertEqual(self.campo('DNI / documento').value,'12345678Z')
    def test_navegacion_real_abre_el_mismo_formulario(self):
        script='''
import streamlit as st
from app import gestion_deportistas as g
def lectura(clave,funcion,*args):return funcion(*args)
def consulta():g.acceso_edicion('supabase','STDEMO0001',pagina,clave='ir_ficha')
def gestion():g.mostrar('supabase','motor',lectura)
pagina=st.Page(gestion,title='Gestión',url_path='gestion-deportistas')
st.navigation([st.Page(consulta,title='Consulta',default=True),pagina]).run()
'''
        self.at=AppTest.from_string(script,default_timeout=10).run()
        self.at.button(key='ir_ficha').click().run()
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(self.campo('DNI / documento').value,ORIGINAL['dni'])
        self.m[1].assert_not_called()
        self.m[3].assert_not_called()
    def test_alta_confirmada_limpia_formulario(self):
        at=self.at.run()
        self.campo('DNI / documento').set_value('PRUEBA-001')
        self.campo('Nombre *').set_value('Nombre')
        self.campo('Apellidos *').set_value('Apellido')
        self.guardar()
        self.assertEqual(len(at.exception),0)
        self.assertIn('guardada en Supabase',at.success[0].value)
        self.assertEqual(self.campo('Nombre *').value,'')
        self.assertEqual(self.m[3].call_count,1)
        self.assertEqual(self.m[3].call_args.args[0],'supabase')
    def test_error_validacion_visible(self):
        at=self.at.run();self.m[3].side_effect=s.ValidacionError('El campo nombre es obligatorio.')
        self.guardar()
        self.assertEqual(len(at.exception),0)
        self.assertIn('obligatorio',at.error[0].value)
    def test_edicion_documento_editable_y_baseline(self):
        at=self.at.run();at.radio[0].set_value('Editar ficha').run()
        self.assertEqual(len(at.exception),0)
        self.assertFalse(self.campo('DNI / documento').disabled)
        self.campo('DNI / documento').set_value('12345678Z')
        self.campo('Nombre *').set_value('Alba María')
        self.guardar()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(self.m[3].call_args.args[1]['nombre'],'Alba María')
        self.assertEqual(self.m[3].call_args.args[1]['dni'],'12345678Z')
        self.assertEqual(self.m[3].call_args.args[2]['nombre'],'Alba')
    def test_cambiar_nacimiento_fuerza_revision_edad_solo_del_proveedor_guardado(self):
        at=self.at.run();at.radio[0].set_value('Editar ficha').run()
        at.session_state['edad_revisada_supabase']='revisado hoy'
        at.session_state['edad_revisada_cloudsql']='revisado hoy'
        next(c for c in at.date_input if c.label=='Fecha de nacimiento (opcional)').set_value(date(2010,1,4)).run()
        self.guardar()
        self.assertEqual(len(at.exception),0)
        self.assertNotIn('edad_revisada_supabase',at.session_state)
        self.assertEqual(at.session_state['edad_revisada_cloudsql'],'revisado hoy')
        self.assertEqual(self.m[3].call_args.args[1]['fecha_nacimiento'],date(2010,1,4))
    def test_editar_nombre_sin_cambiar_nacimiento_no_repite_revision_edad(self):
        at=self.at.run();at.radio[0].set_value('Editar ficha').run()
        at.session_state['edad_revisada_supabase']='revisado hoy'
        self.campo('Nombre *').set_value('Alba María')
        self.guardar()
        self.assertEqual(at.session_state['edad_revisada_supabase'],'revisado hoy')
    def test_nacimiento_no_guardado_no_fuerza_cierre(self):
        at=self.at.run();at.radio[0].set_value('Editar ficha').run()
        at.session_state['edad_revisada_supabase']='revisado hoy'
        next(c for c in at.date_input if c.label=='Fecha de nacimiento (opcional)').set_value(date(2010,1,4)).run()
        self.m[3].side_effect=s.ConflictoError('Recarga la ficha.')
        self.guardar()
        self.assertEqual(at.session_state['edad_revisada_supabase'],'revisado hoy')
    def test_conflicto_no_limpia_borrador(self):
        at=self.at.run();at.radio[0].set_value('Editar ficha').run()
        self.campo('Nombre *').set_value('Cambio pendiente')
        self.m[3].side_effect=s.ConflictoError('La ficha cambió. Recarga la ficha.')
        self.guardar()
        self.assertEqual(len(at.exception),0)
        self.assertIn('Recarga',at.error[0].value)
        self.assertEqual(self.campo('Nombre *').value,'Cambio pendiente')
    def test_recargar_descarta_borrador(self):
        at=self.at.run();at.radio[0].set_value('Editar ficha').run()
        self.campo('Nombre *').set_value('Borrador').run()
        next(b for b in at.button if b.label=='Recargar ficha').click().run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(self.campo('Nombre *').value,'Alba')
    def test_busqueda_vacia_sin_formulario_de_guardado(self):
        at=self.at.run();self.m[1].return_value=[]
        at.radio[0].set_value('Editar ficha').run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('No se han encontrado' in i.value for i in at.info))
        self.m[3].assert_not_called()
    def test_error_de_red_no_expone_detalles(self):
        at=self.at.run();self.m[3].side_effect=OSError('CONTRASEÑA_PRIVADA')
        self.guardar()
        self.assertEqual(len(at.exception),0)
        self.assertIn('No se pudo confirmar',at.error[0].value)
        self.assertNotIn('CONTRASEÑA_PRIVADA',at.error[0].value)

    def selector(self, etiqueta):
        return next(x for x in self.at.selectbox if x.label==etiqueta)
    def test_federacion_filtra_clubes(self):
        at=self.at.run()
        self.selector('Federación autonómica').set_value(2).run()
        self.assertEqual(self.selector('Club').options,['Sin club','Palma · Baleares'])
        self.assertEqual(len(at.exception),0)
        self.m[3].assert_not_called()
    def test_cambio_federacion_conserva_borrador_y_limpia_club(self):
        at=self.at.run()
        self.campo('Nombre *').set_value('Nombre pendiente').run()
        self.selector('Club').set_value(1).run()
        self.selector('Federación autonómica').set_value(2).run()
        self.assertEqual(self.campo('Nombre *').value,'Nombre pendiente')
        self.assertIsNone(self.selector('Club').value)
        self.m[3].assert_not_called()
        self.assertEqual(len(at.exception),0)
    def test_edicion_inicia_en_federacion_original(self):
        at=self.at.run();at.radio[0].set_value('Editar ficha').run()
        self.assertEqual(self.selector('Federación autonómica').value,1)
        self.assertEqual(self.selector('Club').value,1)
    def test_federacion_sin_clubes(self):
        at=self.at.run();self.selector('Federación autonómica').set_value(3).run()
        self.assertEqual(self.selector('Club').options,['Sin club'])
        self.assertTrue(any('No hay clubes' in x.value for x in at.info))
        self.assertEqual(len(at.exception),0)
    def test_guardado_utiliza_club_filtrado(self):
        at=self.at.run()
        self.selector('Federación autonómica').set_value(2).run()
        self.selector('Club').set_value(2).run()
        self.campo('DNI / documento').set_value('PRUEBA-002')
        self.campo('Nombre *').set_value('Prueba')
        self.campo('Apellidos *').set_value('Club')
        self.guardar()
        self.assertEqual(self.m[3].call_args.args[1]['id_club'],2)
        self.assertEqual(len(at.exception),0)

    def test_busqueda_unificada_prioriza_nacimiento_y_conserva_filtros_al_guardar(self):
        pendiente = {**ORIGINAL, 'fecha_nacimiento': None, 'club': 'Portosín'}
        self.m[2].return_value = {k: pendiente[k] for k in ORIGINAL}
        with patch.object(s, 'buscar_para_gestion', return_value=[pendiente]) as buscar:
            self.at.run()
            self.at.radio(key='gestion_modo').set_value('Editar ficha').run()
            self.at.selectbox(key='gestion_filtro_dato_supabase').set_value('Sin fecha de nacimiento').run()
            self.at.selectbox(key='gestion_filtro_fed_supabase').set_value(1).run()
            self.at.selectbox(key='gestion_filtro_club_supabase').set_value(1).run()
            self.assertEqual(len(self.at.exception), 0)
            self.assertEqual(self.at.metric[0].value, '1')
            self.assertEqual(len(self.at.date_input), 1)
            buscar.assert_called_with('motor', '', 1, 1, 'Sin fecha de nacimiento')
            self.m[3].assert_not_called()
            self.at.date_input[0].set_value(date(2012, 1, 4))
            self.guardar()
            self.assertEqual(len(self.at.exception), 0)
            self.assertEqual(self.at.selectbox(key='gestion_filtro_dato_supabase').value, 'Sin fecha de nacimiento')
            self.assertEqual(self.at.selectbox(key='gestion_filtro_club_supabase').value, 1)
            self.assertEqual(self.m[3].call_args.args[1]['fecha_nacimiento'], date(2012, 1, 4))

    def test_federacion_restringe_clubes_y_resultados_vacios_no_abren_editor(self):
        with patch.object(s, 'buscar_para_gestion', return_value=[]):
            self.at.run()
            self.at.radio(key='gestion_modo').set_value('Editar ficha').run()
            self.at.selectbox(key='gestion_filtro_fed_supabase').set_value(2).run()
            self.assertEqual(len(self.at.exception), 0)
            opciones = self.at.selectbox(key='gestion_filtro_club_supabase').options
            self.assertIn('Palma', opciones)
            self.assertNotIn('Portosín', opciones)
            self.assertEqual(len(self.at.date_input), 0)
            self.m[3].assert_not_called()

    def test_busqueda_y_duplicados_disponibles_en_misma_pantalla(self):
        self.at.session_state['gestion_modo'] = 'Editar ficha'
        self.at.run()
        self.assertEqual(len(self.at.exception), 0)
        self.assertIn('Revisar posibles fichas duplicadas', [e.label for e in self.at.expander])
        self.assertEqual(self.at.selectbox(key='gestion_filtro_dato_supabase').value, 'Todas las fichas')


if __name__=='__main__':unittest.main(verbosity=2)
