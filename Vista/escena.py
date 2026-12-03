"""Materiales y mobiliario procedurales del diorama, dibujados en coordenadas de celda."""
import math
import random

import pygame

from Modelo.robot import EstadoRobot
from .plano import LADOS, Proyeccion

PAPEL = (244, 242, 232)
MENTA = (79, 212, 178)


def matiz(color, diferencia):
    return tuple(max(0, min(255, canal + diferencia)) for canal in color)


class Pincel:
    """Primitivas locales para construir una pieza con la misma luz y perspectiva."""

    def __init__(self, superficie, centro, escala):
        self.superficie = superficie
        self.cx, self.cy = centro
        self.s = escala

    def punto(self, x, y, z=0):
        return round(self.cx + (x-y)*self.s), round(self.cy + ((x+y)/2-z)*self.s)

    def poligono(self, color, *vertices):
        pygame.draw.polygon(self.superficie, color, [self.punto(*v) for v in vertices])

    def linea(self, color, a, b, grosor=1):
        pygame.draw.line(self.superficie, color, self.punto(*a), self.punto(*b), grosor)

    def tapa(self, color, x, y, u, v, z=0):
        self.poligono(color, (x, y, z), (u, y, z), (u, v, z), (x, v, z))

    def caja(self, x, y, u, v, bajo, alto, color):
        self.poligono(matiz(color, -47), (u, y, bajo), (u, v, bajo), (u, v, alto), (u, y, alto))
        self.poligono(matiz(color, -25), (x, v, bajo), (u, v, bajo), (u, v, alto), (x, v, alto))
        self.tapa(color, x, y, u, v, alto)

    def ovalo(self, color, centro, ancho, alto):
        rect = pygame.Rect(0, 0, max(1, round(ancho*self.s)), max(1, round(alto*self.s)))
        rect.center = self.punto(*centro)
        pygame.draw.ellipse(self.superficie, color, rect)


def suelo(p, x, y, estilo):
    """Juntas trabadas en la madera y baldosas de dos tonos en la cocina."""
    if estilo == 1:
        p.tapa((213, 213, 191), -.5, -.5, .5, .5)
        for i in range(2):
            for j in range(2):
                u, v = (i-1)/2, (j-1)/2
                color = (141, 174, 160) if i == j else (224, 225, 203)
                p.tapa(color, u+.015, v+.015, u+.495, v+.495)
        return
    madera = (220, 183, 139) if estilo == 0 else (193, 159, 126)
    for fila in range(4):
        v = -.5 + fila/4
        inicio = x - .5
        desfase = ((y*4+fila)*.73) % 2.4
        while inicio < x+.4999:
            tabla = math.floor((inicio+desfase+.0001)/2.4)
            fin = min(x+.5, (tabla+1)*2.4-desfase)
            color = matiz(madera, ((tabla*7+y*13+fila*5) % 19)-9)
            p.tapa(color, inicio-x, v, fin-x, v+.25)
            p.linea(matiz(color, -18), (inicio-x, v), (fin-x, v))
            if fin < x+.4999:
                p.linea(matiz(color, -22), (fin-x, v), (fin-x, v+.25))
            inicio = fin
        # Dos trazos cortos de veta, independientes de la suciedad.
        u = -.39 + ((x*13+y*3+fila*11) % 15)/48
        p.linea(matiz(madera, -11), (u, v+.09), (u+.23, v+.095))


def pared(p, lado, compartida, puerta, indice):
    dx, dy = lado
    fondo = dx+dy < 0 and not compartida
    alto = 1.26 if fondo else .105
    yeso = (198, 208, 185) if dx else (229, 220, 197)
    madera = (99, 119, 105)

    def franja(a, b, base, cima, color, ancho=.06):
        # El paramento se retranquea dentro de su propia celda.
        extremo = (dx or dy)*.5
        interior = extremo - (dx or dy)*ancho
        i, j = sorted((interior, extremo))
        if dx:
            p.caja(i, a, j, b, base, cima, color)
        else:
            p.caja(a, i, b, j, base, cima, color)

    if puerta:
        franja(-.48, .48, .005, .026, (189, 142, 76), .12)
        altura_marco = 1.06 if compartida else max(1.06, alto)
        for a, b in ((-.5, -.41), (.41, .5)):
            franja(a, b, 0, altura_marco, (166, 125, 86), .09)
        franja(-.5, .5, altura_marco-.10, altura_marco, (208, 167, 118), .09)
        return
    franja(-.5, .5, 0, alto, yeso)
    franja(-.5, .5, 0, min(.22, alto), madera, .075)
    franja(-.5, .5, alto, alto+.045, (241, 231, 205), .075)
    if not fondo:
        return
    franja(-.5, .5, .20, .25, (186, 183, 151), .085)
    if not dx and indice % 6 in (2, 3, 4):
        # Carpintería, cristales, reflejos y alféizar.
        franja(-.49, .49, .39, 1.13, (93, 112, 103), .077)
        franja(-.44, .44, .44, 1.08, (160, 202, 202), .082)
        franja(-.44, .44, .44, .56, (130, 170, 160), .084)
        franja(-.44, .44, .76, .79, (240, 233, 206), .09)
        franja(-.025, .025, .44, 1.08, (240, 233, 206), .092)
        franja(-.49, .49, .35, .41, (221, 193, 151), .14)
    elif dx and indice % 5 in (2, 3):
        franja(-.30, .30, .42, 1.02, (125, 91, 67), .08)
        franja(-.26, .26, .46, .98, (248, 231, 195), .09)
        # Estampa de paisaje en el plano del marco.
        p.poligono((194, 116, 77), (-.397, -.19, .54), (-.397, .03, .87), (-.397, .21, .54))
        p.poligono((100, 145, 127), (-.395, -.21, .53), (-.395, .12, .76), (-.395, .22, .53))


def sillon(p, tela):
    for x in (-.30, .24):
        for y in (-.27, .23):
            p.caja(x, y, x+.08, y+.08, 0, .18, (128, 93, 68))
    p.caja(-.40, -.32, .40, .35, .14, .37, tela)
    p.caja(-.39, -.36, .39, -.22, .29, .79, matiz(tela, 8))
    p.caja(-.29, -.21, .29, .32, .36, .46, matiz(tela, 22))
    for x in (-.40, .29):
        p.caja(x, -.25, x+.11, .33, .34, .58, matiz(tela, 5))
    p.caja(-.23, -.22, .04, -.10, .45, .70, (237, 199, 144))


def aparador(p):
    p.caja(-.38, -.23, .38, .23, .02, .12, (99, 75, 58))
    p.caja(-.43, -.27, .43, .28, .12, .68, (178, 135, 95))
    for x in (-.40, .01):
        p.caja(x, .28, x+.38, .30, .16, .64, (166, 119, 81))
        p.caja(x+.15, .30, x+.25, .32, .49, .52, (233, 196, 128))
    p.caja(-.45, -.29, .45, .32, .68, .74, (211, 165, 116))
    for i, color in enumerate(((77, 117, 118), (218, 180, 118), (159, 90, 67))):
        p.caja(-.30+i*.018, -.09, .04+i*.018, .15, .74+i*.05, .79+i*.05, color)


def mesa(p):
    for x in (-.35, .29):
        for y in (-.24, .18):
            p.caja(x, y, x+.065, y+.065, .01, .38, (125, 92, 67))
    p.caja(-.44, -.31, .44, .31, .38, .45, (186, 139, 94))
    p.caja(-.31, -.16, .02, .10, .45, .49, (85, 125, 122))
    p.caja(-.27, -.12, .04, .13, .49, .52, (233, 206, 166))
    p.ovalo((235, 230, 206), (.22, -.02, .54), .24, .16)
    p.ovalo((112, 83, 60), (.22, -.02, .58), .16, .07)


def lampara(p):
    p.ovalo((125, 97, 66), (0, 0, .035), .60, .30)
    p.caja(-.025, -.025, .025, .025, .04, .93, (196, 152, 86))
    p.poligono((224, 193, 139), (-.22, .22, .85), (.22, -.22, .85),
               (.13, -.13, 1.21), (-.13, .13, 1.21))
    p.ovalo((239, 209, 157), (0, 0, .85), .88, .31)
    p.ovalo((250, 229, 184), (0, 0, 1.21), .52, .23)


def planta(p):
    p.ovalo((145, 88, 63), (0, 0, .045), .60, .18)
    p.poligono((185, 112, 78), (-.15, .15, .045), (.15, -.15, .045),
               (.20, -.20, .46), (-.20, .20, .46))
    p.poligono((165, 98, 70), (.03, -.03, .045), (.15, -.15, .045),
               (.20, -.20, .46), (.04, -.04, .46))
    p.ovalo((218, 145, 100), (0, 0, .46), .84, .34)
    p.ovalo((86, 75, 52), (0, 0, .47), .68, .24)
    hojas = ((79, 123, 92), (112, 157, 107), (55, 110, 85), (143, 169, 108))
    for i in range(11):
        angulo = i*2.39
        x, y = math.cos(angulo)*.36, math.sin(angulo)*.36
        z = .83 + (i % 4)*.11
        p.poligono(hojas[i % 4], (0, 0, .47), (x*.47-y*.27, y*.47+x*.27, z-.1),
                   (x, y, z), (x*.55+y*.25, y*.55-x*.25, z-.15))
        p.linea((102, 143, 93), (0, 0, .47), (x, y, z))


def estacion(p):
    p.caja(-.37, -.41, .36, .28, 0, .045, (115, 145, 137))
    p.caja(-.38, -.42, .37, -.28, .04, .44, (69, 89, 84))
    p.caja(-.39, -.43, .38, -.27, .44, .50, (216, 222, 203))
    p.caja(-.24, -.28, .23, -.26, .29, .36, (67, 87, 81))
    p.caja(-.11, -.26, .10, -.25, .31, .34, MENTA)
    for x in (-.19, .13):
        p.tapa((213, 182, 118), x, -.17, x+.06, -.06, .048)
    p.poligono((225, 233, 205), (.03, -.045, .05), (-.12, .075, .05), (-.015, .075, .05),
               (-.075, .20, .05), (.15, .035, .05), (.04, .045, .05))


class Escena:
    """Prepara el decorado estático una vez por escala y compone las capas móviles."""

    def __init__(self, plano, tamano, cargador, zoom=1):
        self.plano = plano
        self.proyeccion = Proyeccion(plano, tamano, zoom)
        self.objetos = []
        self.motas = {}
        self.etiquetas = {}
        self.suelos = []
        self.sombras = []
        self.luces = []
        self.centros = {}
        self.rejilla = []
        self.estilos = {}
        for i, nombre in enumerate(plano.zonas):
            self.estilos[nombre] = 1 if nombre.casefold() == "cocina" else i % 3
        base = (cargador.zona, cargador.x, cargador.y)
        cantidad_muebles = 0
        for (x, y), c in sorted(plano.celdas.items(), key=lambda item: sum(item[0])):
            estilo = self.estilos[c.zona]
            centro = self.proyeccion.punto(x, y)
            self.centros[x, y] = centro
            semilla = random.Random(731*x + 179*y)
            self.motas[x, y] = [(semilla.uniform(-.38, .38), semilla.uniform(-.38, .38),
                                 semilla.uniform(.027, .056)) for _ in range(12)]
            bordes = []
            for lado in LADOS:
                dx, dy = lado
                vecino = plano.celdas.get((x+dx, y+dy))
                if vecino and vecino.zona == c.zona:
                    continue
                puerta = plano.puertas.get((x, y, lado))
                if vecino and dx+dy < 0 and not puerta:
                    continue
                if vecino and dx+dy < 0 and plano.puertas.get((x+dx, y+dy, (-dx, -dy))) == puerta:
                    continue
                self._objeto(x, y, (dx+dy)*.51, pared, lado, bool(vecino), puerta, y if dx else x)
                if puerta and plano.enlaces_remotos.intersection(puerta):
                    self.etiquetas[x+dx*.42, y+dy*.42] = "/".join(map(str, puerta))
                if not vecino:
                    bordes.append(lado)
                    if lado == (0, -1) and x % 6 in (2, 3, 4) and not puerta:
                        self.luces.append(centro)
            self.suelos.append((x, y, estilo, bordes))
            self.rejilla.append([self.proyeccion.punto(x+a, y+b) for a, b in
                                ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))])
            if c.obstaculo:
                muebles = ((aparador, ()), (planta, ()), (sillon, ((192, 119, 87),)),
                           (sillon, ((109, 150, 134),)), (mesa, ()), (lampara, ()))
                funcion, args = muebles[cantidad_muebles % len(muebles)]
                self._objeto(x, y, .06, funcion, *args)
                self.sombras.append(self.proyeccion.punto(x+.055, y+.035))
                cantidad_muebles += 1
            if (c.zona, c.x, c.y) == base:
                self._objeto(x, y, -.21, estacion)
        self.objetos.sort(key=lambda obj: obj[0])
        self.fondo = None
        self.clave_fondo = None

    @staticmethod
    def _baldosa(p, x, y, estilo, bordes):
        for dx, dy in bordes:
            if dx == 1:
                p.poligono((125, 107, 86), (.5, -.5), (.5, .5), (.5, .5, -.23), (.5, -.5, -.23))
            elif dy == 1:
                p.poligono((159, 140, 112), (-.5, .5), (.5, .5), (.5, .5, -.23), (-.5, .5, -.23))
        suelo(p, x, y, estilo)

    def _pieza(self, x, y, funcion, *args):
        # Supermuestreo y recorte para guardar sólo los píxeles de la pieza.
        s = self.proyeccion.escala
        ancho, alto = math.ceil(s*2.4)+4, math.ceil(s*3)+4
        ancla = (ancho//2, round(alto*.69))
        grande = pygame.Surface((ancho*2, alto*2), pygame.SRCALPHA)
        funcion(Pincel(grande, (ancla[0]*2, ancla[1]*2), 2*s), *args)
        imagen = pygame.transform.smoothscale(grande, (ancho, alto))
        caja = imagen.get_bounding_rect()
        cx, cy = self.proyeccion.punto(x, y)
        return imagen.subsurface(caja).copy(), (cx-ancla[0]+caja.x, cy-ancla[1]+caja.y)

    def _objeto(self, x, y, profundidad, funcion, *args):
        self.objetos.append((x+y+profundidad, self._pieza(x, y, funcion, *args)))

    def _preparar_fondo(self, tamano, desplazamiento, cuadricula):
        self.fondo = pygame.Surface(tamano)
        self.fondo.fill(PAPEL)
        ox, oy = desplazamiento
        for x in range(ox % 18, tamano[0], 18):
            for y in range(oy % 18, tamano[1], 18):
                self.fondo.set_at((x, y), (218, 218, 204))
        s = self.proyeccion.escala
        for puntos in self.rejilla:
            pygame.draw.polygon(self.fondo, (219, 215, 198),
                                [(x+ox+round(s*.13), y+oy+round(s*.37)) for x, y in puntos])
        for x, y, estilo, bordes in self.suelos:
            cx, cy = self.centros[x, y]
            self._baldosa(Pincel(self.fondo, (cx+ox, cy+oy), s), x, y, estilo, bordes)
        luz = pygame.Surface(tamano, pygame.SRCALPHA)
        for x, y in self.luces:
            p = Pincel(luz, (x+ox, y+oy), s)
            for u in (-.43, .04):
                for v in (-.38, .05):
                    p.poligono((255, 242, 188, 64), (u, v), (u+.34, v),
                               (u+.29, v+.32), (u-.05, v+.32))
        self.fondo.blit(luz, (0, 0))
        if cuadricula:
            for puntos in self.rejilla:
                pygame.draw.aalines(self.fondo, (150, 126, 96), True, [(x+ox, y+oy) for x, y in puntos])
        for x, y in self.sombras:
            p = Pincel(self.fondo, (x+ox, y+oy), s)
            p.ovalo((194, 164, 123), (.03, 0), 1.12, .43)
            p.ovalo((177, 147, 111), (0, 0), .90, .33)

    def dibujar(self, superficie, area, desplazamiento, cuadricula, numeros, ruta,
                posicion, dibujar_robot, fuente):
        clave = (area.size, desplazamiento, cuadricula)
        if clave != self.clave_fondo:
            self._preparar_fondo(*clave)
            self.clave_fondo = clave
        superficie.blit(self.fondo, area)
        ox, oy = area.x+desplazamiento[0], area.y+desplazamiento[1]
        s = self.proyeccion.escala
        for xy, c in self.plano.celdas.items():
            if c.obstaculo:
                continue
            x, y = self.centros[xy]
            p = Pincel(superficie, (x+ox, y+oy), s)
            intensidad = c.suciedad / 100
            for i, (u, v, r) in enumerate(self.motas[xy][:math.ceil(12*intensidad)]):
                fraccion = min(1, 12*intensidad-i)
                tono = matiz((138, 106, 75), round(20*(1-fraccion)) + (i%3)*7)
                p.ovalo(tono, (u, v), r*2.4*fraccion, r*1.25*fraccion)
            if numeros:
                texto = fuente.render(f"{c.suciedad:.0f}%", True, (54, 57, 48), (241, 232, 210))
                superficie.blit(texto, texto.get_rect(center=p.punto(0, .23)))
        if ruta and posicion:
            anterior = posicion
            for paso in ruta:
                # Dos puertas remotas se marcan por separado, sin cruzar otras zonas.
                if math.dist(anterior, paso) <= 1.01:
                    for i in range(1, 6):
                        u, v = (a+(b-a)*i/5 for a, b in zip(anterior, paso))
                        px, py = self.proyeccion.punto(u, v)
                        pygame.draw.circle(superficie, (45, 108, 97), (ox+px, oy+py), max(1, round(s*.045)))
                anterior = paso
            px, py = self.proyeccion.punto(*ruta[-1])
            pygame.draw.circle(superficie, (45, 108, 97), (ox+px, oy+py), max(3, round(s*.1)), 2)
        robot_pendiente = posicion is not None
        for profundidad, (imagen, (x, y)) in self.objetos:
            if robot_pendiente and profundidad > sum(posicion):
                self._dibujar_robot(superficie, posicion, ox, oy, dibujar_robot)
                robot_pendiente = False
            superficie.blit(imagen, (x+ox, y+oy))
        if robot_pendiente:
            self._dibujar_robot(superficie, posicion, ox, oy, dibujar_robot)
        for (x, y), numero in self.etiquetas.items():
            px, py = self.proyeccion.punto(x, y, .8)
            superficie.blit(fuente.render(numero, True, (59, 66, 54), PAPEL), (ox+px, oy+py))

    def _dibujar_robot(self, superficie, posicion, ox, oy, dibujar_robot):
        px, py = self.proyeccion.punto(*posicion)
        dibujar_robot(superficie, (ox+px, oy+py), max(4, round(self.proyeccion.escala*.47)))


def aspiradora(superficie, centro, radio, rumbo, potencia, estado, fase):
    x, y = centro
    def disco(color, dx, dy, ancho, alto):
        rect = pygame.Rect(0, 0, max(1, round(ancho*radio)), max(1, round(alto*radio)))
        rect.center = round(x+dx*radio), round(y+dy*radio)
        pygame.draw.ellipse(superficie, color, rect)
    disco((145, 129, 106), .10, .13, 2.1, 1.05)
    if potencia > 0:
        for i in range(8):
            a = i*math.tau/8 + .15*fase
            distancia = 1.6 - .7*((fase/math.pi+i*.37) % 1)
            disco(MENTA, distancia*math.cos(a), distancia*.52*math.sin(a), .15, .10)
    disco((43, 61, 58), 0, -.12, 2, 1.05)
    disco((82, 103, 99), 0, -.22, 2, 1.05)
    disco((221, 229, 217), 0, -.33, 1.97, 1.06)
    disco((249, 249, 233), -.025, -.37, 1.77, .90)
    disco((111, 131, 118), -.12, -.38, .67, .40)
    disco((204, 216, 200), -.12, -.45, .63, .36)
    disco((39, 93, 82), -.12, -.47, .40, .22)
    disco((37, 89, 83), .74*math.cos(rumbo), -.32+.37*math.sin(rumbo), .25, .16)
    if estado == EstadoRobot.CARGAR:
        brillo = round(20*math.sin(fase))
        color = matiz((231, 190, 96), brillo)
        disco((62, 78, 64), 0, -1.03, .82, .83)
        vertices = ((.06, -1.36), (-.21, -.98), (-.02, -.98), (-.09, -.72), (.21, -1.10), (.02, -1.10))
        pygame.draw.polygon(superficie, color, [(x+u*radio, y+v*radio) for u, v in vertices])
