"""Ventana Pygame. Las acciones de reproducción se devuelven al bucle de main."""
import math

import pygame

from Control.reproductor import Reproductor
from Modelo.robot import EstadoRobot
from .escena import Escena, aspiradora
from .plano import Plano


TINTA = (33, 54, 49)
TENUE = (91, 108, 99)
VERDE = (42, 105, 86)
LINEA = (208, 213, 200)
FONDO = (232, 235, 225)
BLANCO = (253, 252, 245)
NOCHE = (35, 57, 51)
CLARO = (235, 243, 224)
SALVIA = (179, 201, 182)
LIMA = (187, 224, 149)
ORO = (229, 188, 117)


def nombre_zona(nombre):
    return "Salón" if nombre == "Salon" else str(nombre or "Sin zona")


class Vista:
    def __init__(self):
        self.pantalla = None
        self.lienzo = None
        self.fuentes = {}
        self.botones = {}
        self.capas = {"cuadricula": False, "numeros": False, "ruta": False}
        self.reiniciar_presentacion()

    def reiniciar_presentacion(self):
        self.vivienda = self.plano = self.escena = None
        self.clave_escena = None
        self.desplazamiento = [0, 0]
        self.zoom = 1
        self.zona_visible = None
        self.recargas = 0
        self.estado_anterior = None
        self.suciedad_inicial = None
        self.instante = None
        self.fase = 0
        self.rumbo = 0
        self.muestra = self.posicion = self.origen_paso = None
        self.fraccion = 1
        self.consulta_ruta = None
        self.ruta = ()

    def _inicializar(self):
        if self.pantalla is not None:
            return
        pygame.display.init()
        pygame.font.init()
        escritorio = pygame.display.Info()
        self.pantalla = pygame.display.set_mode(
            (min(1380, escritorio.current_w), min(900, max(480, escritorio.current_h-70))),
            pygame.RESIZABLE)
        pygame.display.set_caption("Aspiradora inteligente · Plano de la vivienda")

    def _fuente(self, tamano, tipo="normal"):
        clave = (tamano, tipo)
        if clave not in self.fuentes:
            familia = "consolas,dejavusansmono,monospace" if tipo == "mono" else "segoeui,dejavusans,arial"
            self.fuentes[clave] = pygame.font.SysFont(familia, tamano, bold=tipo == "negrita")
        return self.fuentes[clave]

    def _texto(self, texto, x, y, tamano=16, color=TINTA, tipo="normal", derecha=False, limite=None):
        fuente = self._fuente(tamano, tipo)
        texto = str(texto)
        if limite and fuente.size(texto)[0] > limite:
            while texto and fuente.size(texto + "…")[0] > limite:
                texto = texto[:-1]
            texto += "…"
        imagen = fuente.render(texto, True, color)
        self.lienzo.blit(imagen, (x-imagen.get_width() if derecha else x, y))

    def _caja(self, rect, color, borde=None, radio=9):
        pygame.draw.rect(self.lienzo, color, rect, border_radius=radio)
        if borde:
            pygame.draw.rect(self.lienzo, borde, rect, 1, border_radius=radio)

    def _barra(self, x, y, ancho, valor, color):
        self._caja((x, y, ancho, 6), (72, 94, 80), radio=3)
        relleno = round(ancho*max(0, min(100, valor))/100)
        if relleno:
            self._caja((x, y, relleno, 6), color, radio=3)

    def _boton(self, accion, etiqueta, rect, elegido=False, activo=True, icono=None):
        estilo = (VERDE, CLARO) if elegido else (BLANCO, TINTA)
        if not activo:
            estilo = (FONDO, TENUE)
        if activo:
            w, h = self.lienzo.get_size()
            pw, ph = self.pantalla.get_size()
            boton = pygame.Rect(round(rect.x*pw/w), round(rect.y*ph/h),
                                round(rect.w*pw/w), round(rect.h*ph/h))
            self.botones[accion] = boton
            if boton.collidepoint(pygame.mouse.get_pos()):
                estilo = ((53, 123, 99), CLARO) if elegido else ((228, 236, 218), TINTA)
        self._caja(rect, estilo[0], None if elegido else LINEA, 7)
        centro = rect.centerx
        if icono:
            x, y = rect.x+16, rect.centery
            if icono == "play":
                pygame.draw.polygon(self.lienzo, estilo[1], ((x, y-5), (x+8, y), (x, y+5)))
            elif icono == "pausa":
                for dx in (0, 5):
                    pygame.draw.rect(self.lienzo, estilo[1], (x+dx, y-5, 3, 10))
            centro += 8
        fuente = self._fuente(14, "negrita")
        imagen = fuente.render(etiqueta, True, estilo[1])
        self.lienzo.blit(imagen, imagen.get_rect(center=(centro, rect.centery)))

    def _preparar(self, vivienda):
        if self.vivienda is not vivienda:
            self.reiniciar_presentacion()
            self.vivienda = vivienda
            self.plano = Plano(vivienda)
            self.accesibles = [c for c in self.plano.celdas.values() if not c.obstaculo]
            self.suciedad_inicial = sum(c.suciedad for c in self.accesibles)

    def _animar(self, robot, estado, multiplicador):
        ahora = pygame.time.get_ticks()
        delta = 0 if self.instante is None else (ahora-self.instante)/1000
        self.instante = ahora
        if self.estado_anterior == EstadoRobot.CARGAR and robot.estado == EstadoRobot.BUSCAR_ZONA:
            self.recargas += 1
        self.estado_anterior = robot.estado
        if robot.zona_actual not in self.plano.zonas:
            self.muestra = self.posicion = None
            return
        nueva = self.plano.mundo(robot.zona_actual, robot.pos_x, robot.pos_y)
        if self.muestra is None:
            self.posicion = self.origen_paso = nueva
        elif nueva != self.muestra:
            dx, dy = nueva[0]-self.muestra[0], nueva[1]-self.muestra[1]
            self.rumbo = math.atan2(dx+dy, dx-dy)
            # Sólo se interpola por una arista contigua del plano.
            self.origen_paso = self.posicion if abs(dx)+abs(dy) <= 1.00001 else nueva
            self.fraccion = 0
        self.muestra = nueva
        if estado == "Ejecutando":
            tiempo = delta*multiplicador
            self.fase = (self.fase + tiempo*4) % math.tau
            self.fraccion = min(1, self.fraccion + tiempo/Reproductor.INTERVALO)
        if estado in ("Finalizado", "Error", "Preparado"):
            self.fraccion = 1
        self.posicion = tuple(a+(b-a)*self.fraccion for a, b in zip(self.origen_paso, nueva))

    def _robot(self, superficie, centro, radio):
        aspiradora(superficie, centro, radio, self.rumbo, self.robot.potencia,
                   self.robot.estado, self.fase)

    def _actualizar_ruta(self, robot, vivienda, cargador, calcular_ruta):
        destino = None
        if self.capas["ruta"] and calcular_ruta:
            if robot.estado == EstadoRobot.NAVEGAR:
                destino = robot.objetivo_pendiente
            elif robot.estado == EstadoRobot.REGRESAR_BASE:
                destino = (cargador.zona, cargador.x, cargador.y)
        origen = robot.zona_actual, robot.x, robot.y
        consulta = (origen, destino)
        if self.consulta_ruta != consulta:
            pasos = calcular_ruta(vivienda, origen, destino) if destino else ()
            self.ruta = [self.plano.mundo(*p) for p in (pasos or ())]
            self.consulta_ruta = consulta

    def _vivienda(self, superficie, area, vivienda, robot, cargador):
        self._preparar(vivienda)
        self.robot = robot
        clave = (area.size, self.zoom, cargador.zona, cargador.x, cargador.y)
        if clave != self.clave_escena:
            self.escena = Escena(self.plano, area.size, cargador, self.zoom)
            self.clave_escena = clave
        posicion = None
        if robot.zona_actual in self.plano.zonas:
            posicion = self.plano.mundo(robot.zona_actual, robot.pos_x, robot.pos_y)
            if posicion == self.muestra:
                posicion = self.posicion
            if self.zona_visible != robot.zona_actual:
                self.zona_visible = robot.zona_actual
                px, py = self.escena.proyeccion.punto(*posicion)
                interior = pygame.Rect(0, 0, *area.size).inflate(-50, -50)
                if not interior.collidepoint(px+self.desplazamiento[0], py+self.desplazamiento[1]):
                    self.desplazamiento = [area.w//2-px, area.h//2-py]
        for i, dimension in enumerate(area.size):
            limite = round(dimension*self.zoom/2)
            self.desplazamiento[i] = max(-limite, min(limite, self.desplazamiento[i]))
        clip = superficie.get_clip()
        superficie.set_clip(area.clip(clip))
        try:
            self.escena.dibujar(superficie, area, tuple(self.desplazamiento),
                                self.capas["cuadricula"], self.capas["numeros"], self.ruta,
                                posicion, self._robot, self._fuente(11, "mono"))
            if not self.plano.celdas:
                self._texto("Vivienda sin cuadrantes", area.x+20, area.centery)
        finally:
            superficie.set_clip(clip)

    def _cabecera(self, ancho, estado):
        self._caja((24, 19, 44, 44), NOCHE, radio=12)
        # Símbolo de la vivienda en sección.
        pygame.draw.polygon(self.lienzo, LIMA, ((33, 38), (46, 31), (59, 38), (46, 45)))
        for dy in (0, 6):
            pygame.draw.lines(self.lienzo, SALVIA, False,
                              ((33, 41+dy), (46, 48+dy), (59, 41+dy)), 2)
        self._texto("Aspiradora inteligente", 80, 14, 26, TINTA, "negrita")
        self._texto("Simulación autónoma de limpieza", 81, 46, 14, TENUE)
        color = {"Error": (174, 84, 61), "Pausado": (158, 111, 58)}.get(estado, VERDE)
        rect = pygame.Rect(ancho-155, 27, 131, 32)
        self._caja(rect, BLANCO, LINEA, 16)
        pygame.draw.circle(self.lienzo, color, (rect.x+17, rect.centery), 4)
        self._texto(estado, rect.x+30, rect.y+5, 15, color, "negrita")

    def _mapa(self, rect, robot, vivienda, cargador):
        self._caja(rect, BLANCO, LINEA, 12)
        x, y = rect.x+18, rect.y+11
        self._texto("Plano de la vivienda", x, y, 22, TINTA, "negrita")
        habitaciones = len(vivienda.zonas)
        resumen = f"{habitaciones} hab.  /  {len(self.plano.celdas)} cuadrantes"
        self._texto(resumen, rect.right-18, y+8, 13, TENUE, "mono", derecha=True)
        area = pygame.Rect(rect.x+1, rect.y+53, rect.w-2, rect.h-107)
        self._vivienda(self.lienzo, area, vivienda, robot, cargador)
        pygame.draw.line(self.lienzo, LINEA, area.topleft, area.topright)
        pygame.draw.line(self.lienzo, LINEA, area.bottomleft, area.bottomright)
        # Leyenda de los pavimentos en el orden de las habitaciones.
        lx = area.x+14
        for nombre, estilo in self.escena.estilos.items():
            etiqueta = nombre_zona(nombre)
            ancho = min(125, self._fuente(13, "negrita").size(etiqueta)[0])+27
            if lx+ancho > area.right-72:
                break
            self._caja((lx, area.y+11, ancho, 24), BLANCO, LINEA, 6)
            color = ((189, 144, 99), (123, 163, 145), (160, 128, 98), (143, 158, 173))[estilo]
            pygame.draw.circle(self.lienzo, color, (lx+11, area.y+23), 4)
            self._texto(etiqueta, lx+20, area.y+13, 13, TINTA, "negrita", limite=ancho-24)
            lx += ancho+6
        for i, (accion, texto) in enumerate((("alejar", "−"), ("acercar", "+"))):
            self._boton(accion, texto, pygame.Rect(area.right-70+30*i, area.top+10, 29, 26),
                        activo=self.zoom > .75 if i == 0 else self.zoom < 2)
        self._texto("Capas", x, area.bottom+16, 15, TENUE, "negrita")
        bx = x+59
        for accion, texto, ancho in (("cuadricula", "G  Cuadrícula", 114),
                                     ("numeros", "N  Suciedad", 106), ("ruta", "T  Ruta", 83)):
            self._boton(accion, texto, pygame.Rect(bx, area.bottom+12, ancho, 30),
                        elegido=self.capas[accion])
            bx += ancho+7

    def _informacion(self, rect, robot, vivienda):
        self._caja(rect, NOCHE, radio=12)
        x, y, ancho = rect.x+21, rect.y+15, rect.w-42
        self._texto("Telemetría", x, y, 22, CLARO, "negrita")
        # Indicador gráfico del instrumento.
        pygame.draw.lines(self.lienzo, LIMA, False,
                          [(rect.right-54, y+17), (rect.right-46, y+17), (rect.right-42, y+10),
                           (rect.right-37, y+23), (rect.right-32, y+14), (rect.right-23, y+14)], 2)
        self._texto("BATERÍA", x, y+52, 13, SALVIA, "mono")
        self._texto(f"{robot.bateria:.1f} %", x, y+64, 34, CLARO, "negrita")
        self._barra(x, y+116, ancho, robot.bateria, ORO if robot.bateria < 20 else LIMA)
        for i, (titulo, valor) in enumerate((("Velocidad", robot.velocidad), ("Potencia", robot.potencia))):
            bx = x+i*(ancho//2+4)
            self._caja((bx, y+140, ancho//2-4, 69), (50, 74, 63), radio=7)
            self._texto(titulo, bx+10, y+148, 14, SALVIA)
            self._texto(f"{valor:.1f} %", bx+10, y+167, 21, CLARO, "negrita")
        self._texto("LIMPIEZA GLOBAL", x, y+229, 13, SALVIA, "mono")
        restante = sum(c.suciedad for c in self.accesibles)
        progreso = 100*(1-restante/self.suciedad_inicial) if self.suciedad_inicial else 100
        self._texto(f"{progreso:.1f} %", rect.right-21, y+223, 19, CLARO, "negrita", derecha=True)
        self._barra(x, y+256, ancho, progreso, (111, 189, 159))
        self._texto("Suciedad inicial retirada", x, y+267, 13, SALVIA)
        zona = vivienda.obtener_zona(robot.zona_actual)
        celda = robot.obtener_cuadrante_actual(vivienda)
        filas = (("Estado", robot.estado.value), ("Habitación", nombre_zona(robot.zona_actual)),
                 ("Recargas", str(self.recargas)), ("Cuadrante", f"({robot.x}, {robot.y})"),
                 ("Posición", f"({robot.pos_x:.2f}, {robot.pos_y:.2f})"),
                 ("Suciedad local", f"{celda.suciedad:.1f} %" if celda else "—"),
                 ("Media de zona", f"{zona.calcular_suciedad():.1f} %" if zona else "—"))
        paso = min(36, (rect.h-312)//len(filas))
        for i, (titulo, valor) in enumerate(filas):
            fy = y+295+i*paso
            pygame.draw.line(self.lienzo, (65, 85, 72), (x, fy), (x+ancho, fy))
            self._texto(titulo, x, fy+4, 14, SALVIA)
            self._texto(valor, x+ancho, fy+3, 15, CLARO, "negrita", derecha=True, limite=ancho-100)

    def _reproduccion(self, rect, estado, multiplicador):
        self._caja(rect, BLANCO, LINEA, 12)
        x, y = rect.x+18, rect.centery
        self._texto("Reproducción", x, y-18, 18, TINTA, "negrita")
        self._texto("Espacio · R · + / −", x, y+6, 12, TENUE, "mono")
        accion = {"Preparado": "iniciar", "Ejecutando": "pausar", "Pausado": "reanudar"}.get(estado)
        self._boton(accion, accion.capitalize() if accion else estado,
                    pygame.Rect(x+175, y-19, 123, 38), elegido=bool(accion), activo=bool(accion),
                    icono="pausa" if accion == "pausar" else "play")
        self._boton("reiniciar", "Reiniciar", pygame.Rect(x+308, y-19, 98, 38))
        self._texto("Ritmo de reproducción", rect.right-162, y-10, 15, TENUE, derecha=True)
        self._boton("menos", "−", pygame.Rect(rect.right-147, y-16, 32, 32), activo=multiplicador>.25)
        self._texto(f"{multiplicador:g}×", rect.right-69, y-11, 17, TINTA, "mono", derecha=True)
        self._boton("mas", "+", pygame.Rect(rect.right-52, y-16, 32, 32), activo=multiplicador<4)

    def dibujar(self, robot, vivienda, cargador, estado, multiplicador, calcular_ruta=None):
        self._inicializar()
        ancho, alto = self.pantalla.get_size()
        escala = max(1, 960/ancho, 720/alto)
        tamano = round(ancho*escala), round(alto*escala)
        if self.lienzo is None or self.lienzo.get_size() != tamano:
            self.lienzo = pygame.Surface(tamano)
        w, h = tamano
        self.lienzo.fill(FONDO)
        self.botones.clear()
        self._preparar(vivienda)
        self._animar(robot, estado, multiplicador)
        self._actualizar_ruta(robot, vivienda, cargador, calcular_ruta)
        self._cabecera(w, estado)
        lateral = min(326, max(268, w//4))
        mapa = pygame.Rect(24, 83, w-64-lateral, h-198)
        self._mapa(mapa, robot, vivienda, cargador)
        self._informacion(pygame.Rect(mapa.right+16, mapa.top, lateral, mapa.h), robot, vivienda)
        self._reproduccion(pygame.Rect(24, h-99, w-48, 75), estado, multiplicador)
        if tamano == self.pantalla.get_size():
            self.pantalla.blit(self.lienzo, (0, 0))
        else:
            pygame.transform.smoothscale(self.lienzo, self.pantalla.get_size(), self.pantalla)
        pygame.display.flip()

    def recoger_acciones(self):
        acciones = []
        teclas = {pygame.K_SPACE: "alternar", pygame.K_r: "reiniciar",
                  pygame.K_PLUS: "mas", pygame.K_EQUALS: "mas", pygame.K_KP_PLUS: "mas",
                  pygame.K_MINUS: "menos", pygame.K_KP_MINUS: "menos", pygame.K_ESCAPE: "salir",
                  pygame.K_g: "cuadricula", pygame.K_n: "numeros", pygame.K_t: "ruta",
                  pygame.K_HOME: "centrar"}
        flechas = {pygame.K_LEFT:(40, 0), pygame.K_RIGHT:(-40, 0),
                   pygame.K_UP:(0, 40), pygame.K_DOWN:(0, -40)}
        for e in pygame.event.get():
            accion = None
            if e.type == pygame.QUIT:
                acciones.append("salir")
            elif e.type == pygame.VIDEORESIZE:
                self.pantalla = pygame.display.set_mode((max(480, e.w), max(320, e.h)), pygame.RESIZABLE)
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                accion = next((a for a, r in self.botones.items() if r.collidepoint(e.pos)), None)
            elif e.type == pygame.KEYDOWN:
                accion = teclas.get(e.key)
                dx, dy = flechas.get(e.key, (0, 0))
                self.desplazamiento[0] += dx
                self.desplazamiento[1] += dy
            elif e.type == pygame.MOUSEWHEEL:
                eje = 0 if pygame.key.get_mods() & pygame.KMOD_SHIFT else 1
                self.desplazamiento[eje] += e.y*40
                self.desplazamiento[0] += e.x*40
            if accion in self.capas:
                self.capas[accion] = not self.capas[accion]
            elif accion == "centrar":
                self.zoom = 1
                self.desplazamiento = [0, 0]
            elif accion in ("acercar", "alejar"):
                self.zoom = max(.75, min(2, self.zoom+(.25 if accion == "acercar" else -.25)))
            elif accion:
                acciones.append(accion)
        return acciones

    def cerrar(self):
        pygame.quit()
        self.pantalla = self.lienzo = None
        self.fuentes.clear()

    def mostrar_estado_robot(self, robot):
        print("\n========== ESTADO DEL ROBOT ==========")
        print(f"Zona actual: {robot.zona_actual}")
        print(f"Posición: ({robot.x}, {robot.y})")
        print(f"Batería: {robot.bateria:.2f}%")
        print(f"Velocidad: {robot.velocidad:.2f}%")

    def mostrar_vivienda(self, vivienda):
        print("\n========== ESTADO DE LA VIVIENDA ==========")
        vivienda.mostrar_vivienda()
