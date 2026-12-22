"""Contexto descriptivo: experiencia observada, plazos y referencias del usuario."""
from datetime import date
from math import isfinite
from services.edad_clases import limite_edad

# Solo filas T de la tabla aportada por el usuario. No son reglas de clase.
ALTURAS_TRIPULANTES={
 ('49er','Masculino'):(178,182,186),
 ('49erFX','Femenino'):(170,174,178),
 ('470','Masculino'):(177,181,184),
 ('470','Femenino'):(174,177,180),
 ('Nacra 17','Masculino'):(176,180,185),
 ('Nacra 17','Femenino'):(174,177,180),
}

def perfil_altura(destino,sexo,altura):
    referencia=ALTURAS_TRIPULANTES.get((destino,sexo))
    if referencia is None:return dict(nivel_altura=None,franja_altura='Sexo o referencia por confirmar',referencia_altura=None)
    if altura is None:return dict(nivel_altura=None,franja_altura='Altura pendiente',referencia_altura=referencia)
    if isinstance(altura,bool) or not isfinite(float(altura)) or float(altura)<=0:
        raise ValueError('La altura debe ser una medida positiva y finita.')
    altura=float(altura)
    minima,recomendada,suma=referencia
    nivel=3 if altura>suma else 2 if altura>recomendada else 1 if altura>=minima else 0
    etiquetas={3:'Altura que suma',2:'Altura recomendada',1:'Altura mínima',0:'Por debajo de la altura mínima'}
    return dict(nivel_altura=nivel,franja_altura=etiquetas[nivel],referencia_altura=referencia)

def plazo(fin,fecha,simulado=False):
    if fin is None:return None
    return dict(fin=fin,temporadas=max(0,fin.year-fecha.year+1) if fecha<=fin else 0,
                finalizada=fecha>fin,simulado=bool(simulado))

def contexto_clase(clase,primera,ultima,fecha,nacimiento=None,simulado=False,sub=None,temporadas=None):
    if sub is not None and (type(sub) is not int or not 1<=sub<=120):
        raise ValueError('Indica una categoría Sub válida.')
    experiencia=(fecha-primera).days/365.2425 if primera and primera<=fecha else None
    return dict(clase=clase,primera=primera,ultima=ultima,anios_registrados=experiencia,
        temporadas_con_resultados=temporadas,
        limite_clase=plazo(limite_edad(clase,nacimiento),fecha,simulado),
        limite_categoria=plazo(date(nacimiento.year+sub-1,12,31),fecha,simulado) if nacimiento and sub else None,
        categoria_sub=sub,nacimiento_pendiente=nacimiento is None or bool(simulado))

def datos_por_completar(persona):
    pendientes=[]
    if persona.get('fecha_nacimiento') is None:pendientes.append('Completar nacimiento')
    elif persona.get('fecha_nacimiento_simulada'):pendientes.append('Verificar nacimiento simulado')
    if not persona.get('fecha_ultima_medicion'):pendientes.append('Registrar antropometría')
    elif persona.get('medicion_simulada'):pendientes.append('Verificar antropometría simulada')
    elif persona.get('altura') is None:pendientes.append('Completar altura')
    if not persona.get('fecha_ultimo_informe'):pendientes.append('Añadir informe técnico')
    return pendientes
