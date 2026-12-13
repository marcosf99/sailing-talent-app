from datetime import date
import unittest
from unittest.mock import patch
from sqlalchemy.exc import OperationalError
from streamlit.testing.v1 import AppTest
from app import datos
from services import informes, programas as s

BASE = dict(programa_id=1,nombre='Programa 420',federacion_id=1,clase_id=2,tecnico_id='T1',nivel='N3',
    fecha_inicio=date(2026,1,1),fecha_fin=None,descripcion='Objetivos',federacion='Galicia',clase='420',tecnico='Ana Técnica')
SCRIPT = '''from app import programas
def lectura(clave,funcion,*args):return funcion(*args)
programas.mostrar('supabase','motor',lectura)
'''


class ProgramasInterfaz(unittest.TestCase):
    def setUp(self):
        self.programas = [BASE.copy()]
        self.miembros = []
        parches = [patch.object(s,'listar_programas',side_effect=lambda m:[dict(p) for p in self.programas]),
            patch.object(s,'listar_miembros',side_effect=lambda *a:list(self.miembros)),
            patch.object(datos,'cargar_federaciones',return_value=[dict(id_federacion=1,nombre='Galicia')]),
            patch.object(datos,'cargar_clases',return_value=[dict(id_clase=2,nombre='420')]),
            patch.object(informes,'listar_tecnicos',return_value=[dict(dni='T1',nombre='Ana',apellidos='Técnica'),dict(dni='T2',nombre='Luis',apellidos='Técnico')]),
            patch.object(datos,'buscar',return_value=[dict(dni='D1',nombre='Eva',apellidos='Pérez',club='Vigo')]),
            patch.object(s,'guardar_en_proveedor',return_value=1)]
        self.m = [p.start() for p in parches]
        self.addCleanup(lambda:[p.stop() for p in reversed(parches)])
        self.at = AppTest.from_string(SCRIPT,default_timeout=15)

    def campo(self,label):return next(x for x in self.at.text_input if x.label==label)
    def selector(self,label):return next(x for x in self.at.selectbox if x.label==label)
    def fecha(self,label):return next(x for x in self.at.date_input if x.label==label)
    def pulsar(self,label):next(b for b in self.at.button if b.label==label).click().run()

    def test_listado_sin_escrituras_y_responsable_visible(self):
        self.at.run()
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual([x.label for x in self.at.tabs],['Datos y técnico responsable','Deportistas del programa'])
        self.assertEqual(self.selector('Técnico responsable *').value,'T1')
        self.m[-1].assert_not_called()

    def test_crear_con_fechas_descripcion_y_tecnico(self):
        self.programas.clear();self.at.run()
        self.campo('Nombre del programa *').set_value('Plan nuevo')
        self.campo('Nivel del programa *').set_value('2032')
        self.selector('Federación responsable *').set_value(1)
        self.selector('Clase del programa *').set_value(2)
        self.selector('Técnico responsable *').set_value('T2')
        self.fecha('Inicio del programa *').set_value(date(2027,1,1))
        self.at.text_area[0].set_value('Descripción nueva')
        self.programas.append({**BASE,'nombre':'Plan nuevo'})
        self.pulsar('Crear programa')
        self.assertEqual(len(self.at.exception),0)
        args=self.m[-1].call_args.args
        self.assertEqual(args[:2],('supabase','programa'))
        self.assertEqual((args[2]['nombre'],args[2]['tecnico_id'],args[2]['descripcion']),('Plan nuevo','T2','Descripción nueva'))
        self.assertEqual(args[2]['fecha_inicio'],date(2027,1,1))
        self.assertEqual(self.at.radio(key='programas_accion').value,'Gestionar programa')

    def test_sustituir_responsable_y_cierre_explicito(self):
        self.at.run();self.selector('Técnico responsable *').set_value('T2')
        self.fecha('Cierre del programa (opcional)').set_value(date(2027,6,30))
        self.at.checkbox[0].check()
        self.pulsar('Guardar programa')
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(self.m[-1].call_args.args[2]['tecnico_id'],'T2')
        self.assertTrue(self.m[-1].call_args.kwargs['cerrar_pertenencias'])
        self.assertEqual(self.m[-1].call_args.kwargs['original']['programa_id'],1)

    def test_incorporar_persona_existente(self):
        self.at.run();self.selector('Deportista que se incorporará').set_value('D1')
        self.fecha('Fecha de incorporación *').set_value(date(2026,3,1))
        self.pulsar('Añadir deportista')
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(self.m[-1].call_args.args[:3],('supabase','pertenencia',1))
        self.assertEqual(self.m[-1].call_args.args[3]['deportista_id'],'D1')

    def test_error_no_pierde_formulario_y_no_expone_conexion(self):
        self.at.run();self.campo('Nombre del programa *').set_value('Borrador')
        self.m[-1].side_effect=OperationalError('CLAVE_PRIVADA',{},Exception('secreto'))
        self.pulsar('Guardar programa')
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(self.campo('Nombre del programa *').value,'Borrador')
        self.assertNotIn('CLAVE_PRIVADA',self.at.error[0].value)

    def test_baseline_no_cambia_si_otro_usuario_actualiza_listado(self):
        self.at.run();self.programas[0]['nombre']='Cambio externo'
        self.campo('Nombre del programa *').set_value('Mi cambio')
        self.pulsar('Guardar programa')
        self.assertEqual(self.m[-1].call_args.kwargs['original']['nombre'],'Programa 420')

    def test_editar_salida_del_periodo(self):
        self.miembros.append(dict(pertenencia_id=5,programa_id=1,deportista_id='D1',nombre='Eva',apellidos='Pérez',
            club='Vigo',fecha_inicio=date(2026,2,1),fecha_fin=None,motivo_salida=None))
        self.at.run();self.fecha('Salida del periodo (opcional)').set_value(date(2026,6,30))
        self.campo('Motivo de salida del periodo').set_value('Cambio de programa')
        self.pulsar('Guardar pertenencia')
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(self.m[-1].call_args.kwargs['original']['pertenencia_id'],5)
        self.assertEqual(self.m[-1].call_args.args[3]['fecha_fin'],date(2026,6,30))
