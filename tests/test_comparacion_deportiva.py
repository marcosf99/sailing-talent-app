from datetime import date
import unittest
from unittest.mock import patch
from sqlalchemy import event
from services import comparacion_deportiva as s
from services.deportistas import ValidacionError,ConflictoError
import test_importaciones as fixtures

FECHA=date(2026,12,22)
def fila(dni='D1',**cambios):
    return dict(dict(dni=dni,nombre='Ana',apellidos='Perez',fecha_nacimiento=date(2009,1,1),simulada=False,
        id_competicion=1,competicion='Campeonato',fecha_inicio=date(2026,5,1),clase='420',nivel='Nacional',rol='Patron',
        puesto=15,participantes_flota=150,fuente_flota='General oficial, página 3',primera_clase=date(2023,1,1)),**cambios)


class Comparacion(unittest.TestCase):
    def test_internacionales_nunca_se_normalizan(self):
        for flota in [10,100,1000,None]:
            self.assertEqual(s.relativa('Internacional',5,flota,'Fuente'),(None,'Excluida en internacionales'))
        self.assertIsNone(s.preparar([fila(nivel='Internacional')],FECHA)[0]['relativa'])

    def test_nacionales_y_autonomicos_flota_valida_y_no_inferida(self):
        for nivel in ['Nacional','Autonomico']:
            self.assertEqual(s.relativa(nivel,1,150,'Oficial')[0],0)
            self.assertEqual(s.relativa(nivel,150,150,'Oficial')[0],100)
            self.assertLess(s.relativa(nivel,15,150,'Oficial')[0],s.relativa(nivel,15,20,'Oficial')[0])
        for total,fuente in [(None,None),(150,None),(1,'Fuente'),(10,'Fuente')]:
            self.assertIsNone(s.relativa('Nacional',15,total,fuente)[0])

    def test_deduplicacion_por_rol_y_edad_en_evento_y_experiencia(self):
        filas=[fila(),fila(puesto=18),fila(rol='Tripulante'),fila(id_competicion=2,fecha_inicio=date(2027,1,1))]
        rs=s.preparar(filas,FECHA)
        self.assertEqual(len(rs),2)
        self.assertEqual({r['puesto'] for r in rs},{15})
        self.assertEqual(rs[0]['edad'],17)
        self.assertEqual(rs[0]['cohorte'],(16,False))
        self.assertGreater(rs[0]['anios_desde_primer_registro'],3)

    def test_no_mezcla_edades_simuladas_ni_roles_ni_niveles(self):
        rs=s.preparar([fila(),fila('D2',simulada=True),fila('D3',rol='Tripulante'),fila('D4',nivel='Internacional')],FECHA)
        seleccion=s.seleccionar(rs,clase='420',rol='Patron',nivel='Nacional',cohorte=(16,False))
        self.assertEqual([r['dni'] for r in seleccion],['D1'])
        sin=s.preparar([fila(fecha_nacimiento=None)],FECHA)[0]
        self.assertIsNone(sin['edad']);self.assertEqual(sin['cohorte'],(None,False))

    def test_compartidas_empates_conservados_y_ausencias_no_son_ceros(self):
        ps=[dict(dni=d,nombre=d,apellidos='Prueba') for d in ['D1','D2','D3']]
        rs=s.preparar([fila(),fila('D2')],FECHA)
        compartidas=s.compartidas(rs,ps)
        self.assertEqual(compartidas[0]['D1 Prueba · D1'],15)
        self.assertEqual(compartidas[0]['D2 Prueba · D2'],15)
        resumen=s.resumen(rs,ps)
        self.assertEqual(resumen[2]['Regatas de la selección'],0)
        self.assertIsNone(resumen[2]['Mejor puesto'])


class ConsultaFlota(unittest.TestCase):
    def setUp(self):
        self.db=fixtures.PersistenciaImportaciones();self.db.setUp();self.addCleanup(self.db.doCleanups)
        self.engine=self.db.engine
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO unidad_competitiva(id_unidad,id_clase,fecha_inicio) VALUES (1,1,'2026-01-01')")
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D1',1,'Patron'),('D2',1,'Tripulante')")
            c.exec_driver_sql("INSERT INTO participa_en(id_unidad,id_competicion,posicion_general,puntos) VALUES (1,1,15,50)")

    def test_una_consulta_para_todos_los_perfiles_y_flota_nunca_se_deduce(self):
        sql=[];event.listen(self.engine,'before_cursor_execute',lambda *args:sql.append(args[2]))
        filas=s.cargar(self.engine,['D1','D2'],FECHA)
        self.assertEqual(len(sql),1);self.assertEqual(len(filas),2)
        self.assertTrue(all(r['participantes_flota'] is None for r in filas))
        self.assertEqual(s.cargar(self.engine,['D1'],date(2025,1,1)),[])

    def test_guardar_flota_con_fuente_y_retirar_con_conflicto(self):
        s.guardar_flota(self.engine,1,150,'Clasificación oficial',(None,None))
        filas=s.cargar(self.engine,['D1'],FECHA)
        self.assertEqual(filas[0]['participantes_flota'],150)
        with self.assertRaises(ConflictoError):s.guardar_flota(self.engine,1,100,'Otra',(None,None))
        s.guardar_flota(self.engine,1,None,None,(150,'Clasificación oficial'))
        self.assertIsNone(s.cargar(self.engine,['D1'],FECHA)[0]['participantes_flota'])

    def test_rechaza_totales_imposibles_fuente_ausente_e_internacional(self):
        for total,fuente in [(10,'Fuente'),(150,''),(True,'Fuente')]:
            with self.assertRaises(ValidacionError):s.guardar_flota(self.engine,1,total,fuente,(None,None))
        with self.engine.begin() as c:c.exec_driver_sql("UPDATE competicion SET nivel='Internacional' WHERE id_competicion=1")
        with self.assertRaises(ValidacionError):s.guardar_flota(self.engine,1,100,'Fuente',(None,None))

    def test_permiso_de_edicion_antes_de_crear_motor(self):
        from app import acceso
        with patch.object(acceso,'puede_editar',return_value=False),patch('database.database.crear_engine') as motor:
            with self.assertRaises(ValidacionError):s.guardar_flota_en_proveedor('supabase',1,100,'Fuente',(None,None))
            motor.assert_not_called()
