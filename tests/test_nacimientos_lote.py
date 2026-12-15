from datetime import date,timedelta
import unittest
from unittest.mock import patch
from sqlalchemy import event,text
from services import nacimientos as s
from services.deportistas import ValidacionError,ConflictoError
import test_importaciones as fixtures


class NacimientosLote(unittest.TestCase):
    def setUp(self):
        self.db=fixtures.PersistenciaImportaciones();self.db.setUp();self.addCleanup(self.db.doCleanups)
        self.engine=self.db.engine
        event.listen(self.engine,'before_cursor_execute',lambda c,cu,q,p,ctx,m:(q.replace(' FOR UPDATE',''),p),retval=True)

    def leer(self):
        with self.engine.connect() as c:
            return {r['dni']:dict(r) for r in c.execute(text('SELECT * FROM deportista')).mappings()}

    def cambios(self):return [dict(dni='D1',nacimiento=date(2010,1,2)),dict(dni='D2',nacimiento=date(2012,3,4))]

    def test_solo_actualiza_fechas_y_no_modifica_historial_ni_campos_personales(self):
        antes=self.leer();resultado=s.guardar_lote(self.engine,self.cambios())
        self.assertEqual(resultado,dict(actualizadas=2,cerradas=[],incidencias=[]))
        despues=self.leer()
        for cambio in self.cambios():
            esperado={**antes[cambio['dni']],'fecha_nacimiento':cambio['nacimiento'].isoformat()}
            self.assertEqual(despues[cambio['dni']],esperado)

    def test_cambio_concurrente_o_ficha_eliminada_impide_todo_el_lote(self):
        with self.engine.begin() as c:c.exec_driver_sql("UPDATE deportista SET fecha_nacimiento='2011-01-01' WHERE dni='D2'")
        with self.assertRaisesRegex(ConflictoError,'Luis Lago'):s.guardar_lote(self.engine,self.cambios())
        self.assertIsNone(self.leer()['D1']['fecha_nacimiento'])
        with self.assertRaises(ConflictoError):s.guardar_lote(self.engine,[self.cambios()[0],dict(dni='NO-EXISTE',nacimiento=date(2011,1,1))])
        self.assertIsNone(self.leer()['D1']['fecha_nacimiento'])

    def test_no_admite_fechas_inventadas_invalidas_o_fichas_repetidas(self):
        for fecha in (None,'2010-01-01',date.today()+timedelta(days=1),date(1899,1,1)):
            with self.subTest(fecha=fecha),self.assertRaises(ValidacionError):
                s.guardar_lote(self.engine,[self.cambios()[0],dict(dni='D2',nacimiento=fecha)])
        with self.assertRaises(ValidacionError):s.guardar_lote(self.engine,[self.cambios()[0]]*2)
        self.assertIsNone(self.leer()['D1']['fecha_nacimiento'])

    def test_cierra_optimist_al_limite_y_conserva_cierres_manuales(self):
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO unidad_competitiva(id_unidad,id_clase,fecha_inicio,fecha_fin) VALUES (1,1,'2020-01-01',NULL),(2,1,'2020-01-01','2024-01-01')")
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D1',1,'Patron'),('D2',2,'Patron')")
        resultado=s.guardar_lote(self.engine,self.cambios())
        self.assertEqual(resultado['cerradas'],[1])
        with self.engine.connect() as c:
            self.assertEqual(list(c.exec_driver_sql('SELECT fecha_fin FROM unidad_competitiva ORDER BY id_unidad').scalars()),['2025-12-31','2024-01-01'])

    def test_resultado_fuera_de_edad_se_conserva_y_deja_aviso(self):
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO unidad_competitiva(id_unidad,id_clase,fecha_inicio) VALUES (1,1,'2020-01-01')")
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D1',1,'Patron')")
            c.exec_driver_sql('INSERT INTO participa_en(id_unidad,id_competicion,posicion_general,puntos) VALUES (1,1,1,1)')
        resultado=s.guardar_lote(self.engine,self.cambios())
        self.assertEqual(resultado['cerradas'],[])
        self.assertTrue(resultado['incidencias'])
        with self.engine.connect() as c:
            self.assertIsNone(c.exec_driver_sql('SELECT fecha_fin FROM unidad_competitiva').scalar_one())
            self.assertEqual(c.exec_driver_sql('SELECT COUNT(*) FROM participa_en').scalar_one(),1)

    def test_nacimiento_posterior_a_primera_regata_rechaza_todo(self):
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE competicion SET fecha_inicio='2009-01-01',fecha_fin='2009-01-02' WHERE id_competicion=1")
            c.exec_driver_sql("INSERT INTO unidad_competitiva(id_unidad,id_clase,fecha_inicio) VALUES (1,1,'2008-01-01')")
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D1',1,'Patron')")
            c.exec_driver_sql('INSERT INTO participa_en(id_unidad,id_competicion,posicion_general,puntos) VALUES (1,1,1,1)')
        with self.assertRaisesRegex(ValidacionError,'Ana Pérez.*01/01/2009'):
            s.guardar_lote(self.engine,self.cambios())
        self.assertTrue(all(r['fecha_nacimiento'] is None for r in self.leer().values()))

    def test_fallo_en_cierre_revierte_tambien_las_fechas(self):
        with patch.object(s.edad_clases,'cerrar_en_conexion',side_effect=ConflictoError('Cambió la unidad')):
            with self.assertRaises(ConflictoError):s.guardar_lote(self.engine,self.cambios())
        self.assertTrue(all(r['fecha_nacimiento'] is None for r in self.leer().values()))
