"""Regresiones de perfiles del archivo; documentos ficticios en memoria."""
import unittest
from test_extraccion_clasificaciones import crear_pdf
from services import extraccion_clasificaciones as e


class FormatosClasificacion(unittest.TestCase):
    def test_independiente_no_se_convierte_en_club(self):
        resultado=e.extraer_pdf(crear_pdf([[['1','ESP 10','Ana Lago\nIndependiente','','1','2','1','1']]]))
        filas=e.mapear_filas(resultado,e.sugerir_mapeo(resultado['columnas']),'nombre_club')
        self.assertIsNone(filas[0]['participantes'][0]['club_original'])
        self.assertIn('Independiente',filas[0]['datos_originales']['celdas']['c2'])

    def test_sailwave_pais_vela_y_puntos_netos(self):
        cab=[(20,'Rank'),(80,'Nat'),(180,'SailNo'),(300,'Helm'),
             (360,'Age'),(420,'Total'),(500,'Net'),(555,'Other')]
        pdf=crear_pdf([[['1','ESP','123','Ana Lago','15','35','21','']]],encabezados=cab)
        resultado=e.extraer_pdf(pdf)
        filas=e.mapear_filas(resultado,e.sugerir_mapeo(resultado['columnas']),'automatico')
        self.assertEqual(filas[0]['numero_vela_original'],'ESP 123')
        self.assertEqual(filas[0]['puntos'],21)
        self.assertEqual(filas[0]['participantes'][0]['nombre_original'],'Ana Lago')
        self.assertIsNone(filas[0]['participantes'][0]['club_original'])

    def test_sailwave_dos_columnas_de_tripulantes_y_empate(self):
        cab=[(20,'Rank'),(80,'SailNo'),(180,'Helm'),(300,'Crew'),
             (360,'Age'),(420,'Total'),(500,'Net'),(555,'Other')]
        pdf=crear_pdf([[['3','ESP 10','Ana Lago','Luis Rios','','35','21',''],
                        ['3','ESP 11','Eva Mar','Juan Sol','','35','21','']]],encabezados=cab)
        resultado=e.extraer_pdf(pdf)
        filas=e.mapear_filas(resultado,e.sugerir_mapeo(resultado['columnas']),'automatico')
        self.assertEqual([f['posicion_general'] for f in filas],[3,3])
        self.assertEqual([p['nombre_original'] for p in filas[0]['participantes']],['Ana Lago','Luis Rios'])
        self.assertTrue(all(p.get('rol_propuesto') is None for p in filas[0]['participantes']))

    def test_crewname_prevalece_sobre_columna_crew_de_edad(self):
        cab=[(20,'Rank'),(80,'SailNo'),(180,'HelmName'),(300,'CrewName'),
             (360,'Helm'),(420,'Crew'),(500,'Net'),(555,'Other')]
        pdf=crear_pdf([[['1','ESP 10','Ana Lago','Luis Rios','18','19','21','']]],encabezados=cab)
        resultado=e.extraer_pdf(pdf)
        filas=e.mapear_filas(resultado,e.sugerir_mapeo(resultado['columnas']),'automatico')
        self.assertEqual([p['nombre_original'] for p in filas[0]['participantes']],['Ana Lago','Luis Rios'])

    def test_cifras_en_columna_de_nombres_impiden_alta_automatica(self):
        cab=[(20,'Rank'),(80,'SailNo'),(180,'Helm'),(300,'Crew'),
             (360,'Age'),(420,'Total'),(500,'Net'),(555,'Other')]
        pdf=crear_pdf([[['1','ESP 10','Ana Lago','18 M','','35','21','']]],encabezados=cab)
        resultado=e.extraer_pdf(pdf)
        self.assertEqual(resultado['filas'][0]['participantes_estructurados'],[])
        self.assertIn('cifras',resultado['filas'][0]['avisos_extraccion'][0])

    def test_puntos_ausentes_no_se_calculan_ni_se_copia_una_prueba(self):
        cab=[(20,'Rank'),(80,'SailNo'),(180,'Helm'),(300,'R1'),
             (360,'R2'),(420,'R3'),(500,'R4'),(555,'R5')]
        resultado=e.extraer_pdf(crear_pdf([[['1','ESP 10','Ana Lago','1','2','3','4','5']]],encabezados=cab))
        filas=e.mapear_filas(resultado,e.sugerir_mapeo(resultado['columnas']),'automatico')
        self.assertIsNone(filas[0]['puntos'])

    def test_flota_relativa_y_divisiones_independientes(self):
        cab=[(20,'Rank'),(80,'SailNo'),(180,'Helm'),(300,'R1'),
             (360,'R2'),(420,'Total'),(500,'Net'),(555,'Other')]
        pdf=crear_pdf([[['1','ESP 10','Ana Lago','','','8','5',''],['2','ESP 11','Eva Mar','','','9','6','']],
                       [['1','ESP 12','Luis Rios','','','10','7','']],
                       [['1','ESP 13','Elena Sol','','','8','5','']]],
                      encabezados=cab,encabezados_continuados=cab,
                      titulos=['Youth Men Gold Fleet','Youth Men Silver Fleet','Youth Women Fleet'])
        resultado=e.extraer_pdf(pdf)
        self.assertEqual(resultado['secciones'],['Youth Men','Youth Women'])
        self.assertEqual([f['celdas']['c0'] for f in resultado['filas']],['1','2','3','1'])
        self.assertEqual(resultado['filas'][2]['puesto_original'],1)
        self.assertEqual(resultado['filas'][2]['flota_original'],'silver')

    def test_masculina_y_femenina_no_se_deduplican_por_puesto(self):
        cab=[(20,'Rank'),(80,'SailNo'),(180,'Helm'),(300,'Cat'),
             (360,'R1'),(420,'Total'),(500,'Net'),(555,'Other')]
        pdf=crear_pdf([[['1','ESP 10','Ana Lago','W','','8','5',''],['1','ESP 11','Luis Rios','M','','9','6','']]],encabezados=cab)
        resultado=e.extraer_pdf(pdf)
        self.assertEqual(resultado['secciones'],['Femenina','Masculina'])
        self.assertEqual(len(resultado['filas']),2)

    def test_empate_con_pais_pero_sin_numero_vela_conserva_dos_personas(self):
        cab=[(20,'Rank'),(80,'Nat'),(180,'Helm'),(300,'Cat'),
             (360,'R1'),(420,'Total'),(500,'Net'),(555,'Other')]
        pdf=crear_pdf([[['1','ESP','Ana Lago','','','8','5',''],['1','ESP','Luis Rios','','','8','5','']]],encabezados=cab)
        resultado=e.extraer_pdf(pdf)
        self.assertEqual(len(resultado['filas']),2)


if __name__=='__main__':unittest.main()
