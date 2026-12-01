"""Comprobación previa de lectura, aislamiento por barco y reanudación real."""
from datetime import date
import unittest
from unittest.mock import patch

from sqlalchemy import event, text
from sqlalchemy.exc import OperationalError
from services import revision_lotes as s, resultados_importados as resultados, importaciones as base
from services.deportistas import ValidacionError, ConflictoError
import test_revision_rapida as fixtures


class RevisionContinua(unittest.TestCase):
    def setUp(self):
        self.h = fixtures.RevisionRapida()
        self.h.setUp()
        self.addCleanup(self.h.doCleanups)
        self.engine = self.h.engine
        # SQLite necesita BEGIN explícito para que RELEASE SAVEPOINT nunca
        # confirme la transacción exterior por su cuenta.
        with self.engine.connect() as c:
            c.connection.driver_connection.isolation_level = None
        event.listen(self.engine, 'begin', lambda c: c.exec_driver_sql('BEGIN'))

    def comprobar(self):
        return s.prevalidar_plan(self.engine,self.h.ident,self.h.plan['version'],'.75',self.h.meta)

    def test_carga_inicial_sin_identidades_existentes_no_consulta_unidades(self):
        with self.engine.begin() as c:c.exec_driver_sql('DELETE FROM deportista')
        self.h.crear(tripulantes=1,nombres=('Ana Pérez',))
        consultas=[]
        event.listen(self.engine,'before_cursor_execute',lambda c,cu,q,p,ctx,m:consultas.append(q))
        plan=self.comprobar()
        self.assertEqual(len(plan['preparadas']),1)
        self.assertFalse(any('FROM public.unidad_competitiva u' in q or 'FROM unidad_competitiva u' in q for q in consultas))
        self.assertEqual(self.h.guardar()['creados'],1)
        self.assertEqual(self.h.db.contar('participa_en'),1)

    def contar_memoria(self):
        with self.engine.connect() as c:
            return c.execute(text('SELECT COUNT(*) FROM variante_nombre_deportista')).scalar_one()

    def test_prevalidacion_solo_lee_y_no_crea_fichas_unidades_ni_regata(self):
        self.h.crear()
        consultas=[]
        def observar(c,cu,q,p,ctx,m):consultas.append(q.strip().split()[0].upper())
        event.listen(self.engine,'before_cursor_execute',observar)
        plan=self.comprobar()
        self.assertEqual(len(plan['preparadas']),1)
        self.assertFalse(set(consultas)&{'INSERT','UPDATE','DELETE','SAVEPOINT'})
        self.assertEqual(self.h.db.contar('deportista'),2)
        self.assertEqual(self.h.db.contar('unidad_competitiva'),0)
        self.assertEqual(self.contar_memoria(),0)

    def test_edad_incompatible_aparece_antes_del_guardado(self):
        self.h.crear(tripulantes=1,nombres=('Ana Pérez',),segunda=True)
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE deportista SET fecha_nacimiento='2000-01-01' WHERE dni='D1'")
        self.h.actualizar()
        plan=self.comprobar()
        self.assertEqual(len(plan['preparadas']),1)
        self.assertIn('Ana Pérez',plan['pendientes'][0]['motivo'])
        self.assertIn('edad',plan['pendientes'][0]['motivo'])
        salida=self.h.guardar()
        self.assertEqual(salida['resultados_incorporados'],1)
        self.assertEqual(len(salida['incidencias']),1)

    def test_etapa_cerrada_incompatible_se_detecta_sin_modificarla(self):
        self.h.crear(tripulantes=1,nombres=('Ana Pérez',))
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO unidad_competitiva(fecha_inicio,fecha_fin,id_clase) VALUES ('2026-10-03','2026-10-03',1)")
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D1',1,'Patron')")
        plan=self.comprobar()
        self.assertFalse(plan['preparadas'])
        self.assertIn('cerrada',plan['pendientes'][0]['motivo'])
        self.assertIn('Ana Pérez',plan['pendientes'][0]['motivo'])
        with self.engine.connect() as c:
            self.assertEqual(c.exec_driver_sql('SELECT fecha_fin FROM unidad_competitiva').scalar_one(),'2026-10-03')

    def test_conflicto_de_evento_es_global_y_no_crea_otro_evento(self):
        self.h.crear()
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO competicion(nombre,fecha_inicio,fecha_fin,localidad,nivel,id_clase) VALUES ('Regata guiada','2026-10-03','2026-10-04','Otra ciudad','Nacional',2)")
        plan=self.comprobar()
        self.assertIn('otros datos',plan['error_regata'])
        with self.assertRaises(ConflictoError):self.h.guardar()
        self.assertEqual(self.h.db.contar('participa_en'),0)

    def test_un_fallo_no_bloquea_otro_barco_y_reintento_no_duplica(self):
        self.h.crear(tripulantes=1,nombres=('Ana Pérez',),segunda=True)
        with self.engine.begin() as c:
            c.exec_driver_sql("CREATE TRIGGER fallo_barco BEFORE INSERT ON participa_en WHEN NEW.posicion_general=2 BEGIN SELECT RAISE(ABORT,'fallo'); END")
        salida=self.h.guardar()
        self.assertEqual((salida['resultados_incorporados'],salida['vinculados'],salida['creados']),(1,1,0))
        self.assertEqual(salida['incidencias'][0]['puesto'],2)
        self.assertIn('Zacarías',salida['incidencias'][0]['nombres'])
        self.assertEqual(self.h.db.contar('deportista'),2)
        self.assertEqual(self.h.db.contar('unidad_competitiva'),1)
        self.assertEqual(self.contar_memoria(),1)
        actual=base.obtener_borrador(self.engine,self.h.ident)
        self.assertEqual(actual['importacion']['estado'],'parcialmente_importada')
        self.assertIsNone(actual['participantes'][1]['dni_deportista_confirmado'])
        with self.engine.begin() as c:c.exec_driver_sql('DROP TRIGGER fallo_barco')
        self.h.actualizar()
        self.assertEqual(len(self.comprobar()['preparadas']),1)
        self.assertEqual(self.h.guardar()['resultados_incorporados'],1)
        self.assertEqual(self.h.db.contar('deportista'),3)
        self.assertEqual(self.h.db.contar('participa_en'),2)
        self.assertEqual(self.h.db.contar('unidad_competitiva'),2)
        self.assertEqual(base.obtener_borrador(self.engine,self.h.ident)['importacion']['estado'],'completada')

    def test_fallo_primero_permite_guardar_segundo(self):
        self.h.crear(tripulantes=1,nombres=('Ana Pérez',),segunda=True)
        with self.engine.begin() as c:
            c.exec_driver_sql("CREATE TRIGGER fallo_barco BEFORE INSERT ON participa_en WHEN NEW.posicion_general=1 BEGIN SELECT RAISE(ABORT,'fallo'); END")
        salida=self.h.guardar()
        self.assertEqual((salida['vinculados'],salida['creados'],salida['resultados_incorporados']),(0,1,1))
        actual=base.obtener_borrador(self.engine,self.h.ident)
        self.assertIsNone(actual['participantes'][0]['dni_deportista_confirmado'])
        self.assertEqual(self.h.db.contar('unidad_competitiva'),1)
        self.assertEqual(self.contar_memoria(),1)

    def test_fallo_de_conexion_no_se_oculta_como_conflicto_de_un_barco(self):
        self.h.crear(tripulantes=1,nombres=('Ana Pérez',),segunda=True)
        incorporar=resultados.incorporar_en_conexion
        def fallo(c,ident,filas,*args):
            if len(filas)>1:raise ValidacionError('Aislar equipos')
            if filas==[self.h.contenido['filas'][1]['id_fila']]:
                raise OperationalError('SELECT',{},Exception('sin conexión'))
            return incorporar(c,ident,filas,*args)
        with patch.object(resultados,'incorporar_en_conexion',side_effect=fallo):
            with self.assertRaises(OperationalError):self.h.guardar()
        self.assertEqual(self.h.db.contar('participa_en'),0)
        self.assertEqual(self.h.db.contar('deportista'),2)
        self.assertEqual(self.contar_memoria(),0)

    def test_vista_previa_obsoleta_no_autoriza_otras_propuestas(self):
        self.h.crear()
        with self.engine.begin() as c:c.exec_driver_sql("UPDATE deportista SET apellidos='Pérez García' WHERE dni='D1'")
        with self.assertRaisesRegex(ConflictoError,'propuestas'):self.comprobar()
