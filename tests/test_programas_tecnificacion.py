"""Restricciones del esquema nuevo con datos ficticios; no conecta a Supabase."""
import unittest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
import test_importaciones as fixtures


class ProgramasTecnificacion(unittest.TestCase):
    def setUp(self):
        self.db = fixtures.PersistenciaImportaciones()
        self.db.setUp()
        self.addCleanup(self.db.doCleanups)
        with self.db.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO tecnico(dni,nombre,apellidos) VALUES ('T1','Técnico','Prueba')")

    def programa(self, **cambios):
        datos = dict(nombre='Grupo 2032', federacion_id=1, clase_id=2, tecnico_id='T1',
                     nivel='2032', fecha_inicio='2026-01-01', fecha_fin=None)
        datos.update(cambios)
        with self.db.engine.begin() as c:
            return c.execute(text('''INSERT INTO programa_tecnificacion
                (nombre,federacion_id,clase_id,tecnico_id,nivel,fecha_inicio,fecha_fin)
                VALUES (:nombre,:federacion_id,:clase_id,:tecnico_id,:nivel,:fecha_inicio,:fecha_fin)
                RETURNING programa_id'''), datos).scalar_one()

    def pertenencia(self, programa, inicio, fin=None):
        with self.db.engine.begin() as c:
            c.execute(text('''INSERT INTO pertenencia_programa(programa_id,deportista_id,fecha_inicio,fecha_fin)
                VALUES (:programa,'D1',:inicio,:fin)'''), dict(programa=programa, inicio=inicio, fin=fin))

    def test_programa_requiere_federacion_clase_y_tecnico_existentes(self):
        self.assertIsNotNone(self.programa())
        for campo in ('federacion_id', 'clase_id', 'tecnico_id'):
            for valor in (None, 'NOEXISTE' if campo == 'tecnico_id' else 999):
                with self.subTest(campo=campo, valor=valor), self.assertRaises(IntegrityError):
                    self.programa(**{campo: valor})

    def test_fechas_no_invertidas(self):
        with self.assertRaises(IntegrityError):
            self.programa(fecha_fin='2025-12-31')
        p = self.programa()
        with self.assertRaises(IntegrityError):
            self.pertenencia(p, '2026-06-01', '2026-05-01')

    def test_reincorporacion_y_programas_simultaneos(self):
        p = self.programa()
        self.pertenencia(p, '2026-01-01', '2026-06-30')
        self.pertenencia(p, '2026-09-01')
        self.pertenencia(self.programa(), '2026-01-01')
        with self.assertRaises(IntegrityError):
            self.pertenencia(p, '2026-01-01')

    def test_federacion_general_sin_jerarquia(self):
        with self.db.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO federacion(nombre,siglas,ambito) VALUES ('Real Federación Española de Vela','RFEV','Nacional')")
            r = c.execute(text("SELECT ambito,comunidad_autonoma FROM federacion WHERE siglas='RFEV'")).one()
            self.assertEqual(tuple(r), ('Nacional', None))
        with self.assertRaises(IntegrityError), self.db.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO federacion(nombre,ambito) VALUES ('Inválida','Otro')")
