from datetime import date
import unittest
from unittest.mock import patch
from services import planes_seguimiento as s
from services.deportistas import ValidacionError,ConflictoError
import test_importaciones as fixtures

HOY=date(2026,12,22)
def campos(**cambios):
    return dict(dict(dni_deportista='D1',responsable='T1',estado='En observación',prioridad='Normal',motivo='Top 10 nacional',proxima_accion='Medir altura',fecha_revision=HOY),**cambios)


class Planes(unittest.TestCase):
    def setUp(self):
        self.db=fixtures.PersistenciaImportaciones();self.db.setUp();self.addCleanup(self.db.doCleanups)
        self.engine=self.db.engine
        with self.engine.begin() as c:c.exec_driver_sql("INSERT INTO tecnico(dni,nombre,apellidos) VALUES ('T1','Tecnico','Prueba')")

    def guardar(self,version=0,**cambios):return s.guardar(self.engine,campos(**cambios),version,'editor_prueba')

    def test_crea_edita_y_conserva_decisiones(self):
        self.assertEqual(self.guardar(),1)
        self.assertEqual(self.guardar(1,estado='Contactar',proxima_accion='Llamar al club'),2)
        hist=s.historial(self.engine,'D1')
        self.assertEqual([r['version'] for r in hist],[2,1])
        self.assertEqual(hist[1]['proxima_accion'],'Medir altura')
        self.assertEqual(hist[0]['actualizado_por'],'editor_prueba')
        self.assertEqual(hist[0]['nombre_responsable'],'Tecnico Prueba')

    def test_guardado_repetido_no_duplica_y_conflicto_no_pisa(self):
        self.guardar()
        self.assertEqual(self.guardar(1),1)
        with self.assertRaises(ConflictoError):self.guardar(0,proxima_accion='Otra decisión')
        self.assertEqual(len(s.historial(self.engine,'D1')),1)

    def test_cierre_y_reapertura_agenda_no_rescata_versiones_anteriores(self):
        self.guardar()
        self.guardar(1,estado='Cerrado',proxima_accion=None,fecha_revision=None)
        self.assertEqual(s.listar(self.engine,hoy=HOY),[])
        cerrado=s.listar(self.engine,hoy=HOY,estado='Cerrado')[0]
        self.assertEqual(cerrado['version'],2)
        self.guardar(2,estado='Contactar')
        self.assertEqual(s.listar(self.engine,hoy=HOY)[0]['version'],3)

    def test_filtros_antes_del_limite_vencimiento_y_sin_asignar(self):
        self.guardar(fecha_revision=date(2026,1,1),prioridad='Baja')
        self.guardar(dni_deportista='D2',responsable=None,prioridad='Alta')
        self.assertEqual(s.listar(self.engine,hoy=HOY,limite=1)[0]['dni_deportista'],'D1')
        self.assertEqual(s.listar(self.engine,hoy=HOY,responsable='',limite=1)[0]['dni_deportista'],'D2')
        self.assertEqual([r['dni_deportista'] for r in s.listar(self.engine,hoy=HOY,solo_vencidas=True)],['D1'])
        self.assertEqual(len(s.listar(self.engine,hoy=HOY,documentos=['D1'])),1)

    def test_fks_y_validacion_no_dejan_historial_parcial(self):
        for cambios in [dict(dni_deportista='NO'),dict(responsable='NO'),dict(motivo=' '),dict(proxima_accion=''),dict(fecha_revision=None),dict(estado='Otro'),dict(estado='Cerrado')]:
            with self.subTest(cambios=cambios),self.assertRaises(ValidacionError):self.guardar(**cambios)
        self.assertEqual(s.historial(self.engine,'D1'),[])

    def test_permiso_comprobado_antes_de_abrir_motor(self):
        from app import acceso
        with patch.object(acceso,'identidad',return_value=dict(usuario='lector',rol='consulta')),patch('database.database.crear_engine') as motor:
            with self.assertRaises(ValidacionError):s.guardar_en_proveedor('supabase',campos(),0)
            motor.assert_not_called()
