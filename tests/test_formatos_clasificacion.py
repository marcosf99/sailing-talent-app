"""Regresiones de perfiles del archivo; documentos ficticios en memoria."""
import unittest
from test_extraccion_clasificaciones import crear_pdf
from services import extraccion_clasificaciones as e


class FormatosClasificacion(unittest.TestCase):
    def test_puntos_portugueses_y_neto_vacio_no_usa_total(self):
        for etiqueta in ('C/Desc.', 'C/1Desc.'):
            with self.subTest(etiqueta=etiqueta):
                cab=[(20,'Col.'),(80,'PAIS'),(180,'Nome'),(300,'Categoria'),
                     (420,etiqueta),(500,'Total')]
                pdf=crear_pdf([[['1','ESP','Ana Lago','Sub 18','21','35'],
                                ['2','POR','Eva Mar','Sub 16','','40']]],
                              encabezados=cab,posiciones=[20,80,180,300,420,500])
                r=e.extraer_pdf(pdf)
                self.assertEqual([f['celdas']['c3'] for f in r['filas']],['21',''])
                self.assertEqual(r['filas'][0]['celdas']['c2'],'Ana Lago')

    def test_cabecera_centrada_pais_vela_paginas_y_flota_sin_cabecera(self):
        cab=[(20,'Col.'),(70,'PAIS / VELA'),(245,'NOME'),
             (375,'Categoria'),(435,'C/1Desc.'),(510,'Total')]
        pdf=crear_pdf([
            [['1','ITA 10','Eva Mar','Sub 18','28','65']],
            [['2','ESP 20','Ana Lago Ruiz','Sub 16','83','161'],
             ['1','ESP 30','Elena Sol','Sub 18','230','300']],
            [['2','ESP 40','Maria Rio Lago','Sub 16','237','310']]],
            encabezados=cab,posiciones=[20,65,170,365,435,510],
            verticales=[10,60,165,360,430,505,550],
            rotulos={0:[(20,445,'FLOTILHA OURO Classificação')],
                     1:[(20,360,'FLOTILHA PRATA')]})
        r=e.extraer_pdf(pdf)
        filas=e.mapear_filas(r,e.sugerir_mapeo(r['columnas']),'automatico')
        self.assertEqual([f['posicion_general'] for f in filas],[1,2,3,4])
        self.assertEqual([f['puntos'] for f in filas],[28,83,230,237])
        self.assertEqual([f['numero_vela_original'] for f in filas],['ITA 10','ESP 20','ESP 30','ESP 40'])
        self.assertEqual([f['participantes'][0]['nombre_original'] for f in filas],
                         ['Eva Mar','Ana Lago Ruiz','Elena Sol','Maria Rio Lago'])
        self.assertEqual([f['puesto_original'] for f in r['filas']],[1,2,1,2])
        self.assertEqual([f['flota_original'] for f in r['filas']],['gold','gold','silver','silver'])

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

    def test_sailwave_guion_en_cabecera_de_pais_conserva_codigos_publicados(self):
        for marca in ('-',):
            with self.subTest(marca=marca):
                cab=[(20,'Rank'),(80,marca),(140,'SailNo'),(220,'Helm'),(360,'WS_id'),(430,'Total'),(510,'Nett')]
                pdf=crear_pdf([[['1','ESP','123','Ana Lago','ESPAL1','35','21'],
                                ['2','GRE','124','Eva Mar','ESPEM2','40','25']]],encabezados=cab,
                              posiciones=[20,80,140,220,360,430,510])
                r=e.extraer_pdf(pdf)
                fs=e.mapear_filas(r,e.sugerir_mapeo(r['columnas']),'automatico')
                self.assertEqual([f['numero_vela_original'] for f in fs],['ESP 123','GRE 124'])
                self.assertEqual([f['puntos'] for f in fs],[21,25])

    def test_guion_sin_codigos_de_pais_no_se_interpreta_como_bandera(self):
        cab=[(20,'Rank'),(80,'-'),(140,'SailNo'),(220,'Helm'),(360,'WS_id'),(430,'Total'),(510,'Nett')]
        pdf=crear_pdf([[['1','99','123','Ana Lago','ESPAL1','35','21']]],encabezados=cab,
                      posiciones=[20,80,140,220,360,430,510])
        r=e.extraer_pdf(pdf)
        fs=e.mapear_filas(r,e.sugerir_mapeo(r['columnas']),'automatico')
        self.assertEqual(fs[0]['numero_vela_original'],'123')

    def test_caracter_nulo_conserva_evidencia_y_no_propone_identidad(self):
        cab=[(20,'Rank'),(80,'Nat'),(140,'SailNo'),(220,'Helm'),(360,'WS_id'),(430,'Total'),(510,'Nett')]
        r=e.extraer_pdf(crear_pdf([[['1','GRE','123','Nika Lago','GRNL1','35','21'],
                                    ['2','ESP','124','Ana Mar','ESPAM2','40','25']]],encabezados=cab,
                                  posiciones=[20,80,140,220,360,430,510]))
        r['filas'][0]['celdas']['c2']='Nika La\x00go'
        r['filas'][0]['participantes_estructurados'][0]['nombre_original']='Nika La\x00go'
        fs=e.mapear_filas(r,e.sugerir_mapeo(r['columnas']),'automatico')
        self.assertEqual(fs[0]['datos_originales']['celdas']['c2'],r'Nika La\u0000go')
        self.assertEqual(fs[0]['participantes'],[])
        self.assertIn('NUL',fs[0]['datos_originales']['avisos_extraccion'][0])
        self.assertEqual(fs[1]['participantes'][0]['nombre_original'],'Ana Mar')
        from services.importaciones import preparar_filas
        preparadas=preparar_filas(fs,'Internacional',1)
        self.assertFalse(preparadas[0]['fila']['cumple_criterio'])
        self.assertTrue(preparadas[1]['fila']['cumple_criterio'])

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
