import pygame


class Vista:
    """Presentación del modelo; los eventos devuelven intenciones a main."""

    FONDO = (237, 242, 246)
    PANEL = (255, 255, 255)
    TEXTO = (30, 48, 64)
    SECUNDARIO = (86, 105, 121)
    ACENTO = (20, 116, 124)
    BORDE = (216, 226, 233)

    def __init__(self):
        self.pantalla = None
        self.fuentes = {}
        self.reiniciar_presentacion()
        self.botones = {}

    def _inicializar(self):
        if self.pantalla is not None:
            return
        pygame.display.init()
        pygame.font.init()
        escritorio = pygame.display.Info()
        tamano = (min(1280, escritorio.current_w), min(900, escritorio.current_h - 60))
        self.pantalla = pygame.display.set_mode(tamano, pygame.RESIZABLE)
        pygame.display.set_caption("Aspiradora inteligente · Monitor de vivienda")
        for size in (14, 16, 18, 22, 30):
            self.fuentes[size] = pygame.font.SysFont("segoeui,dejavusans,arial", size)

    def _texto(self, superficie, texto, posicion, size=16, color=None):
        imagen = self.fuentes[size].render(str(texto), True, color or self.TEXTO)
        superficie.blit(imagen, posicion)

    def _panel(self, superficie, rect):
        pygame.draw.rect(superficie, self.PANEL, rect, border_radius=16)
        pygame.draw.rect(superficie, self.BORDE, rect, width=1, border_radius=16)

    def _robot(self, superficie, centro, radio=16):
        x, y = centro
        pygame.draw.circle(superficie, (196, 214, 220), (x + 2, y + 3), radio + 1)
        pygame.draw.circle(superficie, self.TEXTO, centro, radio)
        pygame.draw.circle(superficie, (245, 250, 251), centro, radio - 3)
        pygame.draw.circle(superficie, self.ACENTO, centro, max(3, radio // 3))
        pygame.draw.line(superficie, self.ACENTO, (x - 5, y - radio + 6),
                         (x + 5, y - radio + 6), 3)

    def _obstaculo(self, superficie, centro):
        rect = pygame.Rect(centro[0] - 12, centro[1] - 10, 24, 20)
        pygame.draw.rect(superficie, self.SECUNDARIO, rect, border_radius=4)
        pygame.draw.line(superficie, self.PANEL, rect.topleft, rect.bottomright, 2)
        pygame.draw.line(superficie, self.PANEL, rect.topright, rect.bottomleft, 2)

    def _celda(self, superficie, rect, cuadrante, robot):
        intensidad = max(0, min(100, cuadrante.suciedad)) / 100
        color = tuple(int(a + (b - a) * intensidad)
                      for a, b in zip((238, 247, 245), (222, 181, 118)))
        if cuadrante.obstaculo:
            color = (226, 231, 236)
        pygame.draw.rect(superficie, color, rect, border_radius=8)
        if cuadrante.obstaculo:
            clip = superficie.get_clip()
            superficie.set_clip(rect.clip(clip))
            for offset in range(-rect.height, rect.width, 12):
                pygame.draw.line(superficie, (208, 217, 224),
                                 (rect.x + offset, rect.bottom),
                                 (rect.x + offset + rect.height, rect.top))
            superficie.set_clip(clip)
        else:
            for i in range(int(intensidad * 6)):
                pygame.draw.circle(superficie, (157, 120, 69),
                                   (rect.x + 10 + (i % 3) * 7,
                                    rect.centery - 4 + (i // 3) * 8), 2)
        pygame.draw.rect(superficie, self.BORDE, rect, 1, border_radius=8)
        self._texto(superficie, f"{cuadrante.x}, {cuadrante.y}",
                    (rect.x + 6, rect.y + 3), 14)
        self._texto(superficie, f"{cuadrante.suciedad:.1f}%",
                    (rect.x + 6, rect.bottom - 22), 14)
        if cuadrante.obstaculo:
            self._obstaculo(superficie, rect.center)
        if (robot.zona_actual == cuadrante.zona
                and (robot.x, robot.y) == (cuadrante.x, cuadrante.y)):
            pygame.draw.rect(superficie, self.ACENTO, rect, 3, border_radius=8)

    def _vivienda(self, superficie, area, vivienda, robot, cargador):
        """Calcula únicamente geometría visual, sin alterar zonas ni cuadrantes."""
        bloques = []
        ancho_contenido = area.width
        alto_contenido = 0
        for zona in vivienda.zonas.values():
            if zona.cuadrantes:
                min_x = min(c.x for c in zona.cuadrantes)
                min_y = min(c.y for c in zona.cuadrantes)
                columnas = max(c.x for c in zona.cuadrantes) - min_x + 1
                filas = max(c.y for c in zona.cuadrantes) - min_y + 1
                paso = max(70, min(112, area.width // columnas,
                                   max(70, (area.height - 48) // filas)))
                ancho_contenido = max(ancho_contenido, columnas * paso)
                alto = filas * paso + 56
            else:
                min_x = min_y = 0
                paso, alto = 70, 88
            bloques.append((zona, min_x, min_y, paso, alto_contenido))
            alto_contenido += alto
        limites = (max(0, ancho_contenido - area.width),
                   max(0, alto_contenido - area.height))
        if self.zona_visible != robot.zona_actual:
            for zona, min_x, min_y, paso, offset in bloques:
                if zona.nombre == robot.zona_actual:
                    self.desplazamiento = [
                        (robot.pos_x - min_x) * paso - area.width / 2 + paso / 2,
                        offset + 40 + (robot.pos_y - min_y) * paso - area.height / 2 + paso / 2]
            self.zona_visible = robot.zona_actual
        for eje in (0, 1):
            self.desplazamiento[eje] = max(0, min(limites[eje], self.desplazamiento[eje]))
        clip = superficie.get_clip()
        superficie.set_clip(area.clip(clip))
        for zona, min_x, min_y, paso, offset in bloques:
            x = area.x - self.desplazamiento[0]
            y = area.y + offset - self.desplazamiento[1]
            self._texto(superficie, zona.nombre, (x, y), 22)
            if not zona.cuadrantes:
                self._texto(superficie, "Zona sin cuadrantes", (x, y + 36), 16)
            for cuadrante in zona.cuadrantes:
                rect = pygame.Rect(x + (cuadrante.x - min_x) * paso,
                                   y + 40 + (cuadrante.y - min_y) * paso,
                                   paso - 6, paso - 6)
                if rect.colliderect(area):
                    self._celda(superficie, rect, cuadrante, robot)
                    posicion = (zona.nombre, cuadrante.x, cuadrante.y)
                    if vivienda.conexiones.get(posicion):
                        pygame.draw.rect(superficie, (80, 100, 190), rect, 2, border_radius=8)
                        self._texto(superficie, "P", (rect.right - 18, rect.y + 3), 14)
                    if posicion == (cargador.zona, cargador.x, cargador.y):
                        pygame.draw.rect(superficie, self.ACENTO,
                                         (rect.centerx - 19, rect.centery - 19, 38, 38), 3)
                        self._texto(superficie, "Base", (rect.x + 4, rect.y + 18), 14)
            if zona.nombre == robot.zona_actual:
                centro = (round(x + (robot.pos_x - min_x) * paso + (paso - 6) / 2),
                          round(y + 40 + (robot.pos_y - min_y) * paso + (paso - 6) / 2))
                self._robot(superficie, centro)
        if not bloques:
            self._texto(superficie, "No hay zonas en la vivienda", area.topleft)
        superficie.set_clip(clip)

    def _barra(self, superficie, x, y, etiqueta, valor):
        self._texto(superficie, etiqueta, (x, y), 16, self.SECUNDARIO)
        self._texto(superficie, f"{valor:.2f}%", (x, y + 24), 22)
        rect = pygame.Rect(x, y + 60, 232, 8)
        pygame.draw.rect(superficie, self.FONDO, rect, border_radius=4)
        relleno = rect.copy()
        relleno.width = round(rect.width * max(0, min(100, valor)) / 100)
        if relleno.width:
            pygame.draw.rect(superficie, self.ACENTO, relleno, border_radius=4)

    def _informacion(self, superficie, rect, robot, vivienda, estado, multiplicador):
        self._panel(superficie, rect)
        x, y = rect.x + 24, rect.y + 18
        self._texto(superficie, "Estado del robot", (x, y), 22)
        self._barra(superficie, x, y + 32, "Batería", robot.bateria)
        cuadrante = robot.obtener_cuadrante_actual(vivienda)
        zona = vivienda.obtener_zona(robot.zona_actual)
        datos = [
            ("Estado", robot.estado.value),
            ("Velocidad fuzzy", f"{robot.velocidad:.2f}%"),
            ("Potencia de aspiración", f"{robot.potencia:.2f}%"),
            ("Habitación", robot.zona_actual or "Sin zona"),
            ("Posición continua", f"({robot.pos_x:.2f}, {robot.pos_y:.2f})"),
            ("Cuadrante lógico", f"({robot.x}, {robot.y})"),
            ("Suciedad actual", f"{cuadrante.suciedad:.2f}%" if cuadrante else "N/D"),
            ("Media de habitación", f"{zona.calcular_suciedad():.2f}%" if zona else "N/D"),
        ]
        for indice, (etiqueta, valor) in enumerate(datos):
            fila = y + 110 + indice * 34
            self._texto(superficie, etiqueta, (x, fila), 14, self.SECUNDARIO)
            valor = str(valor)
            while self.fuentes[16].size(valor)[0] > 232:
                valor = valor[:-2].rstrip("…") + "…"
            self._texto(superficie, valor, (x, fila + 15), 16)
        fila = rect.bottom - 156
        self._texto(superficie, f"{estado} · {multiplicador:g}×", (x, fila), 18)
        principal = {"Preparado": ("iniciar", "Iniciar"),
                     "Ejecutando": ("pausar", "Pausar"),
                     "Pausado": ("reanudar", "Reanudar")}.get(estado, ("", estado))
        controles = [(principal[0], principal[1], x, fila + 30, 112, bool(principal[0])),
                     ("reiniciar", "Reiniciar", x + 120, fila + 30, 112, True),
                     ("menos", "− Velocidad", x, fila + 76, 112, multiplicador > 0.25),
                     ("mas", "+ Velocidad", x + 120, fila + 76, 112, multiplicador < 4)]
        self.botones = {}
        for accion, etiqueta, bx, by, ancho, activo in controles:
            boton = pygame.Rect(bx, by, ancho, 38)
            pygame.draw.rect(superficie, self.ACENTO if activo else self.FONDO,
                             boton, border_radius=8)
            self._texto(superficie, etiqueta, (bx + 8, by + 10), 14,
                        self.PANEL if activo else self.SECUNDARIO)
            if activo:
                self.botones[accion] = boton
        self._texto(superficie, "Espacio · R · +/− · Esc", (x, fila + 126), 14)

    def dibujar(self, robot, vivienda, cargador, estado, multiplicador):
        self._inicializar()
        if self.pantalla.get_width() < 960 or self.pantalla.get_height() < 760:
            self.pantalla = pygame.display.set_mode(
                (max(960, self.pantalla.get_width()), max(760, self.pantalla.get_height())),
                pygame.RESIZABLE)
        # Un lienzo mínimo mantiene la legibilidad en ventanas muy pequeñas.
        ancho, alto = self.pantalla.get_size()
        lienzo = pygame.Surface((max(960, ancho), max(760, alto)))
        lienzo.fill(self.FONDO)
        w, h = lienzo.get_size()
        self._texto(lienzo, "Aspiradora inteligente", (24, 20), 30)
        self._texto(lienzo, "MONITOR DE VIVIENDA  /  Proyecto universitario", (26, 60), 14, self.SECUNDARIO)
        mapa = pygame.Rect(24, 104, w - 352, h - 212)
        self._panel(lienzo, mapa)
        area = mapa.inflate(-32, -32)
        self._vivienda(lienzo, area, vivienda, robot, cargador)
        panel = pygame.Rect(w - 304, 104, 280, h - 128)
        self._informacion(lienzo, panel, robot, vivienda, estado, multiplicador)
        leyenda = pygame.Rect(24, h - 92, mapa.width, 68)
        self._panel(lienzo, leyenda)
        x, y = leyenda.x + 24, leyenda.y + 22
        self._robot(lienzo, (x + 10, y + 5), 12)
        self._texto(lienzo, "Robot", (x + 30, y - 6), 14)
        self._obstaculo(lienzo, (x + 124, y + 5))
        self._texto(lienzo, "Obstáculo", (x + 144, y - 6), 14)
        for offset, color, etiqueta in [(248, (238, 247, 245), "Limpio · 0%"),
                                         (390, (222, 181, 118), "Con suciedad")]:
            pygame.draw.rect(lienzo, color, (x + offset, y - 4, 18, 18), border_radius=4)
            self._texto(lienzo, etiqueta, (x + offset + 26, y - 6), 14)
        self._texto(lienzo, "Mapa: rueda / Mayús / flechas · P: conexión real",
                    (x, y + 19), 14, self.SECUNDARIO)
        self.pantalla.blit(lienzo, (0, 0))
        pygame.display.flip()

    def reiniciar_presentacion(self):
        self.desplazamiento = [0, 0]
        self.zona_visible = None

    def recoger_acciones(self):
        """Consume la cola de eventos una vez, sin avanzar la simulación."""
        acciones = []
        teclas = {pygame.K_SPACE: "alternar", pygame.K_r: "reiniciar",
                  pygame.K_PLUS: "mas", pygame.K_EQUALS: "mas", pygame.K_KP_PLUS: "mas",
                  pygame.K_MINUS: "menos", pygame.K_KP_MINUS: "menos",
                  pygame.K_ESCAPE: "salir"}
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                acciones.append("salir")
            elif evento.type == pygame.VIDEORESIZE:
                self.pantalla = pygame.display.set_mode(
                    (max(960, evento.w), max(760, evento.h)), pygame.RESIZABLE)
            elif evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
                for accion, boton in self.botones.items():
                    if boton.collidepoint(evento.pos):
                        acciones.append(accion)
            elif evento.type == pygame.MOUSEWHEEL:
                eje = 0 if pygame.key.get_mods() & pygame.KMOD_SHIFT else 1
                self.desplazamiento[eje] -= evento.y * 40
                self.desplazamiento[0] -= evento.x * 40
            elif evento.type == pygame.KEYDOWN:
                if evento.key in teclas:
                    acciones.append(teclas[evento.key])
                desplazamientos = {pygame.K_LEFT: (0, -40), pygame.K_RIGHT: (0, 40),
                                   pygame.K_UP: (1, -40), pygame.K_DOWN: (1, 40)}
                if evento.key in desplazamientos:
                    eje, cantidad = desplazamientos[evento.key]
                    self.desplazamiento[eje] += cantidad
        return acciones

    def cerrar(self):
        pygame.quit()
        self.pantalla = None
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
