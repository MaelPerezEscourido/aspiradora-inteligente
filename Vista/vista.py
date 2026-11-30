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
        self.desplazamiento = [0, 0]

    def _inicializar(self):
        if self.pantalla is not None:
            return
        pygame.display.init()
        pygame.font.init()
        escritorio = pygame.display.Info()
        tamano = (min(1280, escritorio.current_w), min(900, escritorio.current_h - 60))
        self.pantalla = pygame.display.set_mode(tamano, pygame.RESIZABLE)
        pygame.display.set_caption("Aspiradora inteligente · Monitor de vivienda")
        self.reloj = pygame.time.Clock()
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
        self._texto(superficie, f"{cuadrante.suciedad:g}%",
                    (rect.x + 6, rect.bottom - 22), 14)
        if cuadrante.obstaculo:
            self._obstaculo(superficie, rect.center)
        if (robot.zona_actual == cuadrante.zona
                and (robot.x, robot.y) == (cuadrante.x, cuadrante.y)):
            pygame.draw.rect(superficie, self.ACENTO, rect, 3, border_radius=8)
            self._robot(superficie, rect.center, min(16, (rect.height - 38) // 2))

    def _vivienda(self, superficie, area, vivienda, robot):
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

    def _informacion(self, superficie, rect, robot, vivienda, permitir_inicio):
        self._panel(superficie, rect)
        x, y = rect.x + 24, rect.y + 24
        self._texto(superficie, "Estado del robot", (x, y), 22)
        self._barra(superficie, x, y + 40, "Batería", robot.obtener_bateria())
        self._barra(superficie, x, y + 120, "Velocidad", robot.velocidad)
        cuadrante = robot.obtener_cuadrante_actual(vivienda)
        zona = vivienda.obtener_zona(robot.zona_actual)
        datos = [("Zona actual", robot.zona_actual or "Sin zona"),
                 ("Posición (x, y)", f"({robot.x}, {robot.y})"),
                 ("Suciedad del cuadrante", f"{cuadrante.suciedad:.2f}%" if cuadrante else "No disponible"),
                 ("Suciedad media de zona", f"{zona.calcular_suciedad():.2f}%" if zona else "No disponible")]
        for indice, (etiqueta, valor) in enumerate(datos):
            fila = y + 208 + indice * 54
            self._texto(superficie, etiqueta, (x, fila), 14, self.SECUNDARIO)
            # Los nombres largos se recortan solo en su representación.
            valor = str(valor)
            while self.fuentes[18].size(valor)[0] > 232:
                valor = valor[:-2].rstrip("…") + "…"
            self._texto(superficie, valor, (x, fila + 23), 18)
        boton = pygame.Rect(x, rect.bottom - 80, 232, 44)
        pygame.draw.rect(superficie, self.ACENTO if permitir_inicio else self.FONDO,
                         boton, border_radius=10)
        self._texto(superficie, "Iniciar limpieza" if permitir_inicio else "Ejecución finalizada",
                    (boton.x + 16, boton.y + 11), 18,
                    self.PANEL if permitir_inicio else self.TEXTO)
        self._texto(superficie, "Estado inicial" if permitir_inicio else "Estado final del modelo",
                    (x, rect.bottom - 28), 14, self.SECUNDARIO)
        return boton

    def _dibujar(self, robot, vivienda, permitir_inicio):
        # Un lienzo mínimo mantiene la legibilidad en ventanas muy pequeñas.
        ancho, alto = self.pantalla.get_size()
        lienzo = pygame.Surface((max(960, ancho), max(700, alto)))
        lienzo.fill(self.FONDO)
        w, h = lienzo.get_size()
        self._texto(lienzo, "Aspiradora inteligente", (24, 20), 30)
        self._texto(lienzo, "MONITOR DE VIVIENDA  /  Proyecto universitario", (26, 60), 14, self.SECUNDARIO)
        mapa = pygame.Rect(24, 104, w - 352, h - 212)
        self._panel(lienzo, mapa)
        area = mapa.inflate(-32, -32)
        self._vivienda(lienzo, area, vivienda, robot)
        panel = pygame.Rect(w - 304, 104, 280, h - 128)
        boton = self._informacion(lienzo, panel, robot, vivienda, permitir_inicio)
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
        self._texto(lienzo, "Desplazar mapa: rueda / Mayús + rueda / flechas",
                    (x, y + 19), 14, self.SECUNDARIO)
        self.pantalla.blit(lienzo, (0, 0))
        pygame.display.flip()
        return boton

    def mostrar_interfaz(self, robot, vivienda, permitir_inicio=False):
        self._inicializar()
        # Mantener el panel accesible: el tamaño mínimo admite el mapa con scroll.
        while True:
            if self.pantalla.get_width() < 960 or self.pantalla.get_height() < 700:
                self.pantalla = pygame.display.set_mode(
                    (max(960, self.pantalla.get_width()), max(700, self.pantalla.get_height())),
                    pygame.RESIZABLE)
            boton = self._dibujar(robot, vivienda, permitir_inicio)
            for evento in pygame.event.get():
                if evento.type == pygame.QUIT:
                    return "salir"
                if evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
                    if permitir_inicio and boton.collidepoint(evento.pos):
                        return "iniciar"
                if evento.type == pygame.MOUSEWHEEL:
                    eje = 0 if pygame.key.get_mods() & pygame.KMOD_SHIFT else 1
                    self.desplazamiento[eje] -= evento.y * 40
                    self.desplazamiento[0] -= evento.x * 40
                if evento.type == pygame.KEYDOWN:
                    if evento.key == pygame.K_ESCAPE:
                        return "salir"
                    desplazamientos = {pygame.K_LEFT: (0, -40), pygame.K_RIGHT: (0, 40),
                                       pygame.K_UP: (1, -40), pygame.K_DOWN: (1, 40)}
                    if evento.key in desplazamientos:
                        eje, cantidad = desplazamientos[evento.key]
                        self.desplazamiento[eje] += cantidad
            self.reloj.tick(30)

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
