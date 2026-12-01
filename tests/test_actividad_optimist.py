"""Evidencia temporal y cierres por lotes sin conexiones a bases reales."""
from datetime import date,timedelta
import unittest
from sqlalchemy import event,text

import test_importaciones as fixtures
from services import actividad_optimist as s

FECHA=date(2026,11,29)


class ActividadOptimist(unittest.TestCase):
    def setUp(self):
        self.db=fixtures.PersistenciaImportaciones()
        self.db.setUp()
        self.addCleanup(self.db.doCleanups)
        self.engine=self.db.engine
        @event.listens_for(self.engine,'before_cursor_execute',retval=True)
        def adaptar(c,cur,sql,params,ctx,many):
            return sql.replace(' FOR UPDATE',''),params
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO clase(id_clase,nombre,numero_tripulantes,es_olimpica) VALUES (3,'ILCA 4',1,0)")
            c.exec_driver_sql("UPDATE deportista SET fecha_nacimiento='2012-02-01' WHERE dni='D1'")
            for ident,dni,clase in [(1,'D1',1),(2,'D1',3),(3,'D2',1)]:
                c.execute(text("INSERT INTO unidad_competitiva(id_unidad,fecha_inicio,id_clase) VALUES (:id,'2024-01-01',:clase)"),{'id':ident,'clase':clase})
                c.execute(text("INSERT INTO forma_parte VALUES (:dni,:id,'Patron')"),{'id':ident,'dni':dni})
        self.regata(10,1,1,'2025-05-01','2025-05-03')
        self.regata(11,2,3,'2025-09-01','2025-09-02')
        self.regata(12,3,1,'2026-10-01','2026-10-02')

    def regata(self,ident,unidad,clase,inicio,fin):
        with self.engine.begin() as c:
            c.execute(text('''INSERT INTO competicion(id_competicion,nombre,fecha_inicio,fecha_fin,nivel,id_clase)
                VALUES (:id,:nombre,:inicio,:fin,'Nacional',:clase)'''),
                dict(id=ident,nombre='Regata '+str(ident),inicio=inicio,fin=fin,clase=clase))
            c.execute(text('INSERT INTO participa_en(id_unidad,id_competicion,posicion_general,puntos) VALUES (:u,:c,1,10)'),{'u':unidad,'c':ident})

    def revisar(self):return s.revisar(self.engine,FECHA)

    def decision(self,unidad,fecha):
        u=next(u for u in self.revisar() if u['id_unidad']==unidad)
        return dict(id_unidad=unidad,fecha_fin=fecha,version=u['version'])

    def test_indicios_no_cierran_y_distinguen_nacimiento_pendiente(self):
        antes=self.db.contar('participa_en')
        filas={u['id_unidad']:u for u in self.revisar()}
        self.assertTrue(filas[1]['posible_transicion'])
        self.assertEqual(filas[1]['clases_posteriores'],['ILCA 4'])
        self.assertEqual(filas[1]['primera_posterior'],date(2025,9,1))
        self.assertTrue(filas[1]['sin_actividad_reciente'])
        self.assertIn('Nacimiento pendiente',filas[3]['motivos'])
        self.assertFalse(filas[3]['posible_transicion'])
        with self.engine.connect() as c:
            self.assertEqual(c.execute(text('SELECT COUNT(*) FROM unidad_competitiva WHERE fecha_fin IS NULL')).scalar_one(),3)
        self.assertEqual(self.db.contar('participa_en'),antes)

    def test_regreso_a_optimist_descarta_transicion_y_recencia(self):
        self.regata(13,1,1,'2026-11-01','2026-11-02')
        u=next(u for u in self.revisar() if u['id_unidad']==1)
        self.assertFalse(u['posible_transicion'])
        self.assertFalse(u['sin_actividad_reciente'])
        self.assertEqual(u['motivos'],['Actividad reciente en Optimist'])

    def test_no_infiere_transicion_de_unidad_sin_resultados(self):
        with self.engine.begin() as c:c.exec_driver_sql('DELETE FROM participa_en WHERE id_unidad=2')
        self.assertFalse(next(u for u in self.revisar() if u['id_unidad']==1)['posible_transicion'])

    def test_meses_configurables_y_limite_edad_segun_criterio_del_proyecto(self):
        filas=s.revisar(self.engine,FECHA,24)
        self.assertFalse(next(u for u in filas if u['id_unidad']==1)['sin_actividad_reciente'])
        with self.engine.begin() as c:c.exec_driver_sql("UPDATE deportista SET fecha_nacimiento='2010-02-01' WHERE dni='D1'")
        self.assertIn('Fuera del límite de edad',next(u for u in self.revisar() if u['id_unidad']==1)['motivos'])

    def test_dos_consultas_independientemente_del_numero_de_unidades(self):
        sql=[]
        def contar(c,cur,sentencia,params,ctx,many):sql.append(sentencia)
        event.listen(self.engine,'before_cursor_execute',contar)
        self.addCleanup(lambda:event.remove(self.engine,'before_cursor_execute',contar))
        self.revisar()
        self.assertEqual(len(sql),2)

    def test_cierre_por_lotes_conserva_resultados_y_otras_clases(self):
        decisiones=[self.decision(1,date(2025,6,1)),self.decision(3,date(2026,11,1))]
        total=s.cerrar_seleccionadas(self.engine,decisiones,confirmar=True)
        self.assertEqual(total,2)
        self.assertEqual(self.db.contar('participa_en'),3)
        with self.engine.connect() as c:
            self.assertIsNone(c.execute(text('SELECT fecha_fin FROM unidad_competitiva WHERE id_unidad=2')).scalar_one())
        self.assertEqual(self.revisar(),[])

    def test_error_en_segunda_unidad_no_cierra_ninguna(self):
        decisiones=[self.decision(1,date(2025,6,1)),self.decision(3,date(2025,1,1))]
        with self.assertRaisesRegex(s.ValidacionError,'Luis Lago.*unidad 3'):
            s.cerrar_seleccionadas(self.engine,decisiones,confirmar=True)
        self.assertEqual(len(self.revisar()),2)

    def test_resultado_nuevo_o_ficha_editada_invalida_la_revision(self):
        decision=self.decision(1,date(2026,11,1))
        self.regata(13,1,1,'2026-11-01','2026-11-02')
        with self.assertRaisesRegex(s.ConflictoError,'Ana Pérez.*actualiza|Ana Pérez.*Actualiza'):
            s.cerrar_seleccionadas(self.engine,[decision],confirmar=True)
        self.assertEqual(len(self.revisar()),2)

    def test_miembros_anomalos_y_repetir_cierre_rechazados(self):
        decision=self.decision(1,date(2025,6,1))
        s.cerrar_seleccionadas(self.engine,[decision],confirmar=True)
        with self.assertRaises(s.ConflictoError):s.cerrar_seleccionadas(self.engine,[decision],confirmar=True)
        with self.engine.begin() as c:c.exec_driver_sql("UPDATE forma_parte SET rol='Tripulante' WHERE id_unidad=3")
        u=next(u for u in self.revisar() if u['id_unidad']==3)
        self.assertFalse(u['permite_cierre'])
        with self.assertRaises(s.ConflictoError):
            s.cerrar_seleccionadas(self.engine,[dict(id_unidad=3,fecha_fin=date(2026,11,1),version=u['version'])],confirmar=True)

    def test_fechas_invalidas_unidades_repetidas_y_confirmacion(self):
        decision=self.decision(1,date(2025,6,1))
        for decisiones,confirmar in [([decision],False),([decision,decision],True),([],True),
                ([{**decision,'fecha_fin':None}],True),([{**decision,'fecha_fin':date.today()+timedelta(days=1)}],True)]:
            with self.subTest(decisiones=decisiones),self.assertRaises(s.ValidacionError):
                s.cerrar_seleccionadas(self.engine,decisiones,confirmar=confirmar)
        for meses in [True,0,61]:
            with self.assertRaises(s.ValidacionError):s.revisar(self.engine,FECHA,meses)
