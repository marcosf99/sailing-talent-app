from datetime import date
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from app import datos,acceso
from services import planes_seguimiento as s,informes,seguimiento

PERSONA=dict(dni='D1',nombre='Ana',apellidos='Perez',club='Club A',indice_resultados=250,top10_nacionales=1)
SCRIPT='''
from datetime import date
from app import bandeja_prioridades
def lectura(clave,funcion,*args,**kwargs):return funcion(*args,**kwargs)
bandeja_prioridades.mostrar('supabase',date(2023,1,1),'motor',lectura)
'''
PLAN=dict(dni_deportista='D1',nombre='Ana',apellidos='Perez',club='Club A',version=1,responsable='T1',nombre_responsable='Eva Lago',estado='En observación',prioridad='Alta',motivo='Top10',proxima_accion='Medir altura',fecha_revision=date(2020,1,1),actualizado_por='editor',actualizado_en='2026-12-22')


class Bandeja(unittest.TestCase):
    def setUp(self):
        pp=[patch.object(s,'listar',return_value=[PLAN]),patch.object(s,'historial',return_value=[PLAN]),
            patch.object(s,'guardar_en_proveedor'),patch.object(informes,'listar_tecnicos',return_value=[dict(dni='T1',nombre='Eva',apellidos='Lago')]),
            patch.object(acceso,'puede_editar',return_value=True),patch.object(datos,'cargar_clases',return_value=[dict(nombre='420')]),
            patch.object(seguimiento,'listar_regatistas',return_value=[PERSONA])]
        self.m=[p.start() for p in pp]
        self.addCleanup(lambda:[p.stop() for p in reversed(pp)])
        self.at=AppTest.from_string(SCRIPT)

    def test_lectura_no_escribe_y_agenda_usa_hoy_no_fecha_deportiva(self):
        at=self.at.run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(self.m[0].call_args.kwargs['hoy'],date.today())
        self.assertTrue(any('vencida' in w.value for w in at.warning))
        self.m[2].assert_not_called()

    def test_acceso_desde_propuesta_abre_seguimiento_sin_buscar_agenda(self):
        self.at.session_state['plan_ficha_solicitada']=('supabase','FUERA500')
        with patch.object(datos,'cargar_persona_directa',return_value=dict(PERSONA,dni='FUERA500')):
            at=self.at.run()
            self.assertEqual(len(at.exception),0)
            self.m[0].assert_not_called()
            self.m[1].assert_called_once_with('motor','FUERA500')
            self.m[2].assert_not_called()

    def test_consulta_ve_estado_y_no_formulario(self):
        self.m[4].return_value=False
        at=self.at.run()
        self.assertEqual(len(at.exception),0)
        self.assertNotIn('Guardar seguimiento',[b.label for b in at.button])
        self.assertTrue(any('Medir altura' in m.value for m in at.markdown))
        self.m[2].assert_not_called()

    def test_cierre_no_envia_tarea_pendiente(self):
        at=self.at.run()
        next(x for x in at.selectbox if x.label=='Estado del seguimiento').set_value('Cerrado').run()
        # Detener el guardado con error controlado permite examinar los datos.
        from services.deportistas import ConflictoError
        self.m[2].side_effect=ConflictoError('Otro editor ha modificado el seguimiento.')
        next(x for x in at.button if x.label=='Guardar seguimiento').click().run()
        self.assertEqual(len(at.exception),0)
        enviados=self.m[2].call_args.args[1]
        self.assertIsNone(enviados['fecha_revision']);self.assertIsNone(enviados['proxima_accion'])
        self.assertTrue(any('Otro editor' in e.value for e in at.error))

    def test_cola_completar_muestra_motivos_y_no_crea_planes(self):
        at=self.at.run()
        at.radio(key='plan_bandeja').set_value('Completar datos').run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(self.m[6].call_args.kwargs['objetivo'],'Completar perfiles')
        self.assertTrue(any('Completar nacimiento' in c.value for c in at.caption))
        self.m[2].assert_not_called()

    def test_filtros_de_agenda_llegan_a_la_consulta(self):
        at=self.at.run()
        at.selectbox(key='plan_filtro_responsable').set_value('T1')
        at.checkbox(key='plan_filtro_vencidas').check().run()
        self.assertEqual(self.m[0].call_args.kwargs['responsable'],'T1')
        self.assertTrue(self.m[0].call_args.kwargs['solo_vencidas'])

    def test_bandeja_progresion_filtra_y_explica_sin_escribir(self):
        self.m[6].return_value=[dict(PERSONA,participaciones=4,top10_nacionales=0,
            mejora_puestos=16,media_anterior=35,media_reciente=19,clase_tendencia='420',
            nivel_tendencia='Nacional',rol_tendencia='Patron',fecha_nacimiento_simulada=True)]
        at=self.at.run()
        at.radio(key='plan_bandeja').set_value('Progresión').run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(self.m[6].call_args.kwargs['objetivo'],'Mejora de puestos')
        self.assertEqual(self.m[6].call_args.kwargs['orden'],'Mejora de puestos')
        self.assertTrue(any('35 → 19' in c.value for c in at.caption))
        self.assertTrue(any('Nacimiento simulado' in c.value for c in at.caption))
        self.m[2].assert_not_called()
