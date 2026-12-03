"""Temporización de la simulación, sin dependencias gráficas."""

from Modelo.robot import EstadoRobot


class Reproductor:
    MULTIPLICADORES = (0.25, 0.5, 1, 2, 4)
    INTERVALO = 1 / 15

    def __init__(self, crear_escenario):
        self.crear_escenario = crear_escenario
        self.generador = None
        self.reiniciar()

    def reiniciar(self):
        self.cerrar()
        self.vivienda, self.robot, self.cargador, self.controlador = self.crear_escenario()
        self.estado = "Preparado"
        self.multiplicador = 1
        self.pendiente = self.INTERVALO

    def iniciar(self):
        if self.estado == "Preparado":
            self.generador = self.controlador.iterar_limpieza(
                self.robot, self.vivienda, self.cargador)
            self.estado = "Ejecutando"

    def pausar(self):
        if self.estado == "Ejecutando":
            self.estado = "Pausado"

    def reanudar(self):
        if self.estado == "Pausado":
            self.estado = "Ejecutando"

    def cambiar_velocidad(self, direccion):
        indice = self.MULTIPLICADORES.index(self.multiplicador)
        indice = max(0, min(len(self.MULTIPLICADORES) - 1, indice + direccion))
        self.multiplicador = self.MULTIPLICADORES[indice]

    def aplicar_accion(self, accion):
        if accion == "alternar":
            accion = {"Preparado": "iniciar", "Ejecutando": "pausar",
                      "Pausado": "reanudar"}.get(self.estado)
        acciones = {"iniciar": self.iniciar, "pausar": self.pausar,
                    "reanudar": self.reanudar, "reiniciar": self.reiniciar,
                    "mas": lambda: self.cambiar_velocidad(1),
                    "menos": lambda: self.cambiar_velocidad(-1)}
        if accion in acciones:
            acciones[accion]()

    def actualizar(self, segundos):
        """Avanza como máximo una vez; descarta retrasos, no estados del modelo."""
        if self.estado != "Ejecutando":
            return
        self.pendiente -= max(0, segundos) * self.multiplicador
        if self.pendiente > 1e-9:
            return
        try:
            estado = next(self.generador)
        except StopIteration:
            self.estado = "Finalizado" if self.robot.estado == EstadoRobot.FINALIZADO else "Error"
            self.cerrar()
            return
        except Exception:
            self.estado = "Error"
            self.cerrar()
            raise
        # Conserva la fracción de intervalo para evitar deriva por el redondeo
        # del reloj, pero nunca acumula pasos atrasados para ejecutarlos en bloque.
        resto = max(0, -self.pendiente) % self.INTERVALO
        self.pendiente = 1.0 if estado == EstadoRobot.CARGAR else self.INTERVALO - resto
        if estado in (EstadoRobot.FINALIZADO, EstadoRobot.ERROR):
            self.estado = "Finalizado" if estado == EstadoRobot.FINALIZADO else "Error"
            self.cerrar()

    def cerrar(self):
        generador, self.generador = self.generador, None
        if generador is not None:
            generador.close()
        if getattr(self, "estado", None) in ("Ejecutando", "Pausado"):
            self.estado = "Cerrado"
