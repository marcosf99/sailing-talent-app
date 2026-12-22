from pathlib import Path
from datetime import date
from decimal import Decimal
import os
import unittest
from unittest.mock import patch
import streamlit as st

from streamlit.testing.v1 import AppTest
from app import datos
from app import acceso
from services import edad_clases
from services import planes_seguimiento,informes

CLUBES=[dict(id_club=1,nombre='Portosín',federacion='Galicia'),dict(id_club=2,nombre='Vigo',federacion='Galicia')]
PERSONAS=[dict(dni='STDEMO0001',nombre='Alba',apellidos='Lago Varela',club='Portosín'),dict(dni='STDEMO0004',nombre='Iago',apellidos='Rey Blanco',club='Vigo')]

def buscar(motor,texto,club,fecha=None,**filtros):
    if texto=='no existe':return []
    filas=[{**ficha(motor,p['dni'],fecha or date.today())['ficha'],
        'nacionales':0 if p['dni'].endswith('4') else 2,'internacionales':0,
        'mejor_nacional':None if p['dni'].endswith('4') else 1,
        'ultima_regata':None if p['dni'].endswith('4') else date(2026,5,2)} for p in PERSONAS]
    if filtros.get('nacimiento')=='Pendiente':filas=[p for p in filas if p['fecha_nacimiento'] is None]
    if filtros.get('sexo'):
        filas=[p for p in filas if p['sexo']==(None if filtros['sexo']=='Sin registrar' else filtros['sexo'])]
    return filas

def ficha(motor,dni,fecha):
    sin=dni.endswith('4');p=PERSONAS[1 if sin else 0]
    return dict(
        ficha={**p,'federacion':'Galicia','fecha_nacimiento':None if sin else date(2012,1,4),'sexo':'Masculino' if sin else 'Femenino','edad':13 if sin else 14,'clases_activas':'Optimist','participaciones':0 if sin else 2,'mejor_puesto':None if sin else 1,'altura':None if sin else Decimal('148.00'),'fecha_medicion':None if sin else date(2026,10,15)},
        mediciones=[] if sin else [dict(fecha=date(2025,10,15),altura=Decimal('146'),peso=Decimal('38'),envergadura=Decimal('149'),porcentaje_graso=None),dict(fecha=date(2026,10,15),altura=Decimal('148'),peso=Decimal('39'),envergadura=Decimal('151'),porcentaje_graso=Decimal('18'))],
        resultados=[] if sin else [dict(competicion='Encuentro DEMO',fecha_inicio=date(2026,5,2),fecha_fin=date(2026,5,3),clase='Optimist',nivel='Nacional',localidad='Valencia',posicion_general=1,posicion_categoria=None,puntos=Decimal('10'))],
        trayectoria=[] if sin else [dict(id_unidad=1,clase='Optimist',fecha_inicio=date(2025,1,1),fecha_fin=None,activa=True,dni_miembro=dni,nombre_miembro='Alba',apellidos_miembro='Lago Varela',rol='Patron')],
    )

class TestInterfaz(unittest.TestCase):
    def setUp(self):
        for p in (patch.object(planes_seguimiento,'historial',return_value=[]),patch.object(informes,'listar_tecnicos',return_value=[])):
            p.start();self.addCleanup(p.stop)
        simuladas=patch.object(datos,'contar_nacimientos_simulados',return_value=0)
        simuladas.start();self.addCleanup(simuladas.stop)
        self.patches=[patch.object(acceso,'iniciar_sesion',return_value={'usuario':'pruebas','rol':'editor'}),patch.object(acceso,'puede_editar',return_value=True),patch.dict(os.environ,{'DB_PROVIDER':'supabase'}),patch.object(datos,'crear_motor_lectura',side_effect=lambda p:p),patch.object(datos,'cargar_clubes',return_value=CLUBES),patch.object(datos,'cargar_clases',return_value=[dict(nombre='Optimist')]),patch.object(datos,'buscar',side_effect=buscar),patch.object(datos,'cargar_ficha',side_effect=ficha)]
        for p in self.patches:p.start()
        edad = patch.object(edad_clases, 'pendientes_por_edad', return_value=[])
        self.edad = edad.start()
        self.addCleanup(edad.stop)
        self.addCleanup(lambda:[p.stop() for p in reversed(self.patches)])
        self.app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app' / 'main.py'),default_timeout=15)
        # AppTest.switch_page acepta archivos; aquí las páginas son funciones.
        from streamlit.util import calc_md5
        self.app._page_hash=calc_md5('regatistas')
        self.app.session_state['consulta_clases']=['Optimist']

    def test_aviso_de_fechas_simuladas_visible_en_consulta(self):
        with patch.object(datos,'contar_nacimientos_simulados',return_value=1538), \
             patch.object(acceso,'puede_editar',return_value=False):
            at=self.app.run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('1538' in w.value and 'simulada' in w.value for w in at.warning))

    def test_inicio_no_busca_personas_y_abre_regatistas(self):
        self.app._page_hash=''
        with patch.object(datos,'buscar',side_effect=buscar) as consulta:
            at=self.app.run()
            self.assertEqual(len(at.exception),0)
            consulta.assert_not_called()
            self.assertTrue(any(b.key=='inicio_propuestas' for b in at.button))
            at.button(key='inicio_regatistas').click().run()
            self.assertEqual(len(at.exception),0)
            self.assertTrue(any(s.key=='regatista' for s in at.selectbox))

    def test_antropometria_simulada_identificada_en_ficha_y_evolucion(self):
        def simulado(*args):
            c=ficha(*args)
            c['ficha']['medicion_simulada']=True
            c['mediciones']=[dict(r,simulado=True) for r in c['mediciones']]
            return c
        with patch.object(datos,'cargar_ficha',side_effect=simulado):at=self.app.run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('Antropometría simulada' in w.value for w in at.warning))
        self.assertTrue(any('simuladas' in w.value for w in at.warning))

    def test_ficha_directa_desde_bandeja_no_depende_de_los_doce_resultados(self):
        at=self.app.run()
        at.session_state['consulta_ficha_directa']=('supabase','STDEMO0004')
        with patch.object(datos,'cargar_persona_directa',return_value=dict(PERSONAS[1],fecha_nacimiento_simulada=False)) as directa:
            at.run()
            self.assertEqual(len(at.exception),0)
            self.assertEqual(at.selectbox(key='regatista').value,'STDEMO0004')
            self.assertTrue(any('no restringen' in c.value for c in at.caption))
            directa.assert_called_once()

    def test_objetivo_deportivo_permite_explorar_sin_elegir_clase(self):
        self.app.session_state['consulta_clases']=[]
        with patch.object(datos,'buscar',side_effect=buscar) as consulta:
            at=self.app.run()
            consulta.assert_not_called()
            at.radio(key='consulta_objetivo').set_value('Resultados destacados').run()
            self.assertEqual(len(at.exception),0)
            self.assertEqual(consulta.call_args.kwargs['objetivo'],'Resultados destacados')
            self.assertEqual(consulta.call_args.kwargs['limite'],13)

    def test_mejora_se_ordena_por_cambio_y_respeta_clases(self):
        with patch.object(datos,'buscar',side_effect=buscar) as consulta:
            at=self.app.run()
            at.radio(key='consulta_objetivo').set_value('Mejora de puestos').run()
            self.assertEqual(len(at.exception),0)
            self.assertEqual(at.selectbox(key='consulta_orden').value,'Mejora de puestos')
            self.assertEqual(consulta.call_args.kwargs['clases'],('Optimist',))
            self.assertEqual(consulta.call_args.kwargs['objetivo'],'Mejora de puestos')

    def test_tarjetas_explican_senales_y_edad_de_prueba(self):
        def enriquecida(*args,**kwargs):
            return [dict(p,fecha_nacimiento_simulada=True,top10_nacionales=2) for p in buscar(*args,**kwargs)]
        with patch.object(datos,'buscar',side_effect=enriquecida):at=self.app.run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('top 10 nacionales' in c.value for c in at.caption))
        self.assertTrue(any('Edad de prueba' in c.value for c in at.caption))

    def test_navegacion_superior_conserva_paginas_y_ajustes_sin_barra_lateral(self):
        with patch.object(st,'navigation',wraps=st.navigation) as navegacion:
            at=self.app.run()
        self.assertEqual(len(at.exception),0)
        grupos=navegacion.call_args.args[0]
        self.assertEqual(navegacion.call_args.kwargs['position'],'top')
        self.assertEqual(list(grupos),['','Transición olímpica','Gestión deportiva','Clasificaciones'])
        self.assertEqual([p.title for p in grupos['']],['Inicio','Regatistas','Seguimiento'])
        self.assertEqual([p.title for p in grupos['Transición olímpica']],['Buscar candidatos olímpicos','Comparar regatistas'])
        self.assertEqual([p.url_path for p in grupos['Clasificaciones']],['importar-clasificaciones','revision-participantes'])
        self.assertEqual(sum(len(p) for p in grupos.values()),12)
        self.assertIn('programas-tecnificacion', [p.url_path for p in grupos['Gestión deportiva']])
        self.assertNotIn('Calidad de fichas', [p.title for grupo in grupos.values() for p in grupo])
        self.assertEqual(len(at.sidebar.selectbox),0)
        self.assertEqual(len(at.sidebar.button),0)
        self.assertTrue(any(e.label=='Ajustes de consulta' for e in at.expander))
        self.assertEqual(at.selectbox(key='proveedor').value,'supabase')

    def test_ficha_tablas_y_grafico(self):
        at=self.app.run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(at.title[0].value,'Sailing Talent')
        self.assertEqual([x.label for x in at.tabs],['Resumen de trayectoria','Resultados deportivos','Evolución física','Informes técnicos'])
        self.assertEqual(at.metric[0].value,'2')
        self.assertEqual(len(at.dataframe),6)
        self.assertTrue(any('Primera regata:' in m.value for m in at.markdown))
        self.assertEqual(len(at.get('arrow_vega_lite_chart')),3)

    def test_consulta_no_muestra_editar_ficha_ni_comprueba_cierres(self):
        with patch.object(acceso, 'puede_editar', return_value=False), \
             patch.object(st, 'navigation', wraps=st.navigation) as nav:
            at = self.app.run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(at.metric[0].value, '2')
        self.assertNotIn('Editar ficha', [b.label for b in at.button])
        self.assertEqual(list(nav.call_args.args[0]), ['', 'Transición olímpica'])
        self.edad.assert_not_called()

    def test_sin_mediciones_o_resultados(self):
        at=self.app.run()
        at.selectbox(key='regatista').set_value('STDEMO0004').run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(at.metric[1].value,'—')
        self.assertTrue(any('No hay mediciones' in i.value for i in at.info))
        self.assertTrue(any('No hay resultados' in i.value for i in at.info))

    def test_busqueda_sin_resultados(self):
        at=self.app.run()
        at.text_input[0].set_value('no existe')
        # Buscar aplica los campos del formulario; Actualizar datos recarga las lecturas.
        next(b for b in at.button if b.label=='Buscar').click().run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('No se han encontrado' in i.value for i in at.info))
        self.assertEqual(len(at.metric),0)

    def test_cambio_proveedor_y_actualizacion(self):
        at=self.app.run()
        at.selectbox(key='regatista').set_value('STDEMO0004').run()
        at.selectbox(key='proveedor').set_value('cloudsql').run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(at.selectbox(key='regatista').value,'STDEMO0001')
        next(b for b in at.button if b.label=='Actualizar datos').click().run()
        self.assertEqual(len(at.exception),0)

    def test_error_conexion_sin_credenciales(self):
        with patch.object(datos,'cargar_clubes',side_effect=KeyError('CONTRASEÑA_PRIVADA')):
            at=self.app.run()
        self.assertEqual(len(at.exception),0)
        self.assertIn('No se pudo conectar',at.error[0].value)
        self.assertNotIn('CONTRASEÑA_PRIVADA',at.error[0].value)

    def test_cambio_indicador(self):
        at=self.app.run()
        at.selectbox(key='indicador').set_value('Peso (kg)').run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(len(at.get('arrow_vega_lite_chart')),3)

    def test_marcas_de_clase_sobre_mediciones_conservando_trayectoria(self):
        import json
        def con_cambio(motor,dni,fecha):
            c=ficha(motor,dni,fecha)
            c['trayectoria'].append({**c['trayectoria'][0], 'id_unidad':2,
                                     'clase':'ILCA 4', 'fecha_inicio':date(2026,1,4)})
            return c
        with patch.object(datos,'cargar_ficha',side_effect=con_cambio):
            at=self.app.run()
        self.assertEqual(len(at.exception),0)
        self.assertIn('Resumen de trayectoria',[t.label for t in at.tabs])
        self.assertTrue(any(e.label=='Detalle de equipos y unidades registradas' for e in at.expander))
        spec=next(json.loads(c.proto.spec) for c in at.get('arrow_vega_lite_chart') if 'layer' in json.loads(c.proto.spec))
        self.assertEqual(spec['layer'][0]['mark']['type'],'line')
        self.assertEqual(spec['layer'][1]['mark']['type'],'rule')
        self.assertTrue(any('inicio registrado' in c.value for c in at.caption))
        self.assertFalse(any(s.label=='Referencia del cambio' for s in at.selectbox))


    def test_anio_nacimiento_visible(self):
        at=self.app.run()
        self.assertTrue(any('Año de nacimiento: 2012' in c.value for c in at.caption))
        self.assertEqual(len(at.exception),0)

    def test_desglose_muestra_aportaciones_y_respeta_el_periodo(self):
        at=self.app.run()
        detalle=next(d.value for d in at.dataframe if 'Aportación total' in d.value.columns)
        self.assertAlmostEqual(float(detalle['Aportación total'].sum()),125)
        self.assertEqual(float(detalle.iloc[0]['Refuerzo top 10']),1.25)
        self.assertTrue(any('70 % × 125.00' in m.value for m in at.markdown))
        def antiguo(motor,dni,fecha):
            contenido=ficha(motor,dni,fecha)
            contenido['resultados']=[{**r,'fecha_inicio':date(2022,5,1)} for r in contenido['resultados']]
            return contenido
        with patch.object(datos,'cargar_ficha',side_effect=antiguo):
            self.app.session_state['lecturas']={}
            at=self.app.run()
            at.selectbox(key='consulta_periodo').set_value('Últimos 24 meses').run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('No hay resultados con nivel y puesto válidos' in i.value for i in at.info))
    def test_nacimiento_desconocido(self):
        at=self.app.run();at.selectbox(key='regatista').set_value('STDEMO0004').run()
        self.assertTrue(any('Año de nacimiento: Sin registrar' in c.value for c in at.caption))
        self.assertEqual(len(at.exception),0)

    def test_exploracion_contextual_y_filtro_de_nacimiento_pendiente(self):
        at=self.app.run()
        exploracion=at.dataframe[0].value
        self.assertIn('Año nacimiento',exploracion.columns)
        self.assertIn('Mejor internacional',exploracion.columns)
        at.selectbox(key='consulta_filtro_nacimiento').set_value('Pendiente')
        next(b for b in at.button if b.label=='Buscar').click().run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(at.selectbox(key='regatista').value,'STDEMO0004')
        self.assertEqual(len(at.dataframe[0].value),1)
        self.assertTrue(any('es prioritaria' in w.value for w in at.warning))

    def test_barra_multiclase_filtra_y_sin_criterios_pide_objetivo(self):
        with patch.object(datos,'cargar_clases',return_value=[dict(nombre=n) for n in ('420','ILCA 4','Optimist')]),patch.object(datos,'buscar',side_effect=buscar) as consulta:
            at=self.app.run()
            barra=next(b for b in at.get('button_group') if b.key=='consulta_clases')
            self.assertEqual([o.content for o in barra.options],['Optimist','ILCA 4','420'])
            barra.set_value(['Optimist','420']).run()
            self.assertEqual(len(at.exception),0)
            self.assertEqual(consulta.call_args.kwargs['clases'],('Optimist','420'))
            self.assertFalse(consulta.call_args.kwargs['solo_activas'])
            at.radio(key='consulta_ambito_clases').set_value('Solo clases activas').run()
            self.assertTrue(consulta.call_args.kwargs['solo_activas'])
            next(b for b in at.get('button_group') if b.key=='consulta_clases').set_value([]).run()
            self.assertTrue(any('Selecciona una clase' in i.value for i in at.info))
            self.assertFalse(any(s.key=='regatista' for s in at.selectbox))

    def test_inicio_sin_criterios_no_carga_listado_masivo(self):
        self.app.session_state['consulta_clases']=[]
        with patch.object(datos,'buscar') as buscar_fichas:
            at=self.app.run()
            buscar_fichas.assert_not_called()
            self.assertTrue(any('Selecciona una clase' in i.value for i in at.info))

    def test_sexo_se_combina_con_clases_y_se_aplica_al_buscar(self):
        with patch.object(datos,'buscar',side_effect=buscar) as consulta:
            at=self.app.run()
            self.assertIsNone(at.selectbox(key='consulta_filtro_sexo').value)
            at.selectbox(key='consulta_filtro_sexo').set_value('Femenino')
            next(b for b in at.button if b.label=='Buscar').click().run()
            self.assertEqual(len(at.exception),0)
            self.assertEqual(consulta.call_args.kwargs['sexo'],'Femenino')
            self.assertEqual(consulta.call_args.kwargs['clases'],('Optimist',))
            self.assertEqual(at.selectbox(key='regatista').value,'STDEMO0001')
            self.assertEqual(len(at.dataframe[0].value),1)
            at.selectbox(key='consulta_filtro_sexo').set_value('Sin registrar')
            next(b for b in at.button if b.label=='Buscar').click().run()
            self.assertTrue(any('No se han encontrado' in i.value for i in at.info))
            at.selectbox(key='consulta_filtro_sexo').set_value(None)
            next(b for b in at.button if b.label=='Buscar').click().run()
            self.assertEqual(len(at.dataframe[0].value),2)

    def test_tarjeta_abre_el_historial_correcto(self):
        at=self.app.run()
        at.button(key='consulta_abrir_STDEMO0004').click().run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(at.selectbox(key='regatista').value,'STDEMO0004')

    def test_sin_actividad_no_se_presenta_como_valoracion_deportiva(self):
        at=self.app.run()
        at.selectbox(key='consulta_filtro_nacimiento').set_value('Pendiente')
        next(b for b in at.button if b.label=='Buscar').click().run()
        at.selectbox(key='consulta_periodo').set_value('Últimos 24 meses').run()
        self.assertTrue(any('sin valoración deportiva' in c.value for c in at.caption))
        next(b for b in at.button if b.label=='Explorar todo el historial').click().run()
        self.assertEqual(len(at.exception),0)
        self.assertEqual(at.selectbox(key='consulta_periodo').value,'Todo el historial')

    def test_orden_ponderado_predeterminado_y_periodo_llegan_a_la_consulta(self):
        with patch.object(datos,'buscar',side_effect=buscar) as consulta:
            at=self.app.run()
            self.assertEqual(at.selectbox(key='consulta_orden').value,'Resultados ponderados')
            self.assertEqual(at.selectbox(key='consulta_periodo').value,'Todo el historial')
            self.assertIsNone(consulta.call_args.kwargs['desde_resultados'])
            self.assertIn('Índice de resultados',at.dataframe[0].value.columns)
            at.selectbox(key='consulta_periodo').set_value('Últimos 5 años').run()
            fecha=consulta.call_args.args[3]
            self.assertEqual(consulta.call_args.kwargs['desde_resultados'],date(fecha.year-5,fecha.month,fecha.day))
            at.selectbox(key='consulta_periodo').set_value('Últimos 24 meses').run()
            self.assertIsInstance(consulta.call_args.kwargs['desde_resultados'],date)
            at.selectbox(key='consulta_periodo').set_value('Todo el historial').run()
            self.assertEqual(at.selectbox(key='consulta_periodo').value,'Todo el historial')
            at.selectbox(key='consulta_orden').set_value('Nombre').run()
            self.assertIsNone(consulta.call_args.kwargs['desde_resultados'])
            self.assertEqual(consulta.call_args.kwargs['orden'],'Nombre')
            self.assertEqual(len(at.exception),0)

    def test_lista_respeta_el_orden_de_la_base_y_describe_la_ponderacion(self):
        def invertida(*args,**kwargs):return list(reversed(buscar(*args,**kwargs)))
        with patch.object(datos,'buscar',side_effect=invertida):
            at=self.app.run()
            self.assertEqual(at.selectbox(key='regatista').value,'STDEMO0004')
            self.assertEqual(at.dataframe[0].value.iloc[0]['Regatista'],'Iago Rey Blanco')
            self.assertTrue(any('4.º internacional vale 625' in c.value for c in at.caption))
            self.assertFalse(at.checkbox(key='consulta_detalle_deportivo').value)

    def test_nacimiento_pendiente_abre_editor_unico_de_la_ficha_seleccionada(self):
        from services import deportistas
        with patch.object(st,'switch_page') as navegar,patch.object(deportistas,'guardar_en_proveedor') as guardado:
            at=self.app.run();at.selectbox(key='regatista').set_value('STDEMO0004').run()
            guardado.assert_not_called()
            self.assertFalse(any(d.label=='Fecha de nacimiento confirmada' for d in at.date_input))
            at.button(key='consulta_editar_ficha').click().run()
            self.assertEqual(len(at.exception),0)
            navegar.assert_called_once()
            self.assertEqual(navegar.call_args.args[0].url_path,'gestion-deportistas')
            self.assertEqual(at.session_state['gestion_ficha_solicitada'],('supabase','STDEMO0004'))
            guardado.assert_not_called()

    def test_cierres_edad_solo_si_vencidos_y_una_vez_por_dia(self):
        self.edad.return_value = [{'id_unidad': 7}]
        with patch.object(edad_clases, 'cerrar_en_proveedor', return_value={'cerradas': [7], 'incidencias': []}) as cerrar:
            self.app.run()
            self.app.run()
            cerrar.assert_called_once_with('supabase')
            self.edad.assert_called_once()

    def test_no_se_escribe_para_programar_cierres_futuros(self):
        with patch.object(edad_clases, 'cerrar_en_proveedor') as cerrar:
            self.app.run()
            cerrar.assert_not_called()

    def test_informes_en_ficha_y_cambio_de_regatista_sin_mezclar(self):
        from test_consulta_informes_interfaz import HISTORIAL
        def ficha_con_informes(motor,dni,fecha):
            return {**ficha(motor,dni,fecha),'informes':HISTORIAL if dni=='STDEMO0001' else []}
        with patch.object(datos,'cargar_ficha',side_effect=ficha_con_informes):
            self.app.run()
            self.assertTrue(any(t.value=='Practicar salidas.' for t in self.app.text))
            self.assertTrue(any(s.label=='Informe técnico para consultar' for s in self.app.selectbox))
            self.app.selectbox(key='regatista').set_value('STDEMO0004').run()
            self.assertTrue(any('No hay informes técnicos' in i.value for i in self.app.info))
            self.assertFalse(any(t.value=='Practicar salidas.' for t in self.app.text))

    def test_fecha_de_consulta_limita_informes_y_no_mantiene_detalle_futuro(self):
        from test_consulta_informes_interfaz import HISTORIAL
        def ficha_con_informes(motor,dni,fecha):
            return {**ficha(motor,dni,fecha),'informes':[r for r in HISTORIAL if r['fecha']<=fecha]}
        with patch.object(datos,'cargar_ficha',side_effect=ficha_con_informes):
            self.app.run()
            next(d for d in self.app.date_input if d.label=='Fecha de consulta').set_value(date(2026,9,1)).run()
            self.assertTrue(any(t.value=='Trabajo por parejas.' for t in self.app.text))
            self.assertFalse(any(t.value=='Practicar salidas.' for t in self.app.text))

if __name__=='__main__':unittest.main(verbosity=2)
