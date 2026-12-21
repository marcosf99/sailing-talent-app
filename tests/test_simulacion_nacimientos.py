import unittest
from datetime import date
from services.simulacion_nacimientos import generar,restricciones

def ap(clase='Optimist',anio=2022,cat=None,**extra):
    return dict(clase=clase,inicio=date(anio,6,1),fin=date(anio,6,5),categoria=cat,**extra)

class SimulacionNacimientos(unittest.TestCase):
    def test_trayectoria_multianual_una_fecha(self):
        aps=[ap(anio=2022,cat='u13W'),ap(anio=2026,cat='u16W')]
        r=generar('persona',aps)
        self.assertGreaterEqual(r['fecha'],date(2011,1,1))
        for a in aps:
            lo,hi,_=restricciones(a);self.assertTrue(lo<=r['fecha']<=hi)

    def test_orden_y_resultados_no_influyen(self):
        aps=[ap(),ap('420',2025,'u19MX')]
        primero=generar('persona',aps)
        enriquecidas=[dict(a,puesto=1,sexo='Femenino',nombre='Otro',club='Otro') for a in reversed(aps)]
        self.assertEqual(primero,generar('persona',enriquecidas))

    def test_minima_ampliacion_no_genera_bebes(self):
        r=generar('prueba',[ap('ILCA 6',2022),ap('Optimist',2025)])
        self.assertTrue(r['rango_ampliado'])
        self.assertGreaterEqual(date(2022,6,1).year-r['fecha'].year,11)

    def test_master_no_juvenil(self):
        a=ap('ILCA 7',2026,'GM');r=generar('master',[a])
        self.assertTrue(date(1961,6,2)<=r['fecha']<=date(1971,6,1))

    def test_ilca4_hasta_anio17(self):
        lo,_,_=restricciones(ap('ILCA 4',2026))
        self.assertEqual(lo,date(2009,1,1))

    def test_sub17_del_titulo_a_ambos_miembros(self):
        a=ap('420',2026,competicion='Mundial 420 2026 · Sub17')
        self.assertGreaterEqual(generar('patron',[a])['fecha'],date(2010,1,1))
        self.assertGreaterEqual(generar('tripulante',[a])['fecha'],date(2010,1,1))

    def test_categoria_recortada_no_se_inventa(self):
        lo,_,_=restricciones(ap('420',2026,'under1'))
        self.assertEqual(lo,date(1900,1,1))

    def test_contradiccion_no_produce_fecha(self):
        with self.assertRaises(ValueError):generar('x',[ap('ILCA 7',2026,'GM'),ap('Optimist',2026)])

    def test_febrero_bisiesto(self):
        r=generar('x',[dict(clase='Optimist',inicio=date(2024,2,29),fin=date(2024,3,1),categoria='u13M')])
        self.assertTrue(r['fecha']<date(2024,2,29))

    def test_paso_optimist_420_prioriza_etapa_420(self):
        apariciones=[ap('Optimist',2022,'u16W'),ap('Optimist',2023,'u16W'),
            ap('420',2024,'u17W'),ap('420',2026,'u19W')]
        for clave in ('persona1','persona2','persona3'):
            r=generar(clave,apariciones,hoy=date(2026,12,21))
            self.assertEqual(r['clase_referencia'],'420')
            for a in apariciones[2:]:
                edad=a['inicio'].year-r['fecha'].year-((a['inicio'].month,a['inicio'].day)<(r['fecha'].month,r['fecha'].day))
                self.assertTrue(15<=edad<=18)

    def test_edad_aportada_no_inventa_fecha_verificada(self):
        aps=[ap('Optimist',2023,'u16W'),ap('420',2024,'u17W'),ap('420',2026,'u19W')]
        r=generar('persona',aps,hoy=date(2026,12,21),edad_conocida=18,fecha_edad=date(2026,12,21))
        n=r['fecha'];edad=2026-n.year-((12,21)<(n.month,n.day))
        self.assertEqual(edad,18)
        self.assertEqual(n.year,2008)
        self.assertTrue(any(e.get('edad_aportada')==18 for e in r['evidencias']))

    def test_trayectoria_larga_420_admite_excepcion_sin_borrar_regatas(self):
        aps=[ap('420',2022,'u17M'),ap('420',2026,'u19M')]
        r=generar('persona',aps,hoy=date(2026,12,21))
        self.assertTrue(r['rango_ampliado'])
        for a in aps:
            lo,hi,_=restricciones(a);self.assertTrue(lo<=r['fecha']<=hi)

    def test_edad_aportada_incompatible_se_deja_para_revision(self):
        with self.assertRaises(ValueError):
            generar('persona',[ap('Optimist',2026)],hoy=date(2026,12,21),edad_conocida=30)

if __name__=='__main__':unittest.main()
