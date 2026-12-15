from datetime import date
import unittest
from services.indice_resultados import desglose,valor_resultado

FECHA=date(2026,12,15)


def resultado(i=1,**cambios):
    return dict(dict(id_competicion=i,competicion='Campeonato '+str(i),fecha_inicio=date(2026,6,1),
        clase='420',nivel='Nacional',posicion_general=1),**cambios)


class IndiceResultados(unittest.TestCase):
    def test_participaciones_identicas_no_aumentan_el_indice(self):
        uno=desglose([resultado()],FECHA)
        muchos=desglose([resultado(i) for i in range(1,21)],FECHA)
        self.assertEqual(uno['indice'],250)
        self.assertEqual(muchos['indice'],uno['indice'])
        self.assertEqual(muchos['valorados'],20)

    def test_muchos_resultados_modestos_no_superan_pocos_buenos(self):
        pocos=desglose([resultado(i,posicion_general=3) for i in range(1,3)],FECHA)
        muchos=desglose([resultado(i,posicion_general=30) for i in range(1,31)],FECHA)
        self.assertGreater(pocos['indice'],muchos['indice'])

    def test_cuarto_resultado_cuenta_y_la_suma_del_desglose_coincide(self):
        filas=[resultado(i,posicion_general=i) for i in range(1,5)]
        calculo=desglose(filas,FECHA)
        self.assertEqual(calculo['valorados'],4)
        esperado=.7*250+.3*sum(250/(i**.5) for i in range(1,5))/4
        self.assertAlmostEqual(calculo['indice'],esperado)
        self.assertNotEqual(calculo['indice'],desglose(filas[:3],FECHA)['indice'])
        self.assertAlmostEqual(sum(r['aportacion'] for r in calculo['resultados']),esperado)
        self.assertEqual(sum(r['aportacion_mejor']>0 for r in calculo['resultados']),1)

    def test_top10_solo_refuerza_nacionales_e_internacionales(self):
        self.assertAlmostEqual(valor_resultado('Nacional',10,'Optimist'),125/(10**.5))
        self.assertAlmostEqual(valor_resultado('Nacional',11,'Optimist'),100/(11**.5))
        self.assertEqual(valor_resultado('Autonomico',1,'Optimist'),10)

    def test_autonomicos_son_referencia_solo_sin_nacionales_o_internacionales(self):
        auto=resultado(nivel='Autonomico')
        self.assertEqual(desglose([auto],FECHA)['indice'],20)
        calculo=desglose([auto,resultado(2,posicion_general=10)],FECHA)
        self.assertFalse(calculo['solo_autonomicos'])
        self.assertEqual(calculo['valorados'],1)
        self.assertEqual(next(r['aportacion'] for r in calculo['resultados'] if r['nivel']=='Autonomico'),0)
        # Un resultado sin puesto no impide usar la referencia autonómica.
        self.assertTrue(desglose([auto,resultado(2,posicion_general=None)],FECHA)['solo_autonomicos'])

    def test_filtros_no_alteran_historial_y_eventos_repetidos_cuentan_una_vez(self):
        filas=[resultado(),resultado(posicion_general=5),resultado(2,clase='Optimist'),
            resultado(3,fecha_inicio=date(2027,1,1)),resultado(4,posicion_general=None)]
        calculo=desglose(filas,FECHA,clases=['420'])
        self.assertEqual(len(calculo['resultados']),2)
        self.assertEqual(calculo['valorados'],1)
        self.assertEqual(calculo['indice'],250)
        self.assertEqual(filas[1]['posicion_general'],5)
        self.assertEqual(desglose(filas,FECHA,desde=date(2026,7,1))['indice'],0)

    def test_pesos_de_clases_se_mantienen(self):
        self.assertEqual([valor_resultado('Nacional',1,clase) for clase in ('Optimist','ILCA 4','420','470')],
            [125,187.5,250,375])
