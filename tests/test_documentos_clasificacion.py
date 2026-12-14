"""El documento conserva propuestas; la competición conserva datos confirmados."""
from datetime import date
import json
import unittest
from sqlalchemy import inspect,text
from database import importaciones as datos
import test_importaciones as fixtures


class ResponsabilidadesDocumento(unittest.TestCase):
    def setUp(self):
        self.db=fixtures.PersistenciaImportaciones();self.db.setUp()
        self.addCleanup(self.db.doCleanups)
        self.engine=self.db.engine

    def test_tablas_y_columnas_canonicas(self):
        inspector=inspect(self.engine)
        self.assertIn('documento_clasificacion',inspector.get_table_names())
        self.assertIn('fila_clasificacion',inspector.get_table_names())
        self.assertNotIn('importacion_clasificacion',inspector.get_table_names())
        columnas={c['name'] for c in inspector.get_columns('documento_clasificacion')}
        self.assertIn('datos_regata_propuestos',columnas)
        self.assertFalse(columnas.intersection(datos._PROPUESTA))

    def test_borrador_guarda_propuesta_y_devuelve_fechas_tipadas(self):
        ident=self.db.crear(campos={**self.db.campos,'nombre_competicion_propuesto':'Ensayo',
            'fecha_inicio_propuesta':date(2026,1,1),'fecha_fin_propuesta':date(2026,1,2)})
        with self.engine.connect() as c:
            fisico=json.loads(c.execute(text('SELECT datos_regata_propuestos FROM documento_clasificacion WHERE id_importacion=:id'),dict(id=ident)).scalar_one())
            logico=datos.obtener_importacion(c,ident)
        self.assertEqual(fisico['fecha_inicio_propuesta'],'2026-01-01')
        self.assertEqual(logico['fecha_inicio_propuesta'],date(2026,1,1))
        self.assertEqual(logico['nombre_competicion_propuesto'],'Ensayo')

    def test_confirmado_consulta_competicion_y_no_duplica_propuesta(self):
        ident=self.db.crear(campos={**self.db.campos,'nombre_competicion_propuesto':'Ensayo',
            'fecha_inicio_propuesta':date(2026,1,1),'fecha_fin_propuesta':date(2026,1,2)})
        with self.engine.begin() as c:
            datos.guardar_datos_regata(c,ident,dict(nombre='Regata',fecha_inicio=date(2026,10,1),
                fecha_fin=date(2026,10,2),localidad=None,tipo_clasificacion='definitiva'),competicion=1)
            self.assertEqual(c.execute(text('SELECT datos_regata_propuestos FROM documento_clasificacion WHERE id_importacion=:id'),dict(id=ident)).scalar_one(),'{}')
            c.execute(text("UPDATE competicion SET nombre='Nombre confirmado' WHERE id_competicion=1"))
            logico=datos.obtener_importacion(c,ident)
        self.assertEqual(logico['nombre_competicion_propuesto'],'Nombre confirmado')
        self.assertEqual(logico['fecha_inicio_propuesta'],date(2026,10,1))
