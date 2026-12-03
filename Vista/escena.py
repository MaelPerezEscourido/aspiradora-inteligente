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
    if estilo == 3:
        color = (143, 158, 173)
        p.tapa(color, -.5, -.5, .5, .5)

        # Textura de fibras de la moqueta
        semilla = random.Random(x * 731 + y * 179)

        for _ in range(65):
            u = semilla.uniform(-.46, .46)
            v = semilla.uniform(-.46, .46)

            tono = matiz(color, semilla.randint(-18, 18))
            p.linea(tono, (u, v), (u + .025, v + .015))

        return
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

def mueble_tv(p):
    # Estructura inferior de madera
    p.caja(-.43, -1.90, .43, 1.90, .05, .48, (163, 115, 77))

    # Encimera
    p.caja(-.46, -1.94, .46, 1.94, .48, .55, (193, 149, 101))

    # Puertas y tiradores
    for y in (-1.84, -.92, .02, .94):
        p.caja(.43, y, .46, y+.84, .10, .43, (185, 143, 101))
        p.caja(.46, y+.30, .49, y+.54, .34, .38, (109, 84, 61))

    # Base de la televisión
    p.caja(-.24, -.55, .25, .55, .55, .60, (51, 61, 60))

    # Soporte
    p.caja(-.19, -.10, -.08, .10, .60, .76, (51, 61, 60))

    # Marco de la televisión
    p.caja(-.28, -1.15, -.17, 1.15, .72, 1.92, (35, 44, 46))

    # Pantalla
    p.caja(-.17, -1.08, -.15, 1.08, .79, 1.85, (115, 163, 181))

    # Paisaje dentro de la pantalla
    p.poligono((225, 175, 125),
               (-.148, -1.08, .79),
               (-.148, -.40, 1.45),
               (-.148, .35, .79))

    p.poligono((77, 117, 113),
               (-.147, -.30, .79),
               (-.147, .45, 1.55),
               (-.147, 1.08, .79))

    # Libros decorativos
    for i, color in enumerate([(91, 128, 116),
                               (184, 112, 78),
                               (226, 205, 168)]):
        p.caja(-.30, -1.78+i*.12,
               .02, -1.69+i*.12,
               .55, .86, color)

    # Pequeña decoración
    p.ovalo((228, 213, 176), (0, 1.55, .58), .35, .18)
    p.caja(-.09, 1.46, .09, 1.64, .58, .85, (228, 213, 176))

def sofa_l(p):
    beige = (221, 207, 183)
    cojin = (237, 224, 203)

    # Estructura principal
    p.caja(-.43, -1.94, .43, 1.94, .08, .36, beige)

    # Extensión chaise longue
    p.caja(-1.43, 1.02, -.43, 1.94, .08, .36, beige)

    # Respaldo orientado hacia la televisión
    p.caja(.26, -1.94, .43, 1.94, .34, .94, beige)

    # Cojines de los asientos
    for y in (-1.78, -.84, .10):
        p.caja(-.40, y, .24, y+.88, .36, .51, cojin)

    # Cojín alargado del chaise longue
    p.caja(-1.39, 1.04, .24, 1.78, .36, .51, cojin)

    # Reposabrazos
    p.caja(-.43, -1.94, .43, -1.80, .36, .72, beige)
    p.caja(-.43, 1.80, .43, 1.94, .36, .72, beige)

    # Cojines decorativos
    for y, color in [
        (-1.40, (181, 111, 75)),
        (-.45, (126, 151, 115)),
        (.50, (181, 111, 75)),
        (1.35, (126, 151, 115))
    ]:
        p.caja(.06, y-.18, .24, y+.18, .51, .85, color)

    # Manta decorativa sobre el chaise longue
    p.caja(-1.25, 1.06, -.96, 1.76, .51, .55, (181, 185, 157))

    for x in (-1.22, -1.14, -1.06, -.98):
        p.linea((153, 160, 133),
                (x, 1.08, .555),
                (x, 1.74, .555))

def mesa_centro(p):
    # Patas de madera
    for x in (-.32, .24):
        for y in (-.80, .72):
            p.caja(x, y, x+.08, y+.08, 0, .38, (125, 87, 56))

    # Estante inferior
    p.caja(-.32, -.82, .32, .82, .10, .16, (170, 123, 81))

    # Tablero superior
    p.caja(-.42, -.93, .42, .93, .38, .47, (187, 139, 94))

    # Libros
    p.caja(-.28, -.75, .10, -.30, .47, .52, (93, 132, 119))
    p.caja(-.25, -.72, .08, -.34, .52, .57, (227, 210, 178))

    # Vela decorativa
    p.caja(.05, .40, .23, .58, .47, .64, (239, 218, 175))
    p.linea((85, 68, 49), (.14, .49, .64), (.14, .49, .68))

    # Jarrón
    p.caja(-.17, -.12, .09, .12, .47, .76, (193, 205, 190))

    # Flores
    for i in range(5):
        a = i * math.tau / 5
        x = -.04 + math.cos(a) * .17
        y = math.sin(a) * .17

        p.linea((92, 130, 77), (-.04, 0, .70), (x, y, .99), 2)
        p.ovalo((245, 237, 211), (x, y, .99), .16, .11)

def mesa_auxiliar(p):
    # Base cilíndrica de madera
    for i in range(18):
        z = i * .025
        p.ovalo((153, 111, 73), (0, 0, z), .80, .40)

    # Tablero circular
    p.ovalo((140, 99, 65), (0, 0, .45), 1.02, .51)
    p.ovalo((194, 147, 99), (0, 0, .49), 1.02, .51)

    # Libro decorativo
    p.caja(-.22, -.18, .10, .16, .49, .54, (221, 211, 185))

    # Maceta pequeña
    p.caja(.04, -.12, .22, .06, .54, .71, (213, 203, 181))

    # Hojas
    for i in range(7):
        a = i * math.tau / 7
        x = .13 + math.cos(a) * .20
        y = -.03 + math.sin(a) * .20

        p.poligono(
            (89, 135, 94),
            (.13, -.03, .71),
            (x, y, .84),
            (x+.04, y+.04, .75)
        )

def alfombra_salon(p):
    base = (214, 206, 178)
    borde = (108, 142, 122)
    detalle = (233, 228, 210)

    # Base de la alfombra
    p.tapa(base, -.48, -.48, .48, .48, .008)

    # Borde
    p.tapa(borde, -.48, -.48, .48, -.38, .010)   # arriba
    p.tapa(borde, -.48, .38, .48, .48, .010)     # abajo
    p.tapa(borde, -.48, -.38, -.38, .38, .010)   # izquierda
    p.tapa(borde, .38, -.38, .48, .38, .010)     # derecha

    # Centro claro
    p.tapa(detalle, -.34, -.34, .34, .34, .011)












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














def fregadero(p):
    # Mueble inferior
    p.caja(-.43, -.40, .43, .40, 0, .66, (166, 183, 170))

    # Puertas y tiradores
    for x in (-.40, .02):
        p.caja(x, .40, x+.38, .42, .08, .60, (187, 199, 186))
        p.caja(x+.12, .42, x+.25, .45, .49, .53, (113, 127, 123))

    # Encimera
    p.caja(-.46, -.43, .46, .43, .66, .73, (225, 222, 207))

    # Pila del fregadero
    p.tapa((158, 177, 180), -.34, -.25, .25, .25, .735)
    p.tapa((91, 116, 121), -.28, -.19, .19, .19, .74)
    p.ovalo((190, 202, 202), (-.03, 0, .745), .10, .05)

    # Grifo
    p.caja(-.035, -.32, .035, -.25, .73, 1.02, (175, 190, 190))
    p.caja(-.035, -.30, .035, -.10, .98, 1.04, (175, 190, 190))
    p.caja(-.035, -.15, .035, -.09, .90, 1.02, (175, 190, 190))

def vitroceramica(p):
    # Mueble inferior
    p.caja(-.43, -.40, .43, .40, 0, .66, (166, 183, 170))

    # Horno
    p.caja(-.36, .40, .36, .43, .10, .60, (91, 101, 100))
    p.caja(-.29, .43, .29, .45, .16, .43, (47, 57, 59))
    p.caja(-.27, .45, .27, .48, .48, .53, (189, 199, 195))

    # Encimera
    p.caja(-.46, -.43, .46, .43, .66, .73, (225, 222, 207))

    # Placa de vitrocerámica
    p.tapa((42, 49, 50), -.36, -.34, .36, .34, .74)

    # Cuatro zonas de cocción
    for x in (-.18, .18):
        for y in (-.17, .17):
            p.ovalo((119, 130, 130), (x, y, .745), .29, .14)
            p.ovalo((42, 49, 50), (x, y, .746), .24, .10)

    # Campana extractora
    p.caja(-.36, -.40, .36, .12, 1.35, 1.48, (167, 181, 178))
    p.caja(-.13, -.39, .13, -.15, 1.48, 1.85, (187, 198, 194))

def nevera(p):
    # Cuerpo principal
    p.caja(-.40, -.40, .40, .40, 0, 1.55, (222, 225, 215))

    # Puerta inferior
    p.caja(-.38, .40, .38, .44, .06, 1.02, (235, 237, 228))

    # Puerta superior
    p.caja(-.38, .40, .38, .44, 1.05, 1.52, (235, 237, 228))

    # Tiradores
    p.caja(-.28, .44, -.22, .48, .67, .94, (145, 159, 154))
    p.caja(-.28, .44, -.22, .48, 1.12, 1.37, (145, 159, 154))

def mesa_cocina(p):
    # Tablero
    p.caja(-1.10, -.34, .34, .34, .68, .76, (140, 95, 55))
    p.tapa((140, 95, 55), -1.12, -.36, .36, .36, .765)

    # Patas
    patas = [
        (-0.98, -.28),
        (-0.98, .20),
        (0.18, -.28),
        (0.18, .20),
    ]
    for x, y in patas:
        p.caja(x, y, x + .10, y + .08, 0, .68, (95, 65, 40))

    # Detalle decorativo encima
    p.ovalo((205, 190, 165), (-.35, 0, .78), .14, .08)

def cama(p):
    # Patas
    for x in (-.80, .72):
        for y in (-1.25, 1.17):
            p.caja(x, y, x+.08, y+.08, 0, .20, (105, 78, 56))

    # Estructura de madera
    p.caja(-.89, -1.40, .89, 1.40, .18, .38, (167, 126, 87))

    # Cabecero
    p.caja(-.92, -1.43, .92, -1.25, .20, 1.00, (154, 116, 82))

    # Colchón
    p.caja(-.85, -1.24, .85, 1.34, .38, .57, (235, 230, 215))

    # Edredón azul
    p.caja(-.86, -.54, .86, 1.35, .57, .65, (113, 140, 167))

    # Doblez superior del edredón
    p.caja(-.86, -.54, .86, -.35, .65, .69, (176, 195, 209))

    # Almohadas
    for x in (-.76, .06):
        p.caja(x, -1.17, x+.70, -.65, .57, .72, (248, 243, 230))

    # Costuras decorativas
    for x in (-.55, 0, .55):
        p.linea((139, 162, 183),
                (x, -.30, .655),
                (x, 1.28, .655))

def escritorio(p):
    # Patas de madera
    for x in (-.82, .72):
        for y in (-.28, .20):
            p.caja(x, y, x+.10, y+.10, 0, .68, (110, 78, 53))

    # Tablero de madera
    p.caja(-.90, -.37, .90, .37, .68, .77, (157, 111, 73))

    # Cajonera lateral
    p.caja(.45, -.31, .82, .31, .05, .68, (174, 133, 95))

    for z in (.15, .34, .53):
        p.caja(.47, .31, .80, .33, z, z+.12, (188, 145, 105))
        p.caja(.57, .33, .70, .36, z+.05, z+.08, (109, 91, 73))

    # Base y soporte del monitor
    p.caja(-.25, -.28, .25, -.02, .77, .81, (68, 80, 80))
    p.caja(-.05, -.23, .05, -.15, .81, 1.02, (68, 80, 80))

    # Monitor
    p.caja(-.43, -.29, .43, -.20, .98, 1.48, (48, 59, 61))

    # Pantalla
    p.caja(-.39, -.20, .39, -.19, 1.02, 1.44, (102, 151, 164))

    # Detalles de la pantalla
    for z in (1.10, 1.17, 1.24, 1.31):
        p.linea((175, 207, 204),
                (-.30, -.185, z),
                (.14, -.185, z))

    # Teclado
    p.caja(-.34, .06, .23, .23, .77, .80, (65, 75, 75))

    for x in range(10):
        for y in range(3):
            u = -.32 + x*.053
            v = .08 + y*.045
            p.tapa((166, 179, 177), u, v, u+.035, v+.026, .805)

    # Ratón
    p.ovalo((69, 81, 81), (.43, .14, .80), .14, .10)

def silla_oficina(p):
    # Base con ruedas
    for i in range(5):
        angulo = i * math.tau / 5
        x = math.cos(angulo) * .32
        y = math.sin(angulo) * .32

        p.linea((65, 76, 75), (0, 0, .09), (x, y, .09), 3)
        p.ovalo((48, 57, 57), (x, y, .05), .13, .09)

    # Soporte central
    p.caja(-.045, -.045, .045, .045, .08, .42, (109, 120, 118))

    # Asiento
    p.caja(-.30, -.28, .30, .28, .42, .53, (105, 145, 135))

    # Respaldo
    p.caja(-.29, .19, .29, .30, .51, 1.02, (85, 125, 116))
    p.caja(-.24, .16, .24, .19, .58, .96, (118, 157, 146))

    # Reposabrazos
    for x in (-.34, .27):
        p.caja(x, .02, x+.07, .10, .50, .72, (65, 79, 76))
        p.caja(x, -.21, x+.07, .20, .72, .78, (65, 79, 76))    
    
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
            if nombre == "Cocina":
                self.estilos[nombre] = 1
            elif nombre == "Pasillo":
                self.estilos[nombre] = 3
            elif nombre == "Dormitorio":
                self.estilos[nombre] = 2
            else:
                self.estilos[nombre] = i % 3
        base = (cargador.zona, cargador.x, cargador.y)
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
                # Mobiliario del salón
                if c.zona == "Salon":
                    if (c.x, c.y) == (0, 5):
                        self._objeto(x, y-1.5, 1.56, mueble_tv)
                    elif (c.x, c.y) == (5, 5):
                        self._objeto(x, y-1.5, 1.56, sofa_l)
                    elif (c.x, c.y) == (2, 4):
                        self._objeto(x, y-.5, .56, mesa_centro)
                    elif (c.x, c.y) == (5, 6):
                        self._objeto(x, y, .06, mesa_auxiliar)
                    elif (c.x, c.y) == (1, 0):
                        self._objeto(x, y, .06, planta)
                    elif (c.x, c.y) == (6, 6):
                        self._objeto(x, y, .06, lampara)
                # Mobiliario de la cocina
                elif c.zona == "Cocina":
                    if (c.x, c.y) == (1, 0):
                        self._objeto(x, y, .06, fregadero)
                    elif (c.x, c.y) == (2, 0):
                        self._objeto(x, y, .06, vitroceramica)
                    elif (c.x, c.y) == (3, 0):
                        self._objeto(x, y, .06, nevera)
                    elif (c.x, c.y) == (4, 2):
                        self._objeto(x, y, .06, mesa_cocina)
                # Mobiliario del dormitorio
                elif c.zona == "Dormitorio":
                    if (c.x, c.y) == (5, 2):
                        self._objeto(x-.5, y-1, 1.35, cama)
                    elif (c.x, c.y) == (2, 0):
                        self._objeto(x-.5, y, .65, escritorio)
                    elif (c.x, c.y) == (2, 1):
                        self._objeto(x, y, .06, silla_oficina)
                        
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
        if funcion in (cama, escritorio, mueble_tv, sofa_l, mesa_centro):
            ancho, alto = math.ceil(s*5.2)+4, math.ceil(s*4.5)+4
        else:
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
        # Dibujar la alfombra del salón
        if "Salon" in self.plano.zonas:
            for u, v in [(2, 3), (3, 3), (4, 3),
                        (2, 4), (3, 4), (4, 4)]:

                x, y = self.plano.mundo("Salon", u, v)
                cx, cy = self.proyeccion.punto(x, y)

                alfombra_salon(Pincel(self.fondo, (cx+ox, cy+oy), s))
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
