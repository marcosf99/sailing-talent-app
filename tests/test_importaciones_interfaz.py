"""Pruebas de la vista previa con PDF sintético y escrituras simuladas."""
from io import BytesIO
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app import datos
from app import importaciones as vista
from services import documentos_importacion as documentos
from services import extraccion_clasificaciones as extractor
from test_extraccion_clasificaciones import crear_pdf, FILA

SCRIPT = '''
from app import importaciones
def lectura(clave, funcion, *argumentos):
    return funcion(*argumentos)
importaciones.mostrar("supabase", "motor", lectura)
'''
CLASES = [dict(id_clase=1, nombre='Optimist', numero_tripulantes=1),
          dict(id_clase=2, nombre='420', numero_tripulantes=2)]


class VistaPrevia(unittest.TestCase):
    def setUp(self):
        self.pdf = crear_pdf([[FILA, ['41', 'POR 9', 'Luis Lago\nClub B', 'S13', '1', '80', '50', '1']]])
        self.archivo = BytesIO(self.pdf)
        self.archivo.name = 'clasificacion.pdf'
        patches = [patch.object(vista.st, 'file_uploader', return_value=self.archivo),
                   patch.object(datos, 'cargar_clases', return_value=CLASES),
                   patch.object(documentos, 'guardar_en_proveedor', return_value=7)]
        self.mocks = [p.start() for p in patches]
        self.addCleanup(lambda: [p.stop() for p in reversed(patches)])
        self.at = AppTest.from_string(SCRIPT, default_timeout=15)

    def analizar(self):
        self.at.run()
        self.at.button(key='importacion_analizar').click().run()
        self.assertEqual(len(self.at.exception), 0)

    def configurar(self):
        self.at.selectbox(key='importacion_nivel').set_value('Autonomico')
        self.at.selectbox(key='importacion_clase').set_value(1).run()

    def revisar(self):
        next(c for c in self.at.checkbox if c.label.startswith('He revisado')).check().run()

    def test_continuar_abre_el_resumen_sin_repetir_el_guardado(self):
        script=SCRIPT.replace('from app import importaciones',
            "import streamlit as st\nfrom app import importaciones\ndef abrir(ident):\n    st.session_state['resumen_abierto']=ident")
        script=script.replace('"motor", lectura)', '"motor", lectura, al_revisar=abrir)')
        self.at=AppTest.from_string(script,default_timeout=15)
        self.analizar();self.configurar();self.revisar()
        self.assertEqual(self.at.button(key='importacion_guardar').label,'Continuar al resumen')
        self.at.button(key='importacion_guardar').click().run()
        self.assertEqual(len(self.at.exception),0)
        self.assertEqual(self.at.session_state['resumen_abierto'],7)
        self.at.run()
        self.at.button(key='importacion_abrir_resumen').click().run()
        self.mocks[2].assert_called_once()

    def test_fallo_de_guardado_no_abre_resumen(self):
        script=SCRIPT.replace('from app import importaciones',
            "import streamlit as st\nfrom app import importaciones\ndef abrir(ident):\n    st.session_state['resumen_abierto']=ident")
        script=script.replace('"motor", lectura)', '"motor", lectura, al_revisar=abrir)')
        self.at=AppTest.from_string(script,default_timeout=15)
        self.mocks[2].side_effect=vista.servicio.ConflictoError('No se guardó el borrador.')
        self.analizar();self.configurar();self.revisar()
        self.at.button(key='importacion_guardar').click().run()
        self.assertEqual(len(self.at.exception),0)
        self.assertNotIn('resumen_abierto',self.at.session_state)
        self.assertTrue(any('No se guardó' in e.value for e in self.at.error))

    def test_borrador_de_otro_proveedor_no_bloquea_ni_abre_su_resumen(self):
        self.analizar();self.configurar();self.revisar()
        self.at.button(key='importacion_guardar').click().run()
        guardada=dict(self.at.session_state['importacion_guardada'])
        guardada['proveedor']='Google Cloud SQL'
        self.at.session_state['importacion_guardada']=guardada
        self.at.run()
        self.assertEqual(len(self.at.exception),0)
        self.assertFalse(self.at.button(key='importacion_guardar').disabled)
        self.assertEqual(len(self.at.success),0)

    def test_no_guarda_al_analizar_y_exige_revision(self):
        self.analizar();self.configurar()
        self.assertTrue(self.at.button(key='importacion_guardar').disabled)
        self.assertEqual([m.value for m in self.at.metric], ['1', '1', '0'])
        self.mocks[2].assert_not_called()

    def test_secciones_del_pdf_se_guardan_por_separado(self):
        cab=[(20,'Rank'),(80,'SailNo'),(180,'Helm'),(300,'Cat'),
             (360,'R1'),(420,'Total'),(500,'Net'),(555,'Other')]
        archivo=BytesIO(crear_pdf([[['1','ESP 10','Ana Lago','W','','8','5',''],
                                    ['1','ESP 11','Luis Rios','M','','9','6','']]],encabezados=cab))
        archivo.name='dos_clasificaciones.pdf'
        self.mocks[0].return_value=archivo
        self.analizar();self.configurar()
        self.at.selectbox(key='importacion_seccion').set_value('Masculina').run()
        self.at.text_input(key='importacion_nombre').set_value('Regata').run()
        self.revisar()
        self.at.button(key='importacion_guardar').click().run()
        self.assertEqual(len(self.at.exception),0)
        _,_,campos,filas=self.mocks[2].call_args.args
        self.assertEqual(campos['nombre_competicion_propuesto'],'Regata · Masculina')
        self.assertEqual(len(filas),1)
        self.assertEqual(filas[0]['participantes'][0]['nombre_original'],'Luis Rios')
        self.assertTrue(self.at.selectbox(key='importacion_seccion').disabled)

    def test_columnas_repetidas_se_distinguen_y_net_es_sugerencia(self):
        self.analizar()
        self.assertEqual(self.at.selectbox(key='importacion_mapa_posicion_general').value, 'c0')
        self.assertEqual(self.at.selectbox(key='importacion_mapa_puntos').value, 'c6')
        opciones = self.at.selectbox(key='importacion_mapa_posicion_general').options
        self.assertIn('1 · Pos', opciones)
        self.assertIn('8 · Pos', opciones)

    def test_guarda_borrador_y_conserva_excluidos(self):
        self.analizar();self.configurar()
        self.at.selectbox(key='importacion_nombres_1').set_value('nombre_club').run()
        self.revisar()
        self.at.button(key='importacion_guardar').click().run()
        self.assertEqual(len(self.at.exception), 0)
        self.assertIn('Clasificación guardada en Supabase', self.at.success[0].value)
        proveedor, contenido, campos, filas = self.mocks[2].call_args.args
        self.assertEqual(proveedor, 'supabase')
        self.assertEqual(contenido, self.pdf)
        self.assertEqual(campos['mapeo_columnas']['puntos'], 'c6')
        self.assertEqual(len(filas), 2)
        self.assertEqual(filas[0]['participantes'][0]['nombre_original'], 'Ana Lago')
        self.at.run()
        self.mocks[2].assert_called_once()

    def test_sailti_con_bow_precarga_nombres_por_defecto(self):
        posiciones=[20,55,120,155,360,420,480,555]
        cab=list(zip(posiciones,['Pos','Sail #','Bow','Crew / Club','Cat','1','TOTAL','NET']))
        archivo=BytesIO(crear_pdf([[['1','ESP 123','','LAGO, Ana / CN Norte / Marca','u19','3','12','8']]],
            encabezados=cab,posiciones=posiciones))
        archivo.name='clasificacion_sailti.pdf'
        self.mocks[0].return_value=archivo
        self.analizar();self.configurar()
        self.assertEqual(self.at.selectbox(key='importacion_nombres_1').value,'automatico')
        self.revisar()
        self.at.button(key='importacion_guardar').click().run()
        self.assertEqual(len(self.at.exception),0)
        filas=self.mocks[2].call_args.args[3]
        self.assertEqual(filas[0]['participantes'][0]['nombre_propuesto'],'Ana')
        self.assertEqual(filas[0]['participantes'][0]['apellidos_propuestos'],'LAGO')
        self.assertEqual(filas[0]['participantes'][0]['club_original'],'CN Norte')

    def test_error_de_guardado_conserva_vista_sin_exponer_credenciales(self):
        self.analizar();self.configurar();self.revisar()
        self.mocks[2].side_effect = OSError('CONTRASEÑA_PRIVADA')
        self.at.button(key='importacion_guardar').click().run()
        self.assertEqual(len(self.at.exception), 0)
        self.assertIn('No se pudo confirmar', self.at.error[0].value)
        self.assertNotIn('CONTRASEÑA_PRIVADA', str(self.at.error))
        self.assertGreater(len(self.at.dataframe), 0)

    def test_internacional_exige_columna_vela(self):
        self.analizar();self.configurar()
        self.at.selectbox(key='importacion_nivel').set_value('Internacional')
        self.at.selectbox(key='importacion_mapa_numero_vela_original').set_value('').run()
        self.assertEqual(len(self.at.exception), 0)
        self.assertIn('número de vela', self.at.error[0].value)
        self.mocks[2].assert_not_called()

    def test_cambio_de_archivo_exige_nuevo_analisis(self):
        self.analizar();self.configurar()
        self.mocks[0].return_value = BytesIO(crear_pdf([[['1', 'ESP 77', 'Otra Persona', '', '1', '5', '3', '1']]]))
        self.mocks[0].return_value.name = 'otro.pdf'
        self.at.run()
        self.assertTrue(any('Pulsa Analizar PDF' in i.value for i in self.at.info))
        self.assertEqual(len(self.at.metric), 0)
        self.mocks[2].assert_not_called()

    def test_texto_del_pdf_no_bloquea_la_clase_elegida(self):
        resultado = extractor.extraer_pdf(self.pdf)
        resultado['clase_detectada'] = 'OPT AMARILLO'
        with patch.object(extractor, 'extraer_pdf', return_value=resultado):
            self.analizar()
        self.configurar();self.revisar()
        self.assertFalse(self.at.button(key='importacion_guardar').disabled)
        self.assertFalse(any('no coincide' in w.value for w in self.at.warning))
        self.assertTrue(any('OPT AMARILLO' in i.value for i in self.at.info))
        self.at.button(key='importacion_guardar').click().run()
        self.assertEqual(len(self.at.exception), 0)
        self.assertEqual(self.mocks[2].call_args.args[2]['id_clase'], 1)

    def test_se_guarda_la_clase_manual_aunque_difiera_del_pdf(self):
        self.analizar();self.configurar()
        self.at.selectbox(key='importacion_clase').set_value(2).run()
        self.revisar()
        self.assertFalse(self.at.button(key='importacion_guardar').disabled)
        self.at.button(key='importacion_guardar').click().run()
        self.assertEqual(len(self.at.exception), 0)
        self.assertEqual(self.mocks[2].call_args.args[2]['id_clase'], 2)

    def test_clase_obligatoria_aunque_pdf_indique_clase(self):
        self.analizar()
        self.at.selectbox(key='importacion_nivel').set_value('Autonomico').run()
        self.revisar()
        self.assertTrue(self.at.button(key='importacion_guardar').disabled)
        self.mocks[2].assert_not_called()

    def test_cambiar_clase_exige_otra_revision(self):
        self.analizar();self.configurar();self.revisar()
        self.at.selectbox(key='importacion_clase').set_value(2).run()
        self.assertFalse(next(c for c in self.at.checkbox if c.label.startswith('He revisado')).value)
        self.assertTrue(self.at.button(key='importacion_guardar').disabled)
        self.mocks[2].assert_not_called()

    def test_pdf_invalido_muestra_error_sin_guardado(self):
        self.mocks[0].return_value = BytesIO(b'no es un PDF')
        self.mocks[0].return_value.name = 'falso.pdf'
        self.analizar()
        self.assertTrue(self.at.error)
        self.mocks[2].assert_not_called()

    def test_columnas_iguales_no_permiten_continuar(self):
        self.analizar();self.configurar()
        self.at.selectbox(key='importacion_mapa_puntos').set_value('c0').run()
        self.assertIn('distintas', self.at.error[0].value)
        self.mocks[2].assert_not_called()

    def test_la_reanalizacion_reinicia_confirmacion(self):
        self.analizar();self.configurar();self.revisar()
        self.at.button(key='importacion_analizar').click().run()
        self.configurar()
        self.assertFalse(next(c for c in self.at.checkbox if c.label.startswith('He revisado')).value)
        self.assertTrue(self.at.button(key='importacion_guardar').disabled)

    def test_cambiar_nivel_exige_revisar_nuevo_criterio(self):
        self.analizar();self.configurar();self.revisar()
        self.at.selectbox(key='importacion_nivel').set_value('Nacional').run()
        self.assertFalse(next(c for c in self.at.checkbox if c.label.startswith('He revisado')).value)
        self.assertTrue(self.at.button(key='importacion_guardar').disabled)

    def test_pagina_original_se_puede_consultar(self):
        self.analizar()
        self.at.checkbox(key='importacion_ver_pdf').check().run()
        self.assertEqual(len(self.at.exception), 0)
        self.assertTrue(self.at.get('imgs'))

    def test_dobles_precarga_miembros_y_exige_confirmar_orden_roles(self):
        self.pdf=crear_pdf([[['1','ESP 12','Ana Lago\nLuis Perez\nC.M.Canido','S16','1','10','9','1']]],encabezados=[
            (20,'Pos'),(80,'Barco'),(180,'Tripulacion'),(300,'Cat'),(360,'1'),(420,'TOTAL'),(500,'NET'),(555,'Pos')])
        self.archivo=BytesIO(self.pdf);self.archivo.name='dobles.pdf';self.mocks[0].return_value=self.archivo
        self.analizar();self.configurar()
        self.at.selectbox(key='importacion_clase').set_value(2).run()
        self.at.selectbox(key='importacion_nombres_2').set_value('dobles_escora').run()
        editor=next(df.value for df in self.at.dataframe if 'Rol 1' in df.value)
        self.assertEqual(editor.iloc[0]['Nombre 1'],'Ana Lago')
        self.assertEqual(editor.iloc[0]['Nombre 2'],'Luis Perez')
        self.assertIsNone(editor.iloc[0]['Rol 1'])
        self.at.checkbox(key='importacion_orden_roles').check().run()
        self.revisar()
        self.at.button(key='importacion_guardar').click().run()
        self.assertEqual(len(self.at.exception),0)
        miembros=self.mocks[2].call_args.args[3][0]['participantes']
        self.assertEqual([p['rol_propuesto'] for p in miembros],['Patron','Tripulante'])
        self.assertTrue(all(p['club_original'] is None for p in miembros))

    def test_editar_nombre_sailti_no_conserva_propuesta_de_otro_nombre(self):
        fuente=dict(numero_fila=1,pagina_origen=1,datos_originales={'celdas':{}},posicion_general=1,puntos=2,
            numero_vela_original='ESP 1',categoria_original=None,participantes=[
                dict(nombre_original='LAGO, Ana',nombre_propuesto='Ana',apellidos_propuestos='LAGO',club_original='Club')])
        import pandas as pd
        marco=pd.DataFrame([{'Fila':1,'Posición general':'1','Puntos':'2','Vela':'ESP 1','Categoría':'',
            'Nombre 1':'RÍOS, Berta','Club 1':'Club','Rol 1':'Patrón','Nombre 2':'Luis Pérez','Club 2':'Otro','Rol 2':'Tripulante'}])
        p=vista._filas_editadas(marco,[fuente],2)[0]['participantes'][0]
        self.assertNotIn('nombre_propuesto',p)
        self.assertEqual(p['nombre_original'],'RÍOS, Berta')


if __name__ == '__main__':
    unittest.main(verbosity=2)
