from skfuzzy import control as ctrl

from .reglas import REGLAS, REGLAS_AUTONOMIA


class ControladorFuzzy:
    """Inferencia difusa independiente para limpieza y autonomía."""

    def __init__(self):

        sistema = ctrl.ControlSystem(REGLAS)
        self.simulador = ctrl.ControlSystemSimulation(sistema)

        sistema_autonomia = ctrl.ControlSystem(REGLAS_AUTONOMIA)

        self.simulador_autonomia = ctrl.ControlSystemSimulation(
            sistema_autonomia
        )

    def calcular_parametros(self, nivel_suciedad, nivel_bateria):
        """Devuelve velocidad y potencia en el intervalo 0–100."""

        if not 0 <= nivel_suciedad <= 100:
            raise ValueError(
                "El nivel de suciedad debe estar entre 0 y 100"
            )

        if not 0 <= nivel_bateria <= 100:
            raise ValueError(
                "El nivel de batería debe estar entre 0 y 100"
            )

        self.simulador.input["suciedad"] = nivel_suciedad
        self.simulador.input["bateria"] = nivel_bateria

        self.simulador.compute()

        velocidad = self.simulador.output["velocidad"]
        potencia = self.simulador.output["potencia"]

        return velocidad, potencia

    def calcular_velocidad(self, nivel_suciedad, nivel_bateria):
        """Interfaz compatible para consultar únicamente la velocidad."""

        velocidad, _ = self.calcular_parametros(
            nivel_suciedad,
            nivel_bateria
        )

        return velocidad

    def calcular_urgencia_regreso(
        self, nivel_suciedad, nivel_bateria_disponible
    ):
        """Devuelve urgencia de regreso en el intervalo 0–100."""

        if not 0 <= nivel_suciedad <= 100:
            raise ValueError("Suciedad fuera de rango")

        if not 0 <= nivel_bateria_disponible <= 100:
            raise ValueError("Batería disponible fuera de rango")

        self.simulador_autonomia.input["suciedad"] = nivel_suciedad

        self.simulador_autonomia.input["bateria_disponible"] = (
            nivel_bateria_disponible
        )

        self.simulador_autonomia.compute()

        return float(
            self.simulador_autonomia.output["urgencia_regreso"]
        )
