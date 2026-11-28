import numpy as np
import skfuzzy as fuzz
from skfuzzy import control as ctrl


# Entrada: suciedad entre 0 y 100
suciedad = ctrl.Antecedent(
    np.arange(0, 101, 1),
    "suciedad"
)

# Entrada: batería entre 0 y 100 %
bateria = ctrl.Antecedent(
    np.arange(0, 101, 1),
    "bateria"
)

# Salida: velocidad entre 0 y 100 %
velocidad = ctrl.Consequent(
    np.arange(0, 101, 1),
    "velocidad"
)

# Salida: potencia de aspiración entre 0 y 100 %
potencia = ctrl.Consequent(
    np.arange(0, 101, 1),
    "potencia"
)


# Conjuntos fuzzy de suciedad
suciedad["baja"] = fuzz.trimf(
    suciedad.universe,
    [0, 0, 50]
)

suciedad["media"] = fuzz.trimf(
    suciedad.universe,
    [20, 50, 80]
)

suciedad["alta"] = fuzz.trimf(
    suciedad.universe,
    [50, 100, 100]
)


# Conjuntos fuzzy de batería
bateria["baja"] = fuzz.trimf(
    bateria.universe,
    [0, 0, 50]
)

bateria["media"] = fuzz.trimf(
    bateria.universe,
    [20, 50, 80]
)

bateria["alta"] = fuzz.trimf(
    bateria.universe,
    [50, 100, 100]
)


# Conjuntos fuzzy de velocidad
velocidad["lenta"] = fuzz.trimf(
    velocidad.universe,
    [0, 0, 50]
)

velocidad["media"] = fuzz.trimf(
    velocidad.universe,
    [20, 50, 80]
)

velocidad["rapida"] = fuzz.trimf(
    velocidad.universe,
    [50, 100, 100]
)

# Conjuntos fuzzy de potencia
potencia["baja"] = fuzz.trimf(
    potencia.universe,
    [0, 0, 50]
)

potencia["media"] = fuzz.trimf(
    potencia.universe,
    [20, 50, 80]
)

potencia["alta"] = fuzz.trimf(
    potencia.universe,
    [50, 100, 100]
)


# Entrada: batería disponible para limpiar
bateria_disponible = ctrl.Antecedent(
    np.arange(0, 101, 1),
    "bateria_disponible"
)

bateria_disponible["baja"] = fuzz.trimf(
    bateria_disponible.universe,
    [0, 0, 15]
)

bateria_disponible["media"] = fuzz.trimf(
    bateria_disponible.universe,
    [5, 25, 45]
)

bateria_disponible["alta"] = fuzz.trimf(
    bateria_disponible.universe,
    [30, 100, 100]
)

# Salida: urgencia de regresar al cargador
urgencia_regreso = ctrl.Consequent(
    np.arange(0, 101, 1),
    "urgencia_regreso"
)

urgencia_regreso["continuar"] = fuzz.trimf(
    urgencia_regreso.universe,
    [0, 0, 50]
)

urgencia_regreso["regresar"] = fuzz.trimf(
    urgencia_regreso.universe,
    [50, 100, 100]
)
