"""Criterios compartidos del índice descriptivo de resultados."""
from math import sqrt

PESOS_NIVEL = {'Internacional': 1000., 'Nacional': 100., 'Autonomico': 10.}
# Configuración inicial acordada; no representa una estimación de talento.
COEFICIENTES_CLASE = {
    'Optimist': 1., 'ILCA 4': 1.5, '420': 2., '29er': 2.,
    'ILCA 6': 3., 'ILCA 7': 3., '470': 3., '49er': 3.,
    '49erFX': 3., 'Nacra 17': 3.,
}


def valor_resultado(nivel, puesto, clase):
    return PESOS_NIVEL.get(nivel, 0.) * COEFICIENTES_CLASE.get(clase, 1.) / sqrt(puesto) if puesto and puesto > 0 else 0.


def coeficiente_sql():
    """Parámetros enlazados para ponderar en SQL antes de ordenar y limitar."""
    parametros, casos = {}, []
    for i, (clase, valor) in enumerate(COEFICIENTES_CLASE.items()):
        parametros['indice_clase_'+str(i)] = clase
        parametros['indice_coef_'+str(i)] = valor
        casos.append(f'WHEN :indice_clase_{i} THEN :indice_coef_{i}')
    return 'CASE cr.nombre '+' '.join(casos)+' ELSE 1.0 END', parametros
