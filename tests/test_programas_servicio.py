from datetime import date
import unittest
from sqlalchemy import event, text
from services import programas as s
import test_importaciones as fixtures


class GestionProgramas(unittest.TestCase):
    def setUp(self):
        self.db = fixtures.PersistenciaImportaciones()
        self.db.setUp()
        self.addCleanup(self.db.doCleanups)
        self.engine = self.db.engine
        @event.listens_for(self.engine, 'before_cursor_execute', retval=True)
        def adaptar(c, cursor, sql, params, ctx, many):
            return sql.replace(' FOR UPDATE', '').replace(' FOR KEY SHARE', ''), params
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO tecnico(dni,nombre,apellidos) VALUES ('T1','Técnico','Uno'),('T2','Técnico','Dos')")
        self.campos = dict(nombre='Plan 420', federacion_id=1, clase_id=2, tecnico_id='T1', nivel='N3',
            fecha_inicio=date(2026,1,1), fecha_fin=None, descripcion='Objetivos iniciales')

    def crear(self):
        return s.guardar_programa(self.engine, self.campos)

    def ficha(self):
        return s.listar_programas(self.engine)[0]

    def persona(self, **cambios):
        return dict(deportista_id='D1', fecha_inicio=date(2026,2,1), fecha_fin=None, motivo_salida=None, **cambios)

    def test_crear_editar_responsable_y_descripcion(self):
        ident = self.crear()
        original = self.ficha()
        self.assertEqual(original['programa_id'], ident)
        s.guardar_programa(self.engine, {**self.campos, 'tecnico_id':'T2', 'descripcion':'Nueva descripción'}, original)
        self.assertEqual((self.ficha()['tecnico_id'],self.ficha()['descripcion']), ('T2','Nueva descripción'))

    def test_vacio_invalido_y_duplicado(self):
        for campo, valor in [('nombre',' '),('nivel',''),('tecnico_id',None),('federacion_id',None),('fecha_fin',date(2025,1,1))]:
            with self.subTest(campo=campo), self.assertRaises(s.ValidacionError):
                s.guardar_programa(self.engine, {**self.campos,campo:valor})
        self.crear()
        with self.assertRaises(s.ConflictoError):self.crear()
        self.assertEqual(len(s.listar_programas(self.engine)),1)

    def test_edicion_concurrente_no_sobrescribe(self):
        self.crear(); original=self.ficha()
        s.guardar_programa(self.engine,{**self.campos,'nombre':'Nombre actualizado'},original)
        with self.assertRaises(s.ConflictoError):s.guardar_programa(self.engine,self.campos,original)
        self.assertEqual(self.ficha()['nombre'],'Nombre actualizado')

    def test_anadir_no_duplica_y_admite_otro_programa(self):
        p=self.crear(); campos=self.persona()
        s.guardar_pertenencia(self.engine,p,campos)
        with self.assertRaises(s.ConflictoError):s.guardar_pertenencia(self.engine,p,campos)
        otro=s.guardar_programa(self.engine,{**self.campos,'nombre':'Otro programa'})
        s.guardar_pertenencia(self.engine,otro,campos)
        self.assertEqual(len(s.listar_miembros(self.engine,p)),1)

    def test_fecha_incorporacion_respeta_programa_y_nacimiento(self):
        p=self.crear()
        with self.assertRaises(s.ValidacionError):s.guardar_pertenencia(self.engine,p,{**self.persona(),'fecha_inicio':date(2025,1,1)})
        with self.engine.begin() as c:c.exec_driver_sql("UPDATE deportista SET fecha_nacimiento='2026-03-01' WHERE dni='D1'")
        with self.assertRaises(s.ValidacionError):s.guardar_pertenencia(self.engine,p,self.persona())
        self.assertEqual(s.listar_miembros(self.engine,p),[])

    def test_cierre_explicito_programa_y_pertenencias_atomico(self):
        p=self.crear();s.guardar_pertenencia(self.engine,p,self.persona());original=self.ficha()
        campos={**self.campos,'fecha_fin':date(2026,12,31)}
        with self.assertRaises(s.ValidacionError):s.guardar_programa(self.engine,campos,original)
        self.assertIsNone(self.ficha()['fecha_fin'])
        s.guardar_programa(self.engine,campos,original,cerrar_pertenencias=True)
        self.assertEqual(s.listar_miembros(self.engine,p)[0]['fecha_fin'],date(2026,12,31))

    def test_cierre_incompatible_identifica_persona_y_no_guarda(self):
        p=self.crear();s.guardar_pertenencia(self.engine,p,{**self.persona(),'fecha_inicio':date(2026,11,1)})
        with self.assertRaisesRegex(s.ValidacionError,'Ana Pérez'):
            s.guardar_programa(self.engine,{**self.campos,'fecha_fin':date(2026,10,31)},self.ficha(),cerrar_pertenencias=True)
        self.assertIsNone(s.listar_miembros(self.engine,p)[0]['fecha_fin'])

    def test_cerrar_periodo_reincorporar_y_conflicto(self):
        p=self.crear();s.guardar_pertenencia(self.engine,p,self.persona());periodo=s.listar_miembros(self.engine,p)[0]
        s.guardar_pertenencia(self.engine,p,{**self.persona(),'fecha_fin':date(2026,6,30),'motivo_salida':'Cambio'},periodo)
        with self.assertRaises(s.ConflictoError):s.guardar_pertenencia(self.engine,p,self.persona(),periodo)
        s.guardar_pertenencia(self.engine,p,{**self.persona(),'fecha_inicio':date(2026,7,1)})
        self.assertEqual(len(s.listar_miembros(self.engine,p)),2)

    def test_programa_cerrado_y_limite_motivo(self):
        p=s.guardar_programa(self.engine,{**self.campos,'fecha_fin':date(2026,6,30)})
        with self.assertRaises(s.ValidacionError):s.guardar_pertenencia(self.engine,p,self.persona())
        with self.assertRaises(s.ValidacionError):s.guardar_pertenencia(self.engine,p,{**self.persona(),'fecha_fin':date(2026,7,1)})
        with self.assertRaises(s.ValidacionError):s.guardar_pertenencia(self.engine,p,{**self.persona(),'motivo_salida':'x'*251})
        s.guardar_pertenencia(self.engine,p,{**self.persona(),'fecha_fin':date(2026,6,30)})
