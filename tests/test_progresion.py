from datetime import date
import unittest
from services.progresion import resumir_resultados,explicar_seguimiento,explicar_propuesta

FECHA=date(2026,11,1)


def serie(puestos=(40,30,20,18),**cambios):
    return [dict(dict(id_competicion=i,competicion=f'Copa {i}',fecha_inicio=date(2026,i,1),
        fecha_fin=date(2026,i,2),clase='420',nivel='Nacional',rol='Patron',puesto=p),**cambios)
        for i,p in enumerate(puestos,1)]


class Progresion(unittest.TestCase):
    def test_mejora_sin_top10_sin_usar_edad_ni_indice(self):
        r=resumir_resultados(serie(),FECHA)
        self.assertEqual((r['media_anterior'],r['media_reciente'],r['mejora_puestos']),(35,19,16))
        e=explicar_seguimiento(dict(r,fecha_nacimiento_simulada=True),FECHA)
        self.assertTrue(e['destacada'])
        self.assertTrue(any('35 → 19' in x for x in e['motivos']))
        self.assertTrue(any('Nacimiento simulado' in x for x in e['limites']))
        self.assertNotIn('indice',r)

    def test_no_mezcla_roles_clases_o_niveles_y_deduplica(self):
        rs=serie();rs.extend([dict(rs[0],puesto=90),dict(rs[1],puesto=None)])
        r=resumir_resultados(rs,FECHA)
        self.assertEqual(r['participaciones'],4)
        self.assertEqual(r['evidencia_grupo'],4)
        for campo,valor in [('rol','Tripulante'),('clase','470'),('nivel','Internacional')]:
            mezclados=serie();mezclados[-1][campo]=valor
            self.assertEqual(resumir_resultados(mezclados,FECHA)['tendencias'],[])
        contradictorios=serie()+[dict(serie()[-1],rol='Tripulante')]
        self.assertEqual(resumir_resultados(contradictorios,FECHA)['tendencias'],[])
        self.assertEqual(resumir_resultados(serie(rol_pendiente=1),FECHA)['tendencias'],[])

    def test_pocas_regatas_futuras_puestos_invalidos_o_solapamiento(self):
        for rs in [serie()[:3],serie(puestos=(40,30,None,0)),serie(fecha_inicio=date(2027,1,1))]:
            self.assertEqual(resumir_resultados(rs,FECHA)['tendencias'],[])
        rs=serie();rs[1]['fecha_fin']=date(2026,3,2)
        self.assertEqual(resumir_resultados(rs,FECHA)['tendencias'],[])
        self.assertEqual(resumir_resultados(serie(),FECHA,desde=date(2026,3,1))['tendencias'],[])

    def test_primera_clase_fuera_periodo_y_rol_no_confirmado(self):
        rs=serie()+[dict(serie()[0],id_competicion=99,fecha_inicio=date(2022,1,1),fecha_fin=date(2022,1,2))]
        self.assertEqual(resumir_resultados(rs,FECHA,desde=date(2026,1,1))['primera_clase'],date(2022,1,1))
        self.assertEqual(resumir_resultados(serie(rol=None),FECHA)['tendencias'],[])

    def test_empeoramiento_no_es_motivo_positivo_y_se_conserva_contexto(self):
        r=resumir_resultados(serie(puestos=(18,20,30,40)),FECHA)
        e=explicar_seguimiento(r,FECHA)
        self.assertFalse(e['destacada'])
        self.assertTrue(any('sin mejora' in x for x in e['limites']))
        self.assertFalse(any(x.startswith('Mejora de puestos:') for x in e['motivos']))

    def test_prefiere_mejora_a_bloque_mas_reciente_sin_ocultar_el_otro(self):
        rs=serie()+[dict(r,id_competicion=r['id_competicion']+10,fecha_inicio=date(2026,r['id_competicion']+4,1),fecha_fin=date(2026,r['id_competicion']+4,2))
            for r in serie((18,20,30,40),clase='470')]
        r=resumir_resultados(rs,FECHA)
        self.assertEqual(r['clase_tendencia'],'420')
        self.assertEqual(len(r['tendencias']),2)

    def test_acciones_distinguen_ausencia_simulacion_y_antiguedad(self):
        p=dict(fecha_nacimiento=date(2008,1,1),fecha_nacimiento_simulada=True,
            fecha_ultima_medicion=date(2025,1,1),altura=180,medicion_simulada=True,
            fecha_ultimo_informe=date(2026,2,1),participaciones=5,top10_nacionales=2)
        e=explicar_seguimiento(p,FECHA)
        self.assertIn('Verificar nacimiento simulado',e['acciones'])
        self.assertIn('Verificar antropometría simulada',e['acciones'])
        self.assertNotIn('Añadir informe técnico',e['acciones'])
        self.assertTrue(any('365 días' in x for x in e['acciones']))
        self.assertTrue(any('2 resultados entre los top 10 nacionales' in x for x in e['motivos']))

    def test_tripulante_explica_altura_antes_de_resultados_y_simulacion(self):
        p=dict(puesto_objetivo='Tripulante',destino='470',franja_altura='Altura recomendada',altura=183,medicion_simulada=True)
        e=explicar_propuesta(p,serie(),FECHA)
        self.assertIn('altura simulada',e['motivos'][0])
        self.assertEqual(e['tendencias'][0]['rol_tendencia'],'Patron')
        self.assertTrue(any('franjas' in x for x in e['limites']))

    def test_sin_resultados_no_inventa_senal(self):
        e=explicar_seguimiento(resumir_resultados([],FECHA),FECHA)
        self.assertFalse(e['destacada'])
        self.assertTrue(e['motivos'][0].startswith('Sin resultados'))

    def test_historial_con_fechas_iso_coincide_con_fechas_tipadas(self):
        rs=serie()
        iso=[dict(r,fecha_inicio=r['fecha_inicio'].isoformat(),fecha_fin=r['fecha_fin'].isoformat()) for r in rs]
        self.assertEqual(resumir_resultados(iso,FECHA),resumir_resultados(rs,FECHA))

    def test_historial_visual_muestra_bloques_y_regatas_que_sustentan_la_senal(self):
        from streamlit.testing.v1 import AppTest
        script='''
from datetime import date
from app.exploracion_regatistas import mostrar_evolucion_puestos
rs=[dict(id_competicion=i,competicion=f'Copa {i}',fecha_inicio=date(2026,i,1),
    fecha_fin=date(2026,i,2),clase='420',nivel='Nacional',rol='Patron',posicion_general=p)
    for i,p in enumerate((40,30,20,18),1)]
mostrar_evolucion_puestos(dict(ficha=dict(fecha_nacimiento_simulada=True),resultados=rs),date(2026,11,1))
'''
        at=AppTest.from_string(script).run()
        self.assertEqual(len(at.exception),0)
        self.assertTrue(any('35 → 19' in c.value for c in at.caption))
        self.assertTrue(any('Nacimiento simulado' in c.value for c in at.caption))
        tabla=at.dataframe[0].value
        self.assertEqual(len(tabla),4)
        self.assertEqual(list(tabla['Puesto']),[18,20,30,40])
        self.assertEqual(list(tabla['Bloque']),['Recientes','Recientes','Anteriores','Anteriores'])
