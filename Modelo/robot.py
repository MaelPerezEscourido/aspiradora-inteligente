from enum import Enum


class EstadoRobot(Enum):

    BUSCAR_ZONA = "Buscar zona"
    NAVEGAR = "Navegar"
    EVALUAR_BATERIA = "Evaluar batería"
    LIMPIAR = "Limpiar"
    REGRESAR_BASE = "Regresar a base"
    CARGAR = "Cargar"
    FINALIZADO = "Finalizado"
    ERROR = "Error"


class Robot:

    def __init__(self, bateria=100):
        self.estado = EstadoRobot.BUSCAR_ZONA
        self.bateria = max(0, min(100, bateria))
        self.zona_actual = None
        self.x = 0
        self.y = 0
        self.pos_x = 0.0
        self.pos_y = 0.0
        self.velocidad = 0
        self.potencia = 0
        self.suciedad_detectada = {}
        self.zona_limpieza = None
        # Objetivos completados durante la pasada actual
        self.objetivos_pasada = set()
        # Sentido del recorrido de cobertura
        self.sentido_pasada = 1
        # Objetivo pendiente antes de regresar al cargador
        self.objetivo_pendiente = None
        # Número de pasada en la habitación actual
        self.numero_pasada = 1

    def actualizar_posicion(self, zona, x, y):
        self.zona_actual = zona
        self.x = x
        self.y = y

        self.pos_x = float(x)
        self.pos_y = float(y)

    def consumir_bateria(self, cantidad):
        if cantidad < 0:
            return False

        self.bateria = max(0, self.bateria - cantidad)
        return True

    def obtener_bateria(self):
        return self.bateria

    def recargar_bateria(self):
        self.bateria = 100

    def moverse(self, zona, x, y):
        self.actualizar_posicion(zona, x, y)

    def obtener_cuadrante_actual(self, vivienda):
        return vivienda.obtener_cuadrante(
            self.zona_actual,
            self.x,
            self.y
        )

    def establecer_velocidad(self, velocidad):
        if not 0 <= velocidad <= 100:
            return False

        self.velocidad = velocidad
        return True

    def establecer_potencia(self, potencia):
        if not 0 <= potencia <= 100:
            return False

        self.potencia = potencia
        return True
