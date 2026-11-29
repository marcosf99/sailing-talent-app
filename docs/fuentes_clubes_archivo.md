# Clubes del archivo de clasificaciones

`sql/sample_clubes_archivo.sql` amplía el catálogo después de los scripts base,
Galicia y nacionales. Incluye 94 clubes nuevos respecto a ese catálogo y 256
equivalencias en total (incluidas las ya existentes). Se puede ejecutar dos veces
sin duplicar clubes ni alias: validado en PostgreSQL temporal, con 134 clubes y
13 federaciones al terminar.

El inventario de clubes propuestos está en `sql/catalogos/clubes_clasificaciones.json`.
Los clubes se obtienen de las clasificaciones aportadas y se contrastan con
directorios institucionales, federativos y de los propios clubes. Localidad,
provincia y contacto nuevos quedan NULL cuando no se han contrastado.
No se cambian las afiliaciones ni los alias ya confirmados que entren en conflicto.

Referencias consultadas el 28 de noviembre de 2026:

- Andalucía: https://www.fav.es/clubes-de-andalucia/ y
  https://www.fav.es/wp-content/uploads/2024/09/ANEXO-I-CENSO-DEFINITIVO-CLUBES.pdf
- Comunidad Valenciana: https://www.acncv.org/directorio-de-clubs/mapa-y-listado-de-clubes/
- Cataluña: https://centresnautics.cat/centres-nautics/ y https://www.lligablavaescolar.cat/
- Baleares: https://www.portsib.es/mapa-puertos/ y https://www.caib.cat/sites/entitatsesportives/f/289820
- Canarias: https://regatas.rfcvela.com/calendar y
  https://fivt.org/carla-lorenzo-campeona-absoluta-de-la-regata-internacional-las-teresitas-2023-clase-optimist/
- Cantabria: https://www.rfcv.es/wp-content/uploads/2025/01/2025-01-09_Resolucion-JE_Lista-definitiva-de-candidatos-Asamblea.pdf
- Murcia: https://itrem.es/es/puertos_deportivos/ y https://www.cnaguilas.com/
- Madrid: https://www.femave.com/clubes/
- Asturias: https://asturiasvela.es/federacion/ y https://cnalbatros.com/home/
- País Vasco: https://www.euskalbela.es/la-federacion/clubs/ y https://www.cnh-hib.org/es/aviso-legal
- Liceo Marítimo de Bouzas: https://liceobouzas.com/el-club/
- Torredembarra: https://cmtorredembarra.com/el-club
- Port d'Aro: https://clubnauticportdaro.cat/es/el-club-aprueba-por-unanimidad-las-cuentas-de-2022-y-el-presupuesto-para-el-2023/

Club de Vela Atlántico no se añade como club gallego: el club contrastado está
en Portugal (https://clubevelaatlantico.pt/category/clube-de-vela-atlantico/).
Club Náutico San Ramón pertenece al catálogo madrileño, no al canario.

No se resuelven globalmente siglas ambiguas como CNA, CND o RCR, ni un texto
incompleto como «Real Club». Los patrocinadores y las federaciones tampoco se
dan de alta como clubes. La denominación conjunta «CNCB & CV Palamós» no se
atribuye arbitrariamente a una de las dos entidades; ambas colaboran según
https://trainingcamps.costabrava.org/es/instalacion/club-nautic-costa-brava-vela-palamos-2/.
El usuario confirmó «CN Ràpita» como Sa Ràpita en los PDF del archivo y la
afiliación conjunta de Palamós. Se aplican los ámbitos descritos en
[Referencias de fuente](referencias_clubes_fuente.md), incluida la confirmación
posterior de RCNA = Arrecife y sus excepciones personales de fuente.

El 29 de noviembre de 2026, con autorización del usuario, el script se aplicó a
Supabase y Cloud SQL. Ambas pasaron de 40 a 134 clubes y de 8 a 13 federaciones,
con 256 equivalencias al terminar. Coinciden los nombres de los clubes y sus
federaciones, independientemente de los IDs y del orden de cada base.
Se guardó una copia previa de los catálogos en `.local/catalogo_20261129/`;
no se modificaron deportistas, unidades ni resultados.
