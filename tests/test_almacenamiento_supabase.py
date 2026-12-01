"""Almacenamiento privado: red simulada, contenido inmutable y fallos sin borrador."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from io import BytesIO

from services import almacenamiento_supabase as s, documentos_importacion as documentos
from services.deportistas import ValidacionError
from services.importaciones import calcular_huella


ENV = dict(DOCUMENT_STORAGE='supabase',SUPABASE_URL='https://ensayo.supabase.co',
    SUPABASE_STORAGE_KEY='sb_secret_solo_prueba',SUPABASE_STORAGE_BUCKET='clasificaciones')
PDF = b'%PDF-1.4\nDocumento ficticio'


class AlmacenamientoSupabase(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,ENV,clear=True)
        self.env.start();self.addCleanup(self.env.stop)
        self.almacen=s.AlmacenSupabase()
        self.huella=calcular_huella(PDF)
        self.referencia='supabase-storage://clasificaciones/'+self.huella+'.pdf'

    def test_guardado_privado_sin_upsert_ni_clave_en_referencia(self):
        with patch.object(self.almacen,'_peticion',side_effect=[(200,b'{"public":false}'),(200,b'{}')]) as red:
            self.assertEqual(self.almacen.guardar(PDF),self.referencia)
        self.assertEqual(red.call_args.args,('POST','object/clasificaciones/'+self.huella+'.pdf',PDF,'application/pdf'))
        self.assertNotIn('sb_secret',self.referencia)

    def test_bucket_publico_no_admite_guardado(self):
        with patch.object(self.almacen,'_peticion',return_value=(200,b'{"public":true}')) as red:
            with self.assertRaisesRegex(ValidacionError,'privado'):self.almacen.guardar(PDF)
        self.assertEqual(red.call_count,1)

    def test_bucket_inexistente_no_sube_archivo(self):
        with patch.object(self.almacen,'_peticion',return_value=(404,b'{}')) as red:
            with self.assertRaisesRegex(s.ErrorAlmacenamiento,'No existe'):self.almacen.guardar(PDF)
        self.assertEqual(red.call_count,1)

    def test_pdf_repetido_se_verifica_y_reutiliza_sin_sobrescribir(self):
        for estado in (400,409):
            with self.subTest(estado=estado),patch.object(self.almacen,'_peticion',side_effect=[
                    (200,b'{"public":false}'),(estado,b'{"statusCode":"409","error":"Duplicate"}'),
                    (200,b'{"public":false}'),(200,PDF)]) as red:
                self.assertEqual(self.almacen.guardar(PDF),self.referencia)
                self.assertEqual([c.args[0] for c in red.call_args_list].count('POST'),1)
                self.assertTrue(red.call_args.args[1].startswith('object/authenticated/'))

    def test_pdf_repetido_alterado_se_rechaza(self):
        with patch.object(self.almacen,'_peticion',side_effect=[(200,b'{"public":false}'),
                (409,b'{}'),(200,b'{"public":false}'),(200,b'%PDF-1.4\notro')]):
            with self.assertRaisesRegex(ValidacionError,'huella'):self.almacen.guardar(PDF)

    def test_descarga_comprueba_huella_y_no_acepta_otro_bucket_o_ruta(self):
        with patch.object(self.almacen,'_peticion',side_effect=[(200,b'{"public":false}'),(200,PDF)]):
            self.assertEqual(self.almacen.descargar(self.referencia),PDF)
        for ref in ('https://otro.test/f.pdf','supabase-storage://otro/'+self.huella+'.pdf',
                    'supabase-storage://clasificaciones/../archivo.pdf'):
            with patch.object(self.almacen,'_peticion') as red:
                with self.assertRaises(ValidacionError):self.almacen.descargar(ref)
                red.assert_not_called()

    def test_configuracion_invalida_no_envia_claves_por_http(self):
        for valor in ('http://ensayo.supabase.co','https://usuario:clave@ejemplo.test','https://ejemplo.test/ruta','https://ejemplo.test?clave=1','https://[invalido','https://ejemplo.test:puerto'):
            with patch.dict(os.environ,SUPABASE_URL=valor):
                with self.assertRaises(ValidacionError):s.AlmacenSupabase()
        with patch.dict(os.environ,SUPABASE_STORAGE_KEY=''):
            with self.assertRaisesRegex(ValidacionError,'SUPABASE_STORAGE_KEY'):s.AlmacenSupabase()
        with patch.dict(os.environ,SUPABASE_STORAGE_KEY='sb_publishable_prueba'):
            with self.assertRaisesRegex(ValidacionError,'publicable'):s.AlmacenSupabase()

    def test_clave_nueva_solo_en_apikey_y_upsert_desactivado(self):
        respuesta=MagicMock();respuesta.__enter__.return_value=respuesta
        respuesta.status=200;respuesta.read.return_value=b'{}'
        with patch.object(self.almacen._opener,'open',return_value=respuesta) as abrir:
            self.almacen._peticion('POST','object/clasificaciones/archivo.pdf',PDF,'application/pdf')
        req=abrir.call_args.args[0]
        self.assertEqual(req.get_header('Apikey'),ENV['SUPABASE_STORAGE_KEY'])
        self.assertIsNone(req.get_header('Authorization'))
        self.assertEqual(req.get_header('X-upsert'),'false')
        self.assertEqual(abrir.call_args.kwargs['timeout'],60)

    def test_clave_legacy_se_envia_como_jwt(self):
        with patch.dict(os.environ,SUPABASE_STORAGE_KEY='eyJ.prueba.ficticia'):
            almacen=s.AlmacenSupabase()
        respuesta=MagicMock();respuesta.__enter__.return_value=respuesta
        respuesta.status=200;respuesta.read.return_value=b'{}'
        with patch.object(almacen._opener,'open',return_value=respuesta) as abrir:
            almacen._peticion('GET','bucket/clasificaciones')
        self.assertEqual(abrir.call_args.args[0].get_header('Authorization'),'Bearer eyJ.prueba.ficticia')

    def test_error_no_revela_respuesta_ni_credenciales(self):
        error=HTTPError('https://ensayo.supabase.co',403,'Prohibido',{},BytesIO(b'{"message":"sb_secret_solo_prueba"}'))
        with patch.object(self.almacen._opener,'open',side_effect=error):
            with self.assertRaises(s.ErrorAlmacenamiento) as capturado:self.almacen.guardar(PDF)
        self.assertNotIn(ENV['SUPABASE_STORAGE_KEY'],str(capturado.exception))

    def test_fallo_de_red_es_recuperable_y_no_se_sigue_redireccion(self):
        with patch.object(self.almacen._opener,'open',side_effect=URLError('sin red')):
            with self.assertRaises(s.ErrorAlmacenamiento):self.almacen.guardar(PDF)
        self.assertIsNone(s._SinRedirecciones().redirect_request(None,None,302,'',{},'https://otro.test'))

    def test_borrador_persiste_referencia_remota_solo_despues_de_subir(self):
        campos=dict(nombre_archivo='regata.pdf',id_clase=1,nivel='Nacional')
        orden=[]
        with patch.object(s.AlmacenSupabase,'guardar',side_effect=lambda contenido:orden.append('pdf') or self.referencia),\
             patch.object(documentos.importaciones,'crear_borrador',side_effect=lambda *args:orden.append('bd') or 7) as guardar:
            self.assertEqual(documentos.guardar_borrador_pdf('motor',PDF,campos,[]),7)
        self.assertEqual(orden,['pdf','bd'])
        self.assertEqual(guardar.call_args.args[1]['referencia_documento'],self.referencia)
        self.assertEqual(guardar.call_args.args[1]['huella_documento'],self.huella)

    def test_fallo_storage_no_crea_borrador_ni_recurre_a_disco_local(self):
        with patch.object(s.AlmacenSupabase,'guardar',side_effect=s.ErrorAlmacenamiento('fallo')),\
             patch.object(documentos.importaciones,'crear_borrador') as guardar,\
             patch.object(Path,'mkdir') as disco:
            with self.assertRaises(s.ErrorAlmacenamiento):documentos.guardar_borrador_pdf(
                'motor',PDF,dict(nombre_archivo='regata.pdf',id_clase=1,nivel='Nacional'),[])
        guardar.assert_not_called();disco.assert_not_called()

    def test_configuracion_desconocida_no_vuelve_a_local(self):
        with patch.dict(os.environ,DOCUMENT_STORAGE='supabsae'),patch.object(Path,'mkdir') as disco:
            with self.assertRaisesRegex(ValidacionError,'DOCUMENT_STORAGE'):documentos.guardar_fuente(PDF)
        disco.assert_not_called()

    def test_lectura_comprueba_tambien_huella_de_la_base(self):
        with patch.object(s.AlmacenSupabase,'descargar',return_value=PDF):
            self.assertEqual(documentos.leer_fuente(self.referencia,self.huella),PDF)
            with self.assertRaises(ValidacionError):documentos.leer_fuente(self.referencia,'0'*64)

    def test_compatibilidad_con_pdf_local_y_rechazo_de_rutas_externas(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta=documentos.guardar_fuente(PDF,carpeta)
            self.assertEqual(documentos.leer_fuente(str(ruta),self.huella,carpeta),PDF)
            with self.assertRaises(ValidacionError):documentos.leer_fuente('/etc/hosts',self.huella,carpeta)
