"""Distribución gráfica de zonas. Cada coordenada entera es el centro de una celda."""
from collections import defaultdict, deque
from dataclasses import dataclass

LADOS = ((1, 0), (0, 1), (-1, 0), (0, -1))


@dataclass(frozen=True)
class Colocacion:
    x: int = 0
    y: int = 0
    giro: int = 0

    def mundo(self, x, y):
        dx, dy = LADOS[self.giro]
        return self.x + dx*x - dy*y, self.y + dy*x + dx*y


class Plano:
    """Encaja las habitaciones por sus puertas. Admite componentes separados."""

    def __init__(self, vivienda):
        self.zonas = {}
        self.celdas = {}
        self.puertas = defaultdict(list)
        self.enlaces_remotos = set()
        self.locales = {z.nombre: {(c.x, c.y): c for c in z.cuadrantes}
                        for z in vivienda.zonas.values()}
        enlaces = defaultdict(list)
        for origen, destinos in vivienda.conexiones.items():
            enlaces[origen[0]].extend((origen, destino) for destino in destinos)

        for nombre in self.locales:
            if nombre in self.zonas or not self.locales[nombre]:
                continue
            margen = max((x for x, y in self.celdas), default=-3) + 3
            self._colocar(nombre, Colocacion(margen - min(x for x, y in self.locales[nombre])))
            cola = deque([nombre])
            while cola:
                for origen, destino in enlaces[cola.popleft()]:
                    otra = destino[0]
                    if otra in self.zonas:
                        continue
                    colocacion = self._encajar(origen, destino)
                    if colocacion:
                        self._colocar(otra, colocacion)
                        cola.append(otra)

        # Un enlace que no encaje en planta conserva su identificador en ambos extremos.
        numero = 0
        for origen, destinos in vivienda.conexiones.items():
            for destino in destinos:
                if origen >= destino:
                    continue
                numero += 1
                for a, b in ((origen, destino), (destino, origen)):
                    x, y = self.mundo(*a)
                    bx, by = self.mundo(*b)
                    bordes = list(self._bordes(a))
                    if abs(x-bx) + abs(y-by) != 1:
                        libres = [d for d in bordes if (x+d[0], y+d[1]) not in self.celdas]
                        bordes = libres or bordes
                        self.enlaces_remotos.add(numero)
                    lado = max(bordes, key=lambda d: d[0]*(bx-x) + d[1]*(by-y))
                    self.puertas[x, y, lado].append(numero)

    def _colocar(self, nombre, colocacion):
        self.zonas[nombre] = colocacion
        for xy, celda in self.locales[nombre].items():
            self.celdas[colocacion.mundo(*xy)] = celda

    def mundo(self, zona, x, y):
        return self.zonas[zona].mundo(x, y)

    def _bordes(self, punto):
        nombre, x, y = punto
        giro = self.zonas[nombre].giro
        for i, (dx, dy) in enumerate(LADOS):
            if (x + dx, y + dy) not in self.locales[nombre]:
                yield LADOS[(i + giro) % 4]

    def _encajar(self, origen, destino):
        x, y = self.mundo(*origen)
        nombre, u, v = destino
        locales = self.locales[nombre]
        for giro in range(4):
            rx, ry = Colocacion(giro=giro).mundo(u, v)
            for dx, dy in self._bordes(origen):
                candidato = Colocacion(x + dx - rx, y + dy - ry, giro)
                if all(candidato.mundo(*p) not in self.celdas for p in locales):
                    return candidato
        return None


class Proyeccion:
    """Escala uniforme, ejes 2:1 y altura expresada en unidades de celda."""

    def __init__(self, plano, tamano, zoom):
        centros = [(x-y, (x+y)/2) for x, y in plano.celdas] or [(0, 0)]
        xs, ys = zip(*centros)
        izq, der = min(xs) - 1.15, max(xs) + 1.15
        arriba, abajo = min(ys) - 1.95, max(ys) + 1.05
        w, h = tamano
        self.escala = min((w-32)/(der-izq), (h-32)/(abajo-arriba), 84) * zoom
        self.origen = (w/2 - self.escala*(izq+der)/2,
                       h/2 - self.escala*(arriba+abajo)/2)

    def punto(self, x, y, z=0):
        s = self.escala
        return (round(self.origen[0] + (x-y)*s),
                round(self.origen[1] + ((x+y)/2-z)*s))
