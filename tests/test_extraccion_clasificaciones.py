"""PDF sintéticos generados en memoria; sin documentos personales en el repositorio."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from services import extraccion_clasificaciones as e
from services import documentos_importacion as d
from services.deportistas import ValidacionError


def crear_pdf(paginas, encabezados=None, encabezados_continuados=None, titulos=None, paso_texto=12, posiciones=None, verticales=None, rotulos=None):
    """PDF mínimo con fuente estándar y texto posicionado, sin otra dependencia."""
    encabezados = encabezados or [(20, 'Pos'), (80, 'Barco'), (180, 'Patron'),
                                  (300, 'Cat'), (360, '1'), (420, 'TOTAL'), (500, 'NET'), (555, 'Pos')]
    objetos = [b'<< /Type /Catalog /Pages 2 0 R >>', b'', b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    indices = []
    for indice, filas in enumerate(paginas):
        page_id = len(objetos) + 1
        indices.append(page_id)
        contenido = []
        def texto(x, y, valor):
            valor = str(valor).replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
            contenido.append(f'BT /F1 10 Tf 1 0 0 1 {x} {y} Tm ({valor}) Tj ET')
        if indice == 0 or encabezados_continuados is not None:
            texto(20, 460, titulos[indice] if titulos else 'Clase Optimist')
            for x, nombre in (encabezados if indice == 0 else encabezados_continuados):
                texto(x, 420, nombre)
        for i, fila in enumerate(filas):
            y = 380 - i * 40
            for x, valor in zip(posiciones or [20, 80, 180, 300, 360, 420, 500, 555], fila):
                if '\n' in str(valor):
                    for j, linea in enumerate(str(valor).splitlines()):
                        texto(x, y + 8 - j * paso_texto, linea)
                else:
                    texto(x, y, valor)
            contenido.append(f'10 {y+20} m 590 {y+20} l S')
        if filas:
            contenido.append(f'10 {y-20} m 590 {y-20} l S')
        for x in verticales or []:
            contenido.append(f'{x} 30 m {x} 440 l S')
        for x, y, valor in (rotulos or {}).get(indice, []):
            texto(x, y, valor)
        texto(20, 20, indice + 1)  # Pie de página que no es una fila.
        contenido = '\n'.join(contenido).encode('latin1')
        objetos.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 500] /Resources << /Font << /F1 3 0 R >> >> /Contents {page_id+1} 0 R >>'.encode())
        objetos.append(f'<< /Length {len(contenido)} >>\nstream\n'.encode() + contenido + b'\nendstream')
    objetos[1] = f'<< /Type /Pages /Count {len(indices)} /Kids [ {" ".join(str(i)+" 0 R" for i in indices)} ] >>'.encode()
    pdf = bytearray(b'%PDF-1.4\n'); offsets = [0]
    for i, objeto in enumerate(objetos, 1):
        offsets.append(len(pdf));pdf.extend(f'{i} 0 obj\n'.encode()+objeto+b'\nendobj\n')
    inicio = len(pdf);pdf.extend(f'xref\n0 {len(objetos)+1}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:
        pdf.extend(f'{offset:010} 00000 n \n'.encode())
    pdf.extend(f'trailer << /Size {len(objetos)+1} /Root 1 0 R >>\nstartxref\n{inicio}\n%%EOF'.encode())
    return bytes(pdf)


FILA = ['40', 'ESP 123', 'Ana Lago\nClub A', 'S13', '99', '50', '25,5', '2']


class Extraccion(unittest.TestCase):
    def test_ultimo_club_sailti_continua_debajo_del_borde_de_tabla(self):
        cab=[(20,'Pos'),(80,'Sail #'),(180,'Crew / Club'),(300,'Cat'),
             (360,'1'),(420,'TOTAL'),(500,'NET'),(555,'Pos')]
        pdf=crear_pdf([[['1','ESP 10','LAGO, Ana / Real Club\nNautico\nde Gran\nCanaria','','1','5','3','1']]],
                      encabezados=cab,paso_texto=10.8)
        resultado=e.extraer_pdf(pdf)
        filas=e.mapear_filas(resultado,e.sugerir_mapeo(resultado['columnas']),'nombre_club')
        self.assertEqual(filas[0]['participantes'][0]['club_original'],'Real Club Nautico de Gran Canaria')

    def setUp(self):
        self.pdf = crear_pdf([[FILA, ['40', 'POR 9', 'Luis Lago\nClub B', 'S16', '88', '70', '30', '3']],
                              [['41', 'ESP 321', 'Otra Persona\nClub C', 'S13', '77', '100', '80', '1']]])

    def test_paginas_continuadas_y_empates_sin_renumerar(self):
        r = e.extraer_pdf(self.pdf)
        filas = e.mapear_filas(r, e.sugerir_mapeo(r['columnas']))
        self.assertEqual([f['posicion_general'] for f in filas], [40, 40, 41])
        self.assertEqual([f['numero_fila'] for f in filas], [1, 2, 3])
        self.assertEqual([f['pagina_origen'] for f in filas], [1, 1, 2])
        self.assertEqual([p['filas'] for p in r['paginas']], [2, 1])

    def test_columnas_repetidas_y_puntos_netos(self):
        r = e.extraer_pdf(self.pdf)
        self.assertEqual(sum(c['nombre'] == 'Pos' for c in r['columnas']), 2)
        mapa = e.sugerir_mapeo(r['columnas'])
        filas = e.mapear_filas(r, mapa)
        self.assertEqual(str(filas[0]['puntos']), '25.5')
        mapa['puntos'] = 'c5'  # El usuario puede elegir TOTAL explícitamente.
        self.assertEqual(e.mapear_filas(r, mapa)[0]['puntos'], 50)
        self.assertEqual(filas[0]['datos_originales']['celdas']['c5'], '50')

    def test_modo_manual_no_inventa_ni_divide_identidades(self):
        r = e.extraer_pdf(self.pdf)
        filas = e.mapear_filas(r, e.sugerir_mapeo(r['columnas']))
        self.assertEqual(filas[0]['participantes'], [])
        self.assertNotIn('fecha_nacimiento_propuesta', filas[0])

    def test_cabecera_publicada_se_conserva_para_completar_sexo(self):
        from services.sexo_clasificaciones import evidencias_fila
        pdf=crear_pdf([[(1,'ESP 123','Alex Lago','u16',1,5,4,1)]],titulos=['ILCA 4 Women World Championship'])
        r=e.extraer_pdf(pdf)
        filas=e.mapear_filas(r,e.sugerir_mapeo(r['columnas']))
        self.assertIn('Women',filas[0]['datos_originales']['cabecera_original'])
        self.assertNotIn('Alex',filas[0]['datos_originales']['cabecera_original'])
        self.assertEqual(evidencias_fila(filas[0],1),{'Femenino'})

    def test_nombre_club_solo_por_eleccion_explicita(self):
        r = e.extraer_pdf(self.pdf)
        fila = e.mapear_filas(r, e.sugerir_mapeo(r['columnas']), 'nombre_club')[0]
        self.assertEqual(fila['participantes'], [{'nombre_original': 'Ana Lago', 'club_original': 'Club A'}])

    def test_columnas_invalidas(self):
        r = e.extraer_pdf(self.pdf)
        for m in [{'puntos': 'c6'}, {'posicion_general': 'c0', 'puntos': 'c0'},
                  {'posicion_general': 'c0', 'puntos': 'no_existe'}]:
            with self.assertRaises(ValidacionError):
                e.mapear_filas(r, m)

    def test_numeros_ambiguos_quedan_pendientes(self):
        for valor in ['DNF', '1 / 2', '40 DNS', '0', '-1', 'NaN']:
            self.assertIsNone(e.convertir_posicion(valor))
        for valor in ['DNF', 'NaN', 'Infinity', '-1', '1.234,5', '1.234']:
            self.assertIsNone(e.convertir_puntos(valor))
        self.assertEqual(e.convertir_posicion('40='), 40)
        self.assertEqual(e.convertir_posicion('=40'), 40)
        self.assertEqual(e.convertir_posicion('1º'), 1)

    def test_archivo_invalido_escaneado_o_demasiado_grande(self):
        for contenido in [b'no es PDF', b'%PDF-roto', crear_pdf([[]]), b'%PDF-' + b'0' * e.MAX_BYTES]:
            with self.assertRaises(ValidacionError):
                e.extraer_pdf(contenido)

    def test_rechaza_cambio_de_estructura_entre_paginas(self):
        nuevos = [(20, 'Pos'), (80, 'Barco'), (180, 'Patron'),
                  (300, 'Cat'), (360, '1'), (420, 'Otro'), (500, 'NET'), (555, 'Pos')]
        with self.assertRaises(ValidacionError):
            e.extraer_pdf(crear_pdf([[FILA], [FILA]], encabezados_continuados=nuevos))

    def test_estado_sin_puesto_numerico_no_se_pierde(self):
        pdf = crear_pdf([[['DNF', 'ESP 9', 'Ana Lago', '', '10', '80', '70', 'DNF']]])
        r = e.extraer_pdf(pdf)
        filas = e.mapear_filas(r, e.sugerir_mapeo(r['columnas']))
        self.assertEqual(len(filas), 1)
        self.assertIsNone(filas[0]['posicion_general'])
        self.assertEqual(filas[0]['datos_originales']['celdas']['c0'], 'DNF')

    def test_renderizado_y_pagina_fuera_de_rango(self):
        self.assertTrue(e.renderizar_pagina(self.pdf, 1).startswith(b'\x89PNG'))
        for pagina in [0, True, 99]:
            with self.assertRaises(ValidacionError):
                e.renderizar_pagina(self.pdf, pagina)


class Dobles(unittest.TestCase):
    def fuente(self,texto,bloques=None):
        columnas=[dict(id='c0',nombre='Pos'),dict(id='c1',nombre='Barco'),dict(id='c2',nombre='Tripulación'),dict(id='c3',nombre='Puntos')]
        fila=dict(numero_fila=1,pagina_origen=1,celdas=dict(c0='8',c1='ESP 12',c2=texto,c3='57'))
        if bloques is not None:
            columnas[2]['nombre']='Crew / Club';fila['bloques_sailti']=bloques
        return dict(columnas=columnas,filas=[fila])

    def mapear(self,fuente,modo):
        return e.mapear_filas(fuente,dict(posicion_general='c0',numero_vela_original='c1',participantes='c2',puntos='c3'),modo)[0]

    def test_escora_clubes_distintos_sin_asignar_roles(self):
        texto='Ana Lago\nLuis Pérez\nR.C.N.Vigo\nC.M.Canido'
        f=self.mapear(self.fuente(texto),'dobles_escora')
        self.assertEqual([p['club_original'] for p in f['participantes']],['R.C.N.Vigo','C.M.Canido'])
        self.assertTrue(all('rol_propuesto' not in p for p in f['participantes']))
        self.assertEqual(f['datos_originales']['celdas']['c2'],texto)

    def test_escora_continuacion_del_segundo_nombre_se_advierte(self):
        f=self.mapear(self.fuente('Ana Lago\nLuis Pérez\nDe La Fuente\nR.C.N.Vigo\nR.C.N.Vigo'),'dobles_escora')
        self.assertEqual(f['participantes'][1]['nombre_original'],'Luis Pérez De La Fuente')
        self.assertTrue(f['datos_originales']['avisos_extraccion'])

    def test_club_unico_no_se_propaga_a_dos_personas(self):
        f=self.mapear(self.fuente('Ana Lago\nLuis Pérez\nR.C.N.Vigo'),'dobles_escora')
        self.assertEqual(len(f['participantes']),2)
        self.assertTrue(all(p['club_original'] is None for p in f['participantes']))

    def test_estructura_ambigua_se_conserva_sin_inventar_personas(self):
        f=self.mapear(self.fuente('Una línea ilegible'),'dobles_escora')
        self.assertEqual(f['participantes'],[])
        self.assertTrue(f['datos_originales']['avisos_extraccion'])

    def test_sailti_nombre_club_y_patrocinador_separados(self):
        f=self.mapear(self.fuente('TEXTO SUPERPUESTO',[
            'LAGO PÉREZ, Ana / Club Uno / Patrocinador',
            'RÍOS, Luis / Club Dos']),'dobles_sailti')
        self.assertEqual(f['participantes'][0],dict(nombre_original='LAGO PÉREZ, Ana',nombre_propuesto='Ana',apellidos_propuestos='LAGO PÉREZ',club_original='Club Uno'))
        self.assertEqual(f['participantes'][1]['club_original'],'Club Dos')
        self.assertEqual(f['datos_originales']['celdas']['c2'],'TEXTO SUPERPUESTO')

    def test_sailti_no_usa_bloques_de_otra_columna(self):
        fuente=self.fuente('texto',['LAGO, Ana / Club','RÍOS, Luis / Club'])
        fuente['columnas'][2]['nombre']='Otro campo'
        with self.assertRaises(ValidacionError):self.mapear(fuente,'dobles_sailti')

    def test_sailti_un_solo_nombre_exige_revision(self):
        f=self.mapear(self.fuente('texto',['LAGO, Ana / Club']),'dobles_sailti')
        self.assertEqual(f['participantes'],[])

    def test_flujo_sailti_no_mezcla_lineas_superpuestas(self):
        class Pagina:
            chars=[dict(x0=10,top=y,text=t) for y,t in [
                (10,'LAGO, Ana / Club de Gran'),(18.1,'Canaria'),
                (18.25,'RÍOS, Luis / Club de'),(26.35,'Vela')]]
            def dedupe_chars(self):return self
        bloques=e._bloques_sailti(Pagina(),0,100,0,50)
        self.assertEqual([b['texto'] for b in bloques],['LAGO, Ana / Club de Gran Canaria','RÍOS, Luis / Club de Vela'])

    def flujo(self, lineas):
        class Pagina:
            chars=[]
        p=Pagina()
        for top,texto in lineas:
            for j,letra in enumerate(texto):
                p.chars.append(dict(x0=10+j*.3,top=top,text=letra,size=7.5))
        return e._bloques_sailti(p,0,100,0,100)

    def test_sailti_apellidos_y_nombre_partidos_en_varias_lineas(self):
        bloques=self.flujo([(10,'CARRASCO DEL'),(18.1,'CUVILLO, Carlos / CN'),
            (26.2,'PUERTO SHERRY'),(18.25,'FLETHES ANAYA,'),(26.35,'Nicolas / CN'),
            (34.45,'PUERTO SHERRY')])
        fila=self.mapear(self.fuente('superpuesto',[b['texto'] for b in bloques]),'dobles_sailti')
        self.assertEqual([p['apellidos_propuestos'] for p in fila['participantes']],
                         ['CARRASCO DEL CUVILLO','FLETHES ANAYA'])
        self.assertEqual([p['nombre_propuesto'] for p in fila['participantes']],['Carlos','Nicolas'])
        self.assertEqual([b['top'] for b in bloques],[10,18.25])

    def test_sailti_hermanos_no_pierden_letras_por_deduplicacion(self):
        bloques=self.flujo([(10,'MONTOYA PORLAND,'),(18.1,'Lucas / CND'),
                            (18.25,'MONTOYA PORLAND,'),(26.35,'Nicolas / CND')])
        self.assertEqual([b['texto'] for b in bloques],
            ['MONTOYA PORLAND, Lucas / CND','MONTOYA PORLAND, Nicolas / CND'])

    def test_sailti_continuaciones_no_contaminan_siguiente_persona(self):
        bloques=self.flujo([(10,'JAUDENES, Asier / CNA'),(18.1,'/'),
            (26.2,'PATROCINADOR'),(18.25,'BENITEZ CASARES,'),
            (26.35,'Juan / Real Club'),(34.45,'Nautico')])
        fila=self.mapear(self.fuente('superpuesto',[b['texto'] for b in bloques]),'dobles_sailti')
        self.assertEqual(fila['participantes'][1]['nombre_propuesto'],'Juan')
        self.assertEqual(fila['participantes'][1]['club_original'],'Real Club Nautico')

    def test_sailti_apellido_aleman_con_eszet_no_desaparece(self):
        bloques=self.flujo([(10,'LEßMANN, Pascal / SF'),(18.1,'Hof'),(18.25,'SEITZ, Chiara / AmSC')])
        self.assertEqual(len(bloques),2)
        self.assertTrue(bloques[0]['texto'].startswith('LEßMANN, Pascal'))



class SailtiAutomatico(unittest.TestCase):
    def crear(self, texto, paso=10.8):
        posiciones=[20,55,120,155,360,420,480,555]
        cab=list(zip(posiciones,['Pos','Sail #','Bow','Crew / Club','Cat','1','TOTAL','NET']))
        return e.extraer_pdf(crear_pdf([[['1','ESP 123','',texto,'u19','3','12','8']]],
            encabezados=cab,paso_texto=paso,posiciones=posiciones))

    def test_columna_bow_no_desplaza_identidades_y_separa_patrocinio(self):
        r=self.crear('LAGO, Ana / CN Norte / Marca\nPatrocinadora')
        self.assertEqual(r['perfil'],'sailti_crew')
        self.assertEqual(r['columna_participantes'],'c3')
        fs=e.mapear_filas(r,e.sugerir_mapeo(r['columnas']),'automatico')
        self.assertEqual(fs[0]['participantes'],[dict(nombre_original='LAGO, Ana',
            nombre_propuesto='Ana',apellidos_propuestos='LAGO',club_original='CN Norte')])
        self.assertEqual((fs[0]['posicion_general'],fs[0]['puntos']),(1,8))
        self.assertIn('Marca',fs[0]['datos_originales']['celdas']['c3'])

    def test_club_partido_se_reconstruye_sin_absorber_otra_identidad(self):
        r=self.crear('LAGO, Ana / Club Nautico\nMaritimo de Puerto Norte')
        f=e.mapear_filas(r,e.sugerir_mapeo(r['columnas']),'automatico')[0]
        self.assertEqual(f['participantes'][0]['club_original'],'Club Nautico Maritimo de Puerto Norte')
        self.assertEqual(f['participantes'][0]['nombre_propuesto'],'Ana')

    def test_dobles_separados_y_sin_roles_inventados(self):
        r=self.crear('LAGO, Ana / CN Norte\nRIOS, Luis / CN Sur',paso=12)
        f=e.mapear_filas(r,e.sugerir_mapeo(r['columnas']),'automatico')[0]
        self.assertEqual([p['nombre_propuesto'] for p in f['participantes']],['Ana','Luis'])
        self.assertTrue(all('rol_propuesto' not in p for p in f['participantes']))

    def test_identidad_no_reconocida_permanece_pendiente_con_aviso(self):
        r=self.crear('Texto sin separar / Club')
        f=e.mapear_filas(r,e.sugerir_mapeo(r['columnas']),'automatico')[0]
        self.assertEqual(f['participantes'],[])
        self.assertTrue(f['datos_originales']['avisos_extraccion'])

    def test_respeta_eleccion_manual_y_no_usa_bloques_de_otra_columna(self):
        r=self.crear('LAGO, Ana / CN Norte')
        mapa=e.sugerir_mapeo(r['columnas'])
        self.assertFalse(e.mapear_filas(r,mapa,'manual')[0]['participantes'])
        mapa['participantes']='c2'
        self.assertFalse(e.mapear_filas(r,mapa,'automatico')[0]['participantes'])


class Almacenamiento(unittest.TestCase):
    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.carpeta = Path(self.temporal.name)
        self.pdf = crear_pdf([[FILA]])

    def test_fuente_inmutable_nombre_por_huella_y_reutilizacion(self):
        destino = d.guardar_fuente(self.pdf, self.carpeta)
        self.assertEqual(destino.parent, self.carpeta.resolve())
        self.assertEqual(destino.read_bytes(), self.pdf)
        self.assertEqual(d.guardar_fuente(self.pdf, self.carpeta), destino)
        self.assertEqual(len(list(self.carpeta.iterdir())), 1)
        self.assertEqual(destino.stat().st_mode & 0o077, 0)

    def test_detecta_copia_alterada(self):
        destino = d.guardar_fuente(self.pdf, self.carpeta)
        destino.write_bytes(b'alterado')
        with self.assertRaises(ValidacionError):
            d.guardar_fuente(self.pdf, self.carpeta)

    def test_guardado_usa_huella_real_y_conserva_fuente_si_falla_bd(self):
        campos = dict(nombre_archivo='resultado.pdf', id_clase=1, nivel='Nacional')
        with patch.object(d.importaciones, 'crear_borrador', side_effect=OSError('sin conexion')) as guardar:
            with self.assertRaises(OSError):
                d.guardar_borrador_pdf('motor', self.pdf, campos, [], self.carpeta)
        metadatos = guardar.call_args.args[1]
        self.assertEqual(metadatos['huella_documento'], d.importaciones.calcular_huella(self.pdf))
        self.assertEqual(Path(metadatos['referencia_documento']).read_bytes(), self.pdf)
        self.assertEqual(campos, dict(nombre_archivo='resultado.pdf', id_clase=1, nivel='Nacional'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
