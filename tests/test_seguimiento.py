"""Exploración en una consulta, sin multiplicar resultados por equipos o clases."""
from datetime import date
import unittest
from sqlalchemy import event
from services import seguimiento as s
import test_importaciones as fixtures


class Seguimiento(unittest.TestCase):
    def setUp(self):
        self.db=fixtures.PersistenciaImportaciones();self.db.setUp();self.addCleanup(self.db.doCleanups)
        self.engine=self.db.engine
        # Solo el agregado de textos cambia de sintaxis en SQLite.
        event.listen(self.engine,'before_cursor_execute',lambda c,cu,q,p,ctx,m:(
            q.replace("STRING_AGG(DISTINCT cl.nombre, ', ' ORDER BY cl.nombre)",
                      'GROUP_CONCAT(DISTINCT cl.nombre)'),p),retval=True)
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE deportista SET fecha_nacimiento='2012-01-04' WHERE dni='D1'")
            c.exec_driver_sql("UPDATE deportista SET id_club=2,fecha_nacimiento=NULL WHERE dni='D2'")
            c.exec_driver_sql("INSERT INTO unidad_competitiva(id_unidad,id_clase,fecha_inicio,fecha_fin) VALUES (1,1,'2025-01-01','2025-12-31'),(2,2,'2026-01-01',NULL),(3,2,'2026-02-01',NULL)")
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D1',1,'Patron'),('D1',2,'Patron'),('D2',2,'Tripulante'),('D1',3,'Patron')")
            c.exec_driver_sql("INSERT INTO competicion(id_competicion,nombre,fecha_inicio,fecha_fin,nivel,id_clase) VALUES (2,'Anterior','2025-06-01','2025-06-02','Nacional',1),(3,'Internacional','2026-10-10','2026-10-11','Internacional',2),(4,'Futura','2027-01-01','2027-01-02','Nacional',2)")
            c.exec_driver_sql("INSERT INTO participa_en(id_unidad,id_competicion,posicion_general,puntos) VALUES (1,2,3,10),(2,1,8,12),(3,1,10,14),(2,3,5,20),(2,4,1,2)")

    def leer(self,**filtros):return s.listar_regatistas(self.engine,fecha=date(2026,11,1),**filtros)

    def test_medicion_real_prevalece_y_simulada_no_completa_el_perfil(self):
        from services import convocatorias
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO registro_antropometrico(fecha,altura,dni_deportista,simulado) VALUES ('2025-01-01',170,'D1',FALSE),('2026-10-01',195,'D1',TRUE),('2026-10-01',180,'D2',TRUE)")
        filas={r['dni']:r for r in self.leer()}
        self.assertEqual(float(filas['D1']['altura']),170)
        self.assertFalse(filas['D1']['medicion_simulada'])
        self.assertTrue(filas['D2']['medicion_simulada'])
        rs=convocatorias.cargar_evidencias(self.engine,['420'],date(2026,1,1),date(2026,11,1))
        self.assertEqual(float(next(r for r in rs if r['dni']=='D1')['altura']),170)

    def test_completar_perfiles_prioriza_top10_y_datos_antes_del_limite(self):
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO tecnico(dni,nombre,apellidos) VALUES ('T1','Tecnico','Prueba')")
            c.exec_driver_sql("INSERT INTO registro_antropometrico(fecha,altura,dni_deportista) VALUES ('2026-01-01',180,'D1')")
            c.exec_driver_sql("INSERT INTO informe(fecha,dni_deportista,dni_tecnico) VALUES ('2026-01-01','D1','T1')")
        # D1 está completo; D2 comparte el resultado pero no tiene nacimiento.
        self.assertEqual([r['dni'] for r in self.leer(objetivo='Completar perfiles',limite=1)],['D2'])
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE deportista SET fecha_nacimiento_simulada=TRUE WHERE dni='D1'")
        self.assertEqual({r['dni'] for r in self.leer(objetivo='Completar perfiles')},{'D1','D2'})
        self.assertEqual(self.leer(objetivo='Completar perfiles',desde_resultados=date(2026,11,1)),[])

    def test_medicion_parcial_e_informe_futuro_no_completan_ficha(self):
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO tecnico(dni,nombre,apellidos) VALUES ('T1','Tecnico','Prueba')")
            c.exec_driver_sql("INSERT INTO registro_antropometrico(fecha,altura,dni_deportista) VALUES ('2026-01-01',180,'D1'),('2026-10-01',NULL,'D1'),('2027-01-01',190,'D1')")
            c.exec_driver_sql("INSERT INTO informe(fecha,dni_deportista,dni_tecnico) VALUES ('2027-01-01','D1','T1')")
        p=next(r for r in self.leer(objetivo='Completar perfiles') if r['dni']=='D1')
        self.assertEqual(p['fecha_ultima_medicion'],date(2026,10,1))
        self.assertIsNone(p['altura']);self.assertIsNone(p['fecha_ultimo_informe'])

    def test_una_fila_por_persona_y_competicion_sin_duplicados(self):
        sql=[]
        event.listen(self.engine,'before_cursor_execute',lambda c,cu,q,p,ctx,m:sql.append(q))
        filas={r['dni']:r for r in self.leer()}
        self.assertEqual(len(sql),1)
        self.assertEqual(len(filas),2)
        a=filas['D1']
        self.assertEqual((a['participaciones'],a['nacionales'],a['internacionales']),(3,2,1))
        self.assertEqual((a['mejor_nacional'],a['mejor_internacional']),(3,5))
        self.assertEqual(a['ultima_regata'],date(2026,10,10))
        self.assertEqual(a['clases_activas'],'420')
        self.assertEqual(set(a['clases_navegadas'].split(',')),{'Optimist','420'})
        self.assertEqual(a['fecha_nacimiento'],date(2012,1,4))

    def test_historia_hasta_fecha_sin_regatas_ni_clases_futuras(self):
        filas=s.listar_regatistas(self.engine,fecha=date(2025,12,1))
        a=next(r for r in filas if r['dni']=='D1')
        b=next(r for r in filas if r['dni']=='D2')
        self.assertEqual(a['participaciones'],1)
        self.assertEqual(a['clases_activas'],'Optimist')
        self.assertIsNone(a['mejor_internacional'])
        self.assertEqual(b['participaciones'],0)

    def test_filtros_nacimiento_cohorte_clase_nivel_y_club(self):
        self.assertEqual([r['dni'] for r in self.leer(nacimiento='Pendiente')],['D2'])
        self.assertEqual([r['dni'] for r in self.leer(anio_min=2012,anio_max=2012)],['D1'])
        self.assertEqual(self.leer(anio_min=2013),[])
        self.assertEqual(len(self.leer(clase='420',nivel='Internacional')),2)
        self.assertEqual(self.leer(clase='Optimist'),[])
        self.assertEqual([r['dni'] for r in self.leer(id_club=2)],['D2'])
        self.assertEqual(len(self.leer(limite=1)),1)

    def test_busqueda_literal_e_invalidos(self):
        self.assertEqual(self.leer(busqueda="'; DROP TABLE deportista; --"),[])
        self.assertEqual(self.leer(busqueda='%'),[])
        self.assertEqual(len(self.leer(busqueda='ana')),1)
        for cambios in (dict(nacimiento='otro'),dict(nivel='x'),dict(anio_min=2020,anio_max=2010),dict(anio_min=True),dict(anio_max=2030)):
            with self.subTest(cambios=cambios),self.assertRaises(ValueError):self.leer(**cambios)

    def test_sexo_filtra_antes_del_limite_y_conserva_los_filtros_deportivos(self):
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE deportista SET sexo='Femenino' WHERE dni='D1'")
            c.exec_driver_sql("UPDATE deportista SET sexo='Masculino' WHERE dni='D2'")
            c.exec_driver_sql("INSERT INTO deportista(dni,nombre,apellidos) VALUES ('D3','Sin','Sexo')")
        self.assertEqual([r['dni'] for r in self.leer(sexo='Masculino',limite=1)],['D2'])
        self.assertEqual([r['dni'] for r in self.leer(sexo='Femenino',clases=['Optimist','420'])],['D1'])
        self.assertEqual(self.leer(sexo='Masculino',clases=['Optimist','420']),[])
        self.assertEqual([r['dni'] for r in self.leer(sexo='Sin registrar')],['D3'])
        self.assertEqual(len(self.leer(sexo=None)),3)
        with self.assertRaises(ValueError):self.leer(sexo="'; DROP TABLE deportista; --")

    def test_seleccion_multiple_historica_o_activa_sin_repetir_fichas(self):
        self.assertEqual([r['dni'] for r in self.leer(clases=['Optimist'])],['D1'])
        self.assertEqual(self.leer(clases=['Optimist'],solo_activas=True),[])
        filas=self.leer(clases=['Optimist','420'])
        self.assertEqual([r['dni'] for r in filas],['D1'])
        self.assertEqual(self.leer(clases=['Optimist','420'],solo_activas=True),[])
        self.assertEqual([r['dni'] for r in self.leer(clases=['420','420'])],['D1','D2'])
        self.assertEqual(self.leer(clases=['Optimist','No existe']),[])
        self.assertEqual(self.leer(clases=["420'); DROP TABLE deportista; --"]),[])

    def test_todas_las_clases_activas_y_sin_contar_unidades_repetidas(self):
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE unidad_competitiva SET fecha_fin=NULL WHERE id_unidad=1")
        self.assertEqual([r['dni'] for r in self.leer(clases=['Optimist','420'],solo_activas=True)],['D1'])
        self.assertEqual(s.listar_regatistas(self.engine,fecha=date(2025,12,1),clases=['Optimist','420']),[])

    def test_unidad_sin_regatas_no_acredita_la_clase(self):
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D2',1,'Tripulante')")
            c.exec_driver_sql("DELETE FROM participa_en WHERE id_unidad=1")
        self.assertEqual(self.leer(clases=['Optimist','420']),[])
        self.assertEqual(self.leer(clases=['Optimist']),[])
        self.assertEqual(len(self.leer(clases=['420'])),2)

    def test_clases_acreditadas_fuera_del_periodo_de_ordenacion(self):
        self.assertEqual([r['dni'] for r in self.leer(clases=['Optimist','420'],desde_resultados=date(2026,1,1))],['D1'])

    def test_indice_deduplica_eventos_y_comparte_resultado_en_dobles(self):
        filas={r['dni']:r for r in self.leer()}
        # Ana: 5.º internacional, 3.º nacional, 8.º nacional; una regata
        # nacional duplicada por dos unidades cuenta solo por su mejor puesto.
        valores=[2500/(5**.5),125/(3**.5),125/(8**.5)]
        esperado=.7*max(valores)+.3*sum(valores)/len(valores)
        self.assertAlmostEqual(float(filas['D1']['indice_resultados']),esperado)
        self.assertEqual(filas['D1']['resultados_valorados'],3)
        solo420={r['dni']:r for r in self.leer(clases=['420'])}
        self.assertAlmostEqual(float(solo420['D1']['indice_resultados']),float(solo420['D2']['indice_resultados']))
        self.assertEqual(solo420['D1']['participaciones'],1)

    def test_periodo_y_clase_afectan_puntuacion_recuentos_y_filtro_nivel(self):
        filas={r['dni']:r for r in self.leer(desde_resultados=date(2026,1,1))}
        self.assertEqual(filas['D1']['participaciones'],2)
        self.assertAlmostEqual(float(filas['D1']['indice_resultados']),float(filas['D2']['indice_resultados']))
        anterior=self.leer(clases=['Optimist'])[0]
        self.assertEqual((anterior['participaciones'],anterior['mejor_nacional']),(2,3))
        valores=[125/(3**.5),125/(8**.5)]
        self.assertAlmostEqual(float(anterior['indice_resultados']),.7*max(valores)+.3*sum(valores)/2)
        self.assertEqual(self.leer(clases=['Optimist'],nivel='Internacional'),[])
        self.assertTrue(all(r['indice_resultados']==0 for r in self.leer(desde_resultados=date(2026,11,1))))

    def test_mejor_resultado_se_ordena_antes_del_limite_y_no_por_apellidos(self):
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE deportista SET apellidos='Alfa' WHERE dni='D1'")
            c.exec_driver_sql("UPDATE deportista SET apellidos='Zeta' WHERE dni='D2'")
        self.assertEqual(self.leer(limite=1)[0]['dni'],'D2')
        self.assertEqual(self.leer(limite=1,orden='Nombre')[0]['dni'],'D1')

    def test_nivel_pesa_mas_y_la_acumulacion_no_suma_puntos(self):
        with self.engine.begin() as c:
            c.exec_driver_sql('DELETE FROM participa_en')
            for i in range(10,16):
                c.exec_driver_sql("INSERT INTO competicion(id_competicion,nombre,fecha_inicio,fecha_fin,nivel,id_clase) VALUES (?,?,'2026-05-01','2026-05-02',?,2)",(i,'Regata '+str(i),'Internacional' if i==10 else 'Nacional'))
                c.exec_driver_sql('INSERT INTO participa_en(id_unidad,id_competicion,posicion_general,puntos) VALUES (?,?,?,1)',(3 if i==10 else 2,i,4 if i==10 else 1))
        filas={r['dni']:r for r in self.leer()}
        # D1 tiene una internacional más las cinco nacionales, D2 solo nacionales.
        self.assertAlmostEqual(float(filas['D1']['indice_resultados']),1000)
        self.assertAlmostEqual(float(filas['D2']['indice_resultados']),250)
        self.assertEqual(filas['D2']['resultados_valorados'],5)

    def test_empate_deportivo_tiene_orden_estable_y_fichas_sin_resultados_cero(self):
        filas=self.leer(clases=['420'])
        self.assertEqual([r['dni'] for r in filas],['D1','D2'])
        with self.engine.begin() as c:c.exec_driver_sql("INSERT INTO deportista(dni,nombre,apellidos) VALUES ('D3','Zoe','Sin resultados')")
        sin=self.leer()[-1]
        self.assertEqual((sin['dni'],sin['indice_resultados'],sin['resultados_valorados']),('D3',0,0))

    def test_desempate_usa_el_mejor_resultado_individual(self):
        with self.engine.begin() as c:
            c.exec_driver_sql('DELETE FROM participa_en')
            c.exec_driver_sql("INSERT INTO unidad_competitiva(id_unidad,id_clase,fecha_inicio) VALUES (4,2,'2026-01-01')")
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D2',4,'Patron')")
            for i,nivel,unidad,puesto in [(10,'Internacional',3,16),(11,'Internacional',4,25)]+[(i,'Internacional',3,400) for i in range(12,17)]:
                c.exec_driver_sql("INSERT INTO competicion(id_competicion,nombre,fecha_inicio,fecha_fin,nivel,id_clase) VALUES (?,?,'2026-05-01','2026-05-02',?,2)",(i,'Prueba '+str(i),nivel))
                c.exec_driver_sql('INSERT INTO participa_en(id_unidad,id_competicion,posicion_general,puntos) VALUES (?,?,?,1)',(unidad,i,puesto))
        filas=self.leer()
        self.assertEqual([r['dni'] for r in filas],['D1','D2'])
        self.assertEqual([r['indice_resultados'] for r in filas],[400,400])
        self.assertEqual([r['mejor_valor'] for r in filas],[500,400])

    def test_coeficiente_se_aplica_a_todos_los_resultados_de_la_media(self):
        with self.engine.begin() as c:
            c.exec_driver_sql('DELETE FROM participa_en')
            c.exec_driver_sql("INSERT INTO clase(id_clase,nombre,numero_tripulantes,es_olimpica) VALUES (3,'ILCA 4',1,0)")
            c.exec_driver_sql("INSERT INTO unidad_competitiva(id_unidad,id_clase,fecha_inicio) VALUES (4,3,'2026-01-01')")
            c.exec_driver_sql("INSERT INTO forma_parte(dni_deportista,id_unidad,rol) VALUES ('D1',4,'Patron')")
            for ident,clase,unidad,nivel in ((10,1,1,'Internacional'),(11,1,1,'Nacional'),(12,2,3,'Nacional'),(13,3,4,'Nacional')):
                c.exec_driver_sql("INSERT INTO competicion(id_competicion,nombre,fecha_inicio,fecha_fin,nivel,id_clase) VALUES (?,?,'2026-05-01','2026-05-02',?,?)",(ident,'Prueba '+str(ident),nivel,clase))
                c.exec_driver_sql('INSERT INTO participa_en(id_unidad,id_competicion,posicion_general,puntos) VALUES (?,?,1,1)',(unidad,ident))
        # Los cuatro resultados, con refuerzo top 10: 1.250, 125, 250 y 187,5.
        fila=self.leer()[0]
        self.assertEqual(float(fila['indice_resultados']),1010.9375)
        self.assertEqual(fila['resultados_valorados'],4)
        self.assertEqual(float(self.leer(clases=['420'])[0]['indice_resultados']),250)

    def test_consulta_y_propuestas_comparten_coeficiente_olimpico_y_respetan_limite(self):
        from services import convocatorias
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE clase SET nombre='470' WHERE id_clase=2")
        fila=self.leer(clases=['470'],limite=1)[0]
        propuestas=convocatorias.proponer(convocatorias.cargar_evidencias(self.engine,['470'],date(2026,1,1),date(2026,11,1)),
            destino='470',fecha=date(2026,11,1))['propuestas']
        persona=next(p for p in propuestas if p['dni']==fila['dni'])
        self.assertAlmostEqual(float(fila['indice_resultados']),3750/(5**.5))
        self.assertAlmostEqual(float(fila['indice_resultados']),persona['indice'])

    def test_desglose_coincide_con_sql_con_filtros_y_deduplicacion(self):
        from database import queries
        from services.indice_resultados import desglose
        fecha=date(2026,11,1)
        for filtros in ({},{'clases':['420']},{'clases':['Optimist','420']},{'desde_resultados':date(2026,1,1)}):
            for persona in self.leer(**filtros):
                detalle=desglose(queries.consultar_resultados_deportista(self.engine,persona['dni'],fecha_referencia=fecha),fecha,
                    clases=filtros.get('clases',()),desde=filtros.get('desde_resultados'))
                self.assertAlmostEqual(detalle['indice'],float(persona['indice_resultados']))
                self.assertEqual(detalle['valorados'],persona['resultados_valorados'])
                self.assertAlmostEqual(sum(r['aportacion'] for r in detalle['resultados']),detalle['indice'])

    def test_nuevos_filtros_rechazan_argumentos_inseguros_o_invalidos(self):
        for cambios in (dict(clases='420'),dict(clases=[1]),dict(solo_activas=1),
                dict(desde_resultados='2026-01-01'),dict(desde_resultados=date(2027,1,1)),
                dict(orden='1; DROP TABLE deportista'),dict(clase='420',clases=['Optimist'])):
            with self.subTest(cambios=cambios),self.assertRaises(ValueError):self.leer(**cambios)

    def test_resumen_no_suma_puntos_ni_mezcla_clases_niveles_o_futuro(self):
        base=dict(id_competicion=1,competicion='Copa',fecha_inicio=date(2026,5,1),clase='420',nivel='Nacional',posicion_general=3,puntos=10)
        filas=s.resumen_deportivo([base,{**base,'id_unidad':99},
            {**base,'id_competicion':2,'nivel':'Internacional','posicion_general':20},
            {**base,'id_competicion':3,'clase':'470','posicion_general':None},
            {**base,'id_competicion':4,'fecha_inicio':date(2027,1,1)}],date(2026,12,31))
        self.assertEqual(len(filas),3)
        self.assertEqual(sum(r['regatas'] for r in filas),3)
        self.assertEqual(sum(r['podios'] for r in filas),1)
        self.assertNotIn('puntos',filas[0])

    def preparar_progresion(self):
        with self.engine.begin() as c:
            c.exec_driver_sql('DELETE FROM participa_en')
            for i,puesto in enumerate((40,30,10,8),10):
                fecha=f'2026-{i-9:02d}-01'
                c.exec_driver_sql("INSERT INTO competicion(id_competicion,nombre,fecha_inicio,fecha_fin,nivel,id_clase) VALUES (?,?,?,?, 'Nacional',2)",(i,'Serie '+str(i),fecha,fecha))
                c.exec_driver_sql('INSERT INTO participa_en VALUES (3,?,?,NULL,1)',(i,puesto))

    def test_mejora_comparable_y_no_duplicada(self):
        self.preparar_progresion()
        with self.engine.begin() as c:
            c.exec_driver_sql('INSERT INTO participa_en VALUES (2,13,18,NULL,1)')
        r=self.leer(objetivo='Mejora de puestos')[0]
        self.assertEqual(r['dni'],'D1')
        self.assertEqual((r['media_anterior'],r['media_reciente'],r['mejora_puestos']),(35,9,26))
        self.assertEqual((r['clase_tendencia'],r['nivel_tendencia']),('420','Nacional'))
        self.assertEqual(r['participaciones'],4)
        self.assertEqual(r['top10_nacionales'],2)

    def test_objetivo_filtra_antes_del_limite(self):
        self.preparar_progresion()
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO competicion(id_competicion,nombre,fecha_inicio,fecha_fin,nivel,id_clase) VALUES (20,'Mundial','2026-05-01','2026-05-01','Internacional',2)")
            c.exec_driver_sql('INSERT INTO participa_en VALUES (2,20,1,NULL,1)')
        self.assertEqual(self.leer(objetivo='Mejora de puestos',limite=1)[0]['dni'],'D1')
        self.assertEqual({r['dni'] for r in self.leer(objetivo='Experiencia internacional')},{'D1','D2'})
        self.assertEqual(self.leer(objetivo='Resultados destacados',limite=1)[0]['mejor_internacional'],1)

    def test_no_inventa_mejora_con_pocas_regatas_o_flotas_distintas(self):
        self.preparar_progresion()
        self.assertEqual(self.leer(objetivo='Mejora de puestos',desde_resultados=date(2026,3,1)),[])
        self.assertEqual(s.listar_regatistas(self.engine,fecha=date(2026,2,15),objetivo='Mejora de puestos'),[])
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE competicion SET nivel='Internacional' WHERE id_competicion IN (12,13)")
        self.assertEqual(self.leer(objetivo='Mejora de puestos'),[])

    def test_no_usa_orden_tecnico_como_progresion_mismo_dia(self):
        self.preparar_progresion()
        with self.engine.begin() as c:c.exec_driver_sql("UPDATE competicion SET fecha_inicio='2026-01-01',fecha_fin='2026-01-01' WHERE id_competicion>=10")
        self.assertEqual(self.leer(objetivo='Mejora de puestos'),[])

    def test_marca_edad_y_objetivo_invalido(self):
        with self.engine.begin() as c:c.exec_driver_sql("UPDATE deportista SET fecha_nacimiento_simulada=TRUE WHERE dni='D1'")
        self.assertTrue(next(r for r in self.leer() if r['dni']=='D1')['fecha_nacimiento_simulada'])
        with self.assertRaises(ValueError):self.leer(objetivo='talento garantizado')

    def test_curva_respeta_periodo_clases_y_deduplicacion(self):
        r=dict(id_competicion=1,competicion='Copa',fecha_inicio=date(2025,5,1),clase='420',nivel='Nacional',posicion_general=10)
        serie=s.serie_puestos([r,dict(r,posicion_general=8),dict(r,id_competicion=2,clase='Optimist'),dict(r,id_competicion=3,fecha_inicio=date(2027,1,1))],date(2026,1,1),clases=['420'])
        self.assertEqual(len(serie),1);self.assertEqual(serie[0]['puesto'],8)
        self.assertEqual(s.serie_puestos([r],date(2026,1,1),desde=date(2026,1,1)),[])

    def test_progresion_sin_top10_entra_en_completar_y_sql_coincide_con_historial(self):
        from database import queries
        from services.progresion import resumir_resultados
        self.preparar_progresion()
        with self.engine.begin() as c:
            c.exec_driver_sql('UPDATE participa_en SET posicion_general=posicion_general+20')
        p=self.leer(objetivo='Completar perfiles')[0]
        self.assertEqual(p['top10_nacionales'],0)
        self.assertEqual(p['rol_tendencia'],'Patron')
        historial=queries.consultar_resultados_deportista(self.engine,p['dni'],fecha_referencia=date(2026,11,1))
        r=resumir_resultados(historial,date(2026,11,1))
        for campo in ('media_anterior','media_reciente','mejora_puestos','rol_tendencia','inicio_tendencia','fin_tendencia','evidencia_grupo','primera_clase'):
            self.assertEqual(p[campo],r[campo],campo)

    def test_progresion_excluye_rol_ambiguo_y_periodos_solapados(self):
        self.preparar_progresion()
        with self.engine.begin() as c:
            c.exec_driver_sql("UPDATE forma_parte SET rol='Tripulante' WHERE id_unidad=3")
            c.exec_driver_sql('INSERT INTO participa_en VALUES (2,13,18,NULL,1)')
        self.assertEqual(self.leer(objetivo='Mejora de puestos'),[])
        with self.engine.begin() as c:
            c.exec_driver_sql('DELETE FROM participa_en WHERE id_unidad=2')
            c.exec_driver_sql("UPDATE competicion SET fecha_fin='2026-03-02' WHERE id_competicion=11")
        self.assertEqual(self.leer(objetivo='Mejora de puestos'),[])

    def test_primera_clase_no_se_recorta_al_periodo_y_no_hay_consultas_por_persona(self):
        self.preparar_progresion()
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO competicion(id_competicion,nombre,fecha_inicio,fecha_fin,nivel,id_clase) VALUES (30,'Inicio','2024-01-01','2024-01-02','Nacional',2)")
            c.exec_driver_sql('INSERT INTO participa_en VALUES (3,30,50,NULL,1)')
        sql=[]
        event.listen(self.engine,'before_cursor_execute',lambda c,cu,q,p,ctx,m:sql.append(q))
        p=self.leer(objetivo='Mejora de puestos',desde_resultados=date(2026,1,1))[0]
        self.assertEqual(p['primera_clase'],date(2024,1,1))
        self.assertEqual(len(sql),1)

    def test_mejora_positiva_no_desaparece_por_otra_clase_reciente_que_no_mejora(self):
        self.preparar_progresion()
        with self.engine.begin() as c:
            for i,puesto in enumerate((10,20,30,40),20):
                fecha=f'2026-{i-15:02d}-01'
                c.exec_driver_sql("INSERT INTO competicion(id_competicion,nombre,fecha_inicio,fecha_fin,nivel,id_clase) VALUES (?,?,?,?, 'Nacional',1)",(i,'Otra serie '+str(i),fecha,fecha))
                c.exec_driver_sql('INSERT INTO participa_en VALUES (1,?,?,NULL,1)',(i,puesto))
        r=self.leer(objetivo='Mejora de puestos')[0]
        self.assertEqual(r['clase_tendencia'],'420')
        self.assertEqual(r['mejora_puestos'],26)

    def test_perfil_con_datos_antiguos_se_prioriza_sin_declararlos_ausentes(self):
        from services.progresion import explicar_seguimiento
        with self.engine.begin() as c:
            c.exec_driver_sql("INSERT INTO tecnico(dni,nombre,apellidos) VALUES ('T1','Tecnico','Prueba')")
            c.exec_driver_sql("INSERT INTO registro_antropometrico(fecha,altura,dni_deportista) VALUES ('2025-01-01',180,'D1')")
            c.exec_driver_sql("INSERT INTO informe(fecha,dni_deportista,dni_tecnico) VALUES ('2025-01-01','D1','T1')")
        p=next(r for r in self.leer(objetivo='Completar perfiles') if r['dni']=='D1')
        acciones=explicar_seguimiento(p,date(2026,11,1))['acciones']
        self.assertIn('Actualizar informe técnico (más de 365 días)',acciones)
        self.assertNotIn('Añadir informe técnico',acciones)
