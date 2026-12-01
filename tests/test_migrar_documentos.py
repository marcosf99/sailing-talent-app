"""Traslado recuperable: no cambia referencias antes de verificar la copia."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from sqlalchemy import text

from tools import migrar_documentos as s
from services import importaciones as base, documentos_importacion as documentos
from services.almacenamiento_supabase import ErrorAlmacenamiento
import test_importaciones as fixtures

PDF=b'%PDF-1.4\nEnsayo de traslado'


class MigrarDocumentos(unittest.TestCase):
    def setUp(self):
        self.db=fixtures.PersistenciaImportaciones();self.db.setUp();self.addCleanup(self.db.doCleanups)
        self.temporal=tempfile.TemporaryDirectory();self.addCleanup(self.temporal.cleanup)
        self.carpeta=Path(self.temporal.name)
        self.ruta=documentos.guardar_fuente(PDF,self.carpeta)
        self.huella=base.calcular_huella(PDF)
        self.remota='supabase-storage://clasificaciones/'+self.huella+'.pdf'
        self.ident=self.db.crear(campos={**self.db.campos,'referencia_documento':str(self.ruta),'huella_documento':self.huella})

    def referencia(self):
        return base.obtener_borrador(self.db.engine,self.ident)['importacion']['referencia_documento']

    def test_simulacion_no_necesita_storage_ni_cambia_referencias(self):
        with patch.object(s,'AlmacenSupabase') as almacen:
            salida=s.migrar(self.db.engine,carpeta=self.carpeta)
        almacen.assert_not_called()
        self.assertEqual((salida['comprobados'],salida['actualizados']),(1,0))
        self.assertEqual(self.referencia(),str(self.ruta))

    def test_traslado_y_reintento_conservan_original_y_no_duplican(self):
        with patch.object(s,'AlmacenSupabase') as almacen:
            almacen.return_value.guardar.return_value=self.remota
            salida=s.migrar(self.db.engine,aplicar=True,carpeta=self.carpeta)
            segundo=s.migrar(self.db.engine,aplicar=True,carpeta=self.carpeta)
        self.assertEqual(salida['actualizados'],1)
        self.assertEqual(segundo['remotos'],1)
        almacen.return_value.guardar.assert_called_once_with(PDF)
        self.assertEqual(self.referencia(),self.remota)
        self.assertEqual(self.ruta.read_bytes(),PDF)
        self.assertEqual(self.db.contar('participa_en'),0)

    def test_fallo_storage_no_cambia_referencia_ni_borra_pdf(self):
        with patch.object(s,'AlmacenSupabase') as almacen:
            almacen.return_value.guardar.side_effect=ErrorAlmacenamiento('Storage no disponible')
            salida=s.migrar(self.db.engine,aplicar=True,carpeta=self.carpeta)
        self.assertEqual(salida['actualizados'],0)
        self.assertEqual(len(salida['incidencias']),1)
        self.assertEqual(self.referencia(),str(self.ruta))
        self.assertEqual(self.ruta.read_bytes(),PDF)

    def test_pdf_ausente_o_alterado_no_se_sube(self):
        self.ruta.write_bytes(b'%PDF-1.4\notro documento')
        with patch.object(s,'AlmacenSupabase') as almacen:
            salida=s.migrar(self.db.engine,aplicar=True,carpeta=self.carpeta)
            self.ruta.unlink()
            ausente=s.migrar(self.db.engine,aplicar=True,carpeta=self.carpeta)
        almacen.return_value.guardar.assert_not_called()
        self.assertEqual(len(salida['incidencias']),1)
        self.assertEqual(len(ausente['incidencias']),1)
        self.assertEqual(self.referencia(),str(self.ruta))

    def test_documento_compartido_se_sube_una_sola_vez(self):
        self.db.crear(campos={**self.db.campos,'referencia_documento':str(self.ruta),'huella_documento':self.huella})
        with patch.object(s,'AlmacenSupabase') as almacen:
            almacen.return_value.guardar.return_value=self.remota
            salida=s.migrar(self.db.engine,aplicar=True,carpeta=self.carpeta)
        almacen.return_value.guardar.assert_called_once_with(PDF)
        self.assertEqual(salida['actualizados'],2)

    def test_modificacion_concurrente_no_se_sobrescribe(self):
        def subir(contenido):
            with self.db.engine.begin() as c:
                c.execute(text('UPDATE importacion_clasificacion SET referencia_documento=:ref WHERE id_importacion=:id'),
                    dict(ref='otra-referencia',id=self.ident))
            return self.remota
        with patch.object(s,'AlmacenSupabase') as almacen:
            almacen.return_value.guardar.side_effect=subir
            salida=s.migrar(self.db.engine,aplicar=True,carpeta=self.carpeta)
        self.assertEqual(salida['actualizados'],0)
        self.assertEqual(self.referencia(),'otra-referencia')
        self.assertIn('cambió',salida['incidencias'][0]['motivo'])
