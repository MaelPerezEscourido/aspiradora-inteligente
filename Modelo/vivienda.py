from Modelo.zona import Zona
from Modelo.cuadrante import Cuadrante


class Vivienda:

    def __init__(self):
        self.zonas = {}
        self.conexiones = {}

    def agregar_zona(self, nombre, filas, columnas):
        if nombre in self.zonas:
            print(f"La zona {nombre} ya existe.")
            return

        zona = Zona(nombre)

        for y in range(filas):
            for x in range(columnas):
                cuadrante = Cuadrante(
                    x, y, nombre, suciedad=0
                )

                zona.agregar_cuadrante(cuadrante)

        self.zonas[nombre] = zona

    def obtener_cuadrante(self, nombre_zona, x, y):
        if nombre_zona not in self.zonas:
            return None

        for cuadrante in self.zonas[nombre_zona].cuadrantes:
            if cuadrante.x == x and cuadrante.y == y:
                return cuadrante

        return None

    def mostrar_vivienda(self):
        for zona in self.zonas.values():
            print(f"\n--- {zona.nombre.upper()} ---")
            print(f"Suciedad de la zona: {zona.calcular_suciedad():.2f}%")

            for cuadrante in zona.cuadrantes:
                print(cuadrante)

    def obtener_zona(self, nombre):
        return self.zonas.get(nombre)

    def establecer_obstaculo(self, nombre_zona, x, y, obstaculo=True):
        cuadrante = self.obtener_cuadrante(nombre_zona, x, y)

        if cuadrante is None:
            return False

        cuadrante.obstaculo = obstaculo
        return True

    def es_borde(self, nombre_zona, x, y):
        zona = self.obtener_zona(nombre_zona)

        if zona is None or not zona.cuadrantes:
            return False

        if self.obtener_cuadrante(nombre_zona, x, y) is None:
            return False

        max_x = max(c.x for c in zona.cuadrantes)
        max_y = max(c.y for c in zona.cuadrantes)

        return x in (0, max_x) or y in (0, max_y)

    def conectar_zonas(self, zona1, x1, y1, zona2, x2, y2):
        # Las zonas deben ser diferentes
        if zona1 == zona2:
            return False

        origen = (zona1, x1, y1)
        destino = (zona2, x2, y2)

        # Comprobar que ambos cuadrantes existen y son accesibles
        for posicion in (origen, destino):

            cuadrante = self.obtener_cuadrante(*posicion)

            if cuadrante is None or cuadrante.obstaculo:
                return False
            
            if not self.es_borde(*posicion):
                return False
        # Crear una conexión bidireccional
        if destino not in self.conexiones.get(origen, []):

            self.conexiones.setdefault(origen, []).append(destino)
            self.conexiones.setdefault(destino, []).append(origen)

        return True

    def obtener_vecinos(self, zona, x, y):

        actual = self.obtener_cuadrante(zona, x, y)

        if actual is None or actual.obstaculo:
            return []

        # Vecinos dentro de la misma zona
        candidatos = [
            (zona, x + 1, y),
            (zona, x - 1, y),
            (zona, x, y + 1),
            (zona, x, y - 1)
        ]

        # Añadir conexiones con otras zonas
        candidatos += self.conexiones.get((zona, x, y), [])

        vecinos = []

        # Comprobar qué vecinos son accesibles
        for posicion in candidatos:

            cuadrante = self.obtener_cuadrante(*posicion)

            if cuadrante is not None and not cuadrante.obstaculo:
                vecinos.append(posicion)

        return vecinos
