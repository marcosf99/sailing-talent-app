"""Lectura por columnas semánticas de IMCS, Sailwave y Sailti Net points.

Conserva la fila y las celdas originales. Nunca convierte categoría en posición
general ni suma pruebas para fabricar una puntuación ausente.
"""
import re


def _cabecera(pagina,palabras,e):
    lineas=e._lineas(palabras)
    for linea in lineas:
        rank=next((p for p in linea if e._normalizar(p['text']) in ('rank','pos','posicion','col')),None)
        if rank is None and any(e._normalizar(p['text'])=='crew' for p in linea) and any(e._normalizar(p['text'])=='sail' and abs(p['top']-linea[0]['top'])<15 for p in palabras):
            inicio=min(p['x0'] for p in palabras if e._normalizar(p['text'])=='sail' and abs(p['top']-linea[0]['top'])<15)-18
            rank=dict(text='Pos',x0=inicio,x1=inicio+12,top=linea[0]['top'],bottom=linea[0]['bottom'])
        if rank is None:continue
        y=rank['top']
        banda=[p for p in palabras if y-14<=p['top']<=y+14]
        # Los nombres de estos productos identifican perfiles, no una conjetura
        # sobre cualquier tabla numérica del documento.
        textos={e._normalizar(p['text']) for p in banda}
        if not textos.intersection({'sail','sailno','sail#','vela','no.vela','no','pais','nat','country','sailor','crew','tripulantes','tripulacion','nome'}):continue
        perfil=('imcs' if 'posicion' in textos else 'sailti_net' if 'tripulantes' in textos and 'points' in textos
                else 'cyber' if any('vela' in t for t in textos) and 'armador' in textos
                else 'sailwave')
        if perfil=='sailwave' and e._normalizar(rank['text'])=='pos' and 'crew' not in textos:continue
        if perfil=='sailwave' and 'crew' in textos and '/' in textos:continue
        campos={'pos':dict(rank)};bordes=[]
        for p in banda:
            t=e._normalizar(p['text']);campo=None
            if p is rank:campo='pos'
            elif t in ('sail','sailno','sail#','vela','no.vela'):campo='vela'
            elif t in ('nat','country','pais'):campo='pais'
            elif t=='tripulacion' and 'nombre' in campos:campo='tripulante'
            elif t in ('tripulantes','tripulacion','nome','sailor','helmname','patron'):campo='nombre'
            elif t=='helm' and perfil=='sailwave' and 'nombre' not in campos:campo='nombre'
            elif t=='crewname':campo='tripulante'
            elif t=='crew' and perfil=='sailwave':campo='tripulante' if 'nombre' in campos else 'nombre'
            elif t in ('club','clubs','club-barco'):campo='club'
            elif t in ('nett','net','neto','c1/desc','c/desc','c/1desc','puntos'):campo='net'
            elif t=='total':campo='total'
            elif t in ('cat','categoria'):campo='categoria'
            if campo and campo not in campos:campos[campo]=dict(p)
        if 'pos' not in campos or 'nombre' not in campos or not ('vela' in campos or 'pais' in campos):continue
        # Algunas exportaciones Sailwave rotulan la bandera con un guion blando.
        # Solo reconocerlo si está entre puesto y vela y sus valores publicados
        # son códigos de tres letras; nunca deducir el país del nombre o del ID WS.
        if perfil=='sailwave' and 'pais' not in campos and 'vela' in campos:
            marcas=[p for p in banda if p['text'] in ('\xad','-','–')
                    and rank['x1']<p['x0']<campos['vela']['x0']]
            for marca in marcas:
                valores=[w['text'] for w in palabras if w['top']>max(rank['bottom'],campos['vela']['bottom'])
                         and marca['x0']-2<=w['x0']<campos['vela']['x0']-3]
                if valores and all(re.fullmatch(r'[A-Z]{3}',v) for v in valores):
                    campos['pais']=dict(marca)
                    break
        portuguesa=e._normalizar(rank['text'])=='col' and 'nome' in textos
        combinada=portuguesa and 'pais' in campos and 'vela' in campos and any(p['text']=='/' for p in banda)
        if combinada:
            campos['vela']['x0']=campos.pop('pais')['x0']
        # Cualquier columna intermedia limita las identidades: no absorber edades,
        # IDs World Sailing, flota, patrocinadores ni puntuaciones de las pruebas.
        superior=[p for p in banda if abs(p['top']-rank['top'])<3]
        for p in superior:bordes.append(p['x0']-2)
        verticales=sorted({round(v['x0'],2) for v in pagina.edges if v.get('orientation')=='v' and v['bottom']-v['top']>5})
        for campo,p in campos.items():
            if campo=='vela':
                anteriores=[w for w in banda if e._normalizar(w['text'])=='num' and 0<p['x0']-w['x0']<35]
                if anteriores:p['x0']=min(w['x0'] for w in anteriores)
            previo=[x for x in verticales if x<=p['x0']+1]
            p['inicio']=max(previo) if previo and (portuguesa or abs(p['x0']-max(previo))<15) else p['x0']-3
            bordes.append(p['inicio'])
        # Fin de una columna semántica: la siguiente etiqueta real, respetando
        # etiquetas divididas en dos líneas con el mismo comienzo.
        inicios=sorted({round(x,2) for x in bordes})
        for campo,p in campos.items():
            siguientes=[x for x in inicios if x>p['x1']+1]
            if portuguesa and verticales:
                siguientes=[x for x in verticales if x>p['x1']+1]
            if perfil=='cyber':
                siguientes.extend(x for x in verticales if x>p['x1']+1)
            p['fin']=min(siguientes) if siguientes else pagina.width
        fondo=max(p['bottom'] for p in campos.values())
        return dict(perfil=perfil,campos=campos,desde=fondo,rank=rank)
    return None


def _flujos(pagina,inicio,fin,desde=0):
    lineas=[]
    for c in pagina.chars:
        if not inicio<=c['x0']<fin or c['top']<desde:continue
        if not lineas or abs(c['top']-lineas[-1]['top'])>.05 or c.get('fontname','')!=lineas[-1]['font'] or c['x0']-lineas[-1]['x1']>max(6,c.get('size',7.5)*1.5):
            lineas.append(dict(top=c['top'],size=c.get('size',7.5),texto=c['text'],font=c.get('fontname',''),x1=c['x1']))
        else:
            lineas[-1]['texto']+=c['text'];lineas[-1]['x1']=c['x1']
    flujos=[]
    for l in lineas:
        if flujos and l['font']==flujos[-1][-1]['font'] and 1.0<=((l['top']-flujos[-1][-1]['top'])/flujos[-1][-1]['size'])<=1.6:
            flujos[-1].append(l)
        else:flujos.append([l])
    return [dict(top=f[0]['top'],font=f[0]['font'],texto=' '.join(l['texto'].strip() for l in f).strip()) for f in flujos]


def _miembro(nombre,club=None):
    p=dict(nombre_original=' '.join(nombre.split()),club_original=club or None)
    if ',' in nombre:
        apellidos,propio=nombre.split(',',1)
        p.update(nombre_propuesto=propio.strip(),apellidos_propuestos=apellidos.strip())
    else:
        partes=nombre.split()
        # Los nombres tipográficos Firstname SURNAME preservan nombres compuestos.
        corte=next((i for i,t in enumerate(partes) if i>0 and t.isupper() and len(t)>1),None)
        if corte is not None and any(t!=t.upper() for t in partes[:corte]):
            p.update(nombre_propuesto=' '.join(partes[:corte]),apellidos_propuestos=' '.join(partes[corte:]))
    return p


def extraer(pdf,e,huella):
    salida=dict(columnas=[dict(id='c0',nombre='Pos'),dict(id='c1',nombre='Barco'),
        dict(id='c2',nombre='Tripulación'),dict(id='c3',nombre='Puntos'),dict(id='c4',nombre='Cat')],
        filas=[],avisos=[],paginas=[],huella=huella,clase_detectada=None,perfil=None)
    flota=None;offset=0;maximo=0;vistos=set();relativos=False;anunciada=None;division=None
    tablas=[];anterior=None
    patron_portugues=r'\bFLOTILHA\s+(OURO|PRATA|BRONZE)\b'
    patron_flota=r'(?m)^\s*((?:Youth Men|Youth Women|Men|Women|Boys|Girls)\s+)?(?:(?:\d-)?(Gold|Silver|Bronze|Emerald|Purple|White|Fuchsia|Pearl) )?Fleet\s*$'
    for numero,p in enumerate(pdf.pages,1):
        ws=p.dedupe_chars().extract_words(x_tolerance=1,y_tolerance=2)
        cortes=[0]+[min(w['top'] for w in l)-1 for l in e._lineas(ws) if re.fullmatch(patron_flota,' '.join(w['text'] for w in l),re.I) or re.search(patron_portugues,' '.join(w['text'] for w in l),re.I)]
        cortes=sorted(set(cortes+[p.height]))
        tablas.extend((numero,p.crop((0,a,p.width,b))) for a,b in zip(cortes,cortes[1:]) if b-a>5)
    for numero,pagina in tablas:
        palabras=pagina.dedupe_chars().extract_words(x_tolerance=1,y_tolerance=2)
        texto=pagina.extract_text() or ''
        grupo=re.search(patron_flota,texto,re.I)
        if grupo:
            nueva_division=(grupo.group(1) or '').strip() or None
            if nueva_division!=division:
                division=nueva_division;flota=None;offset=0;maximo=0;relativos=False
            anunciada=(grupo.group(2) or '').lower() or None
        portuguesa=re.search(patron_portugues,texto,re.I)
        if portuguesa:
            anunciada={'ouro':'gold','prata':'silver','bronze':'bronze'}[portuguesa.group(1).lower()]
        cab=_cabecera(pagina,palabras,e)
        if cab:
            anterior=cab
        elif anterior:
            # Las páginas continuadas y la segunda flota reutilizan las mismas
            # columnas, pero nunca la altura de la cabecera de la primera página.
            cab=dict(anterior,desde=pagina.bbox[1])
        if not cab:
            salida['paginas'].append(dict(pagina=numero,filas=0));continue
        campos=cab['campos'];salida['perfil']=cab['perfil']
        nueva=anunciada or flota
        cambia=flota and nueva!=flota
        if cambia:
            orden=dict(gold=1,silver=2,bronze=3,emerald=4,purple=5,fuchsia=5,white=6,pearl=6)
            if nueva not in orden or orden[nueva]<=orden[flota]:
                raise e.ValidacionError('Hay clasificaciones o flotas distintas sin un orden general inequívoco. Separa el documento.')
            offset=maximo
        flota=nueva
        pos=campos['pos']
        anclas=[p for p in palabras if p['top']>=cab['desde'] and pos['inicio']<=(p['x0']+p['x1'])/2<pos['fin']
            and re.fullmatch(r'=?\d{1,5}(?:st|nd|rd|th|[ºª=])?',p['text'],re.I)]
        # Un pie de página o una cifra de resumen no es una embarcación.
        anclas=[p for p in anclas if any(campos['nombre']['inicio']<=w['x0']<campos['nombre']['fin']
            and abs(w['top']-p['top'])<18 and any(c.isalpha() for c in w['text']) for w in palabras)]
        anclas.sort(key=lambda p:p['top'])
        if not anclas:
            salida['paginas'].append(dict(pagina=numero,filas=0));continue
        centros=[(p['top']+p['bottom'])/2 for p in anclas]
        if cambia:relativos=int(re.search(r'\d+',anclas[0]['text']).group())==1
        paso=(centros[-1]-centros[0])/(len(centros)-1) if len(centros)>1 else 35
        reglas=e._reglas_horizontales(pagina)
        cortes=[]
        for j,ancla in enumerate(anclas):
            reglas_previas=[v for v in reglas if (centros[j-1] if j else cab['desde'])<v<centros[j]]
            cortes.append(max(reglas_previas) if reglas_previas else max(cab['desde'],ancla['top']-3))
        siguientes=[v for v in reglas if centros[-1]<v<centros[-1]+paso*1.5]
        cortes.append(min(siguientes) if siguientes else min(pagina.bbox[3]-2,centros[-1]+paso))
        if cab['perfil']=='sailti_net':
            cortes=[max(cab['desde'],centros[0]-paso/2)]+[(a+b)/2 for a,b in zip(centros,centros[1:])]+[min(pagina.bbox[3]-25,centros[-1]+paso/2)]
        flujos=_flujos(pagina,campos['nombre']['inicio'],campos['nombre']['fin'],cab['desde']) if cab['perfil']=='sailti_net' else []
        for j,ancla in enumerate(anclas):
            celdas={}
            for campo,c in campos.items():
                celdas[campo]=e._texto_celda([w for w in palabras if c['inicio']-.5<=w['x0']<c['fin']-.5
                    and cortes[j]<=(w['top']+w['bottom'])/2<cortes[j+1]])
            puesto=int(re.search(r'\d+',ancla['text']).group())
            # Algunas exportaciones ya llevan el puesto global en las flotas.
            general=puesto+offset if relativos else puesto
            maximo=max(maximo,general)
            vela=' '.join(filter(None,[celdas.get('pais'),celdas.get('vela')])).replace('\n',' ').strip()
            miembros=[];avisos=[]
            if cab['perfil']=='sailti_net':
                candidatos=[i for i,f in enumerate(flujos) if cortes[j]<=f['top']<cortes[j+1] and 'bold' in f['font'].lower()]
                fs=[]
                if len(candidatos)==1:
                    i=candidatos[0];fs=[flujos[i]['texto']]
                    if i+1<len(flujos) and 'bold' not in flujos[i+1]['font'].lower():fs.append(flujos[i+1]['texto'])
                # Nombres y clubes son dos flujos de dibujo independientes aunque
                # las líneas se superpongan. No mezclar las palabras por altura.
                if len(fs)==2:
                    nombres=fs[0].split(' / ');clubes=fs[1].split(' - ',1)[0].removesuffix(' -').split('/')
                    if len(nombres) in (1,2):
                        miembros=[_miembro(n,clubes[i].strip() if len(clubes)==len(nombres) else None) for i,n in enumerate(nombres)]
                if not miembros:avisos.append('No se separaron con seguridad los flujos de nombres y clubes; revisión manual.')
            elif 'tripulante' in celdas:
                club=celdas.get('club') or None
                clubes=club.split('/') if club else []
                miembros=[_miembro(celdas['nombre'],clubes[0].strip() if clubes else None),
                    _miembro(celdas['tripulante'],clubes[1].strip() if len(clubes)==2 else club)]
            elif cab['perfil']=='imcs':
                nombres=celdas['nombre'].splitlines();clubes=celdas.get('club','').splitlines()
                if len(nombres)==2:
                    miembros=[_miembro(n,clubes[i] if len(clubes)==2 else clubes[0] if len(clubes)==1 else None) for i,n in enumerate(nombres)]
                else:avisos.append('Tripulación IMCS no separada en dos miembros; revisión manual.')
            elif cab['perfil']=='cyber':
                avisos.append('Patrón y tripulante requieren revisión de columnas en este formato.')
            else:miembros=[_miembro(celdas['nombre'])] if celdas.get('nombre') else []
            if any(any(c.isdigit() for c in m['nombre_original']) for m in miembros):
                miembros=[]
                avisos.append('La columna de identidad contiene cifras: comprueba las columnas antes de incorporar.')
            # Sin número de vela, dos barcos empatados siguen siendo distintos.
            # Solo suprimir una repetición íntegra, nunca otro equipo por su puesto.
            clave=(division,general,vela,celdas.get('nombre'),celdas.get('tripulante'))
            if clave in vistos:continue
            vistos.add(clave)
            puntos=e.convertir_puntos(celdas.get('net') if 'net' in campos else celdas.get('total'))
            fuente=dict(numero_fila=len(salida['filas'])+1,pagina_origen=numero,
                celdas=dict(c0=str(general),c1=vela,c2='\n'.join(p['nombre_original']+((' / '+p['club_original']) if p['club_original'] else '') for p in miembros),c3=str(puntos) if puntos is not None else '',c4=celdas.get('categoria','')),
                participantes_estructurados=miembros,celdas_fuente=celdas,
                perfil=cab['perfil'],flota_original=flota,puesto_original=puesto,seccion_original=division or 'General')
            if avisos:fuente['avisos_extraccion']=avisos
            salida['filas'].append(fuente)
        salida['paginas'].append(dict(pagina=numero,filas=len(anclas)))
    if not salida['filas']:return None
    # Las clasificaciones masculina y femenina son resultados independientes;
    # un reinicio de puestos entre M/W no es un empate deportivo.
    posiciones=[f['celdas']['c0'] for f in salida['filas']]
    categorias={f['celdas']['c4'].strip() for f in salida['filas']}
    if len(posiciones)!=len(set(posiciones)) and categorias<= {'M','W'} and categorias=={'M','W'}:
        for f in salida['filas']:f['seccion_original']='Masculina' if f['celdas']['c4'].strip()=='M' else 'Femenina'
    secciones=list(dict.fromkeys(f['seccion_original'] for f in salida['filas']))
    if len(secciones)>1:salida['secciones']=secciones
    paginas={}
    for p in salida['paginas']:paginas[p['pagina']]=paginas.get(p['pagina'],0)+p['filas']
    salida['paginas']=[dict(pagina=n,filas=c) for n,c in sorted(paginas.items())]
    salida['avisos'].append('Formato estructurado: revisa la vista previa. Se conservan país, celdas y puesto de origen; las flotas sucesivas se sitúan en el orden Gold/Silver/Bronze/Emerald.')
    return salida
