"""Coordinación de la limpieza automática y la navegación del robot."""

from collections import deque

from Modelo import cuadrante, robot
from Modelo.fuzzy.controlador_fuzzy import ControladorFuzzy
from Modelo.robot import EstadoRobot


class Controlador:
    """Controlador de la simulación (MVC)."""

    # Costes simulados, expresados en puntos porcentuales de batería.
    CONSUMO_MOVIMIENTO = 0.5
    CONSUMO_MAX_LIMPIEZA = 1.5
    MARGEN_BATERIA = 2.0
    UMBRAL_REGRESO = 50

    def __init__(self):
        """Inicializa los dos sistemas de inferencia difusa."""
        self.controlador_fuzzy = ControladorFuzzy()

    # Planificación de rutas y selección de objetivos

    def calcular_ruta(self, vivienda, origen, destino):
        """BFS: devuelve la ruta sin el origen, [] si coincide o None si no hay ruta."""
        # Comprobar que el origen y el destino son válidos
        for posicion in (origen, destino):
            cuadrante = vivienda.obtener_cuadrante(*posicion)
            if cuadrante is None or cuadrante.obstaculo:
                return None
        # Cola de posiciones pendientes de explorar
        pendientes = deque([origen])
        # Registrar posiciones visitadas y sus predecesores
        anteriores = {origen: None}
        while pendientes:
            actual = pendientes.popleft()
            # Reconstruir la ruta si encontramos el destino
            if actual == destino:
                ruta = []
                while actual != origen:
                    ruta.append(actual)
                    actual = anteriores[actual]
                return ruta[::-1]
            # Explorar los vecinos accesibles
            for vecino in vivienda.obtener_vecinos(*actual):
                if vecino not in anteriores:
                    anteriores[vecino] = actual
                    pendientes.append(vecino)
        # No existe una ruta válida
        return None

    def obtener_orden_cobertura(self, zona):
        """Genera un orden de cobertura en zigzag de la zona."""

        cuadrantes = [
            cuadrante for cuadrante in zona.cuadrantes
            if not cuadrante.obstaculo
        ]

        cuadrantes.sort(
            key=lambda c: (c.y, c.x if c.y % 2 == 0 else -c.x)
        )

        return [
            (zona.nombre, c.x, c.y)
            for c in cuadrantes
        ]


    def seleccionar_objetivo(self, robot, vivienda):
        origen = (robot.zona_actual, robot.x, robot.y)

        # Recuperar el objetivo pendiente tras una recarga
        if robot.objetivo_pendiente is not None:

            destino = robot.objetivo_pendiente

            ruta = self.calcular_ruta(
                vivienda, origen, destino
            )

            if ruta is not None:
                return destino, ruta

            return None
        if robot.zona_limpieza is None:
            robot.zona_limpieza = robot.zona_actual

        zonas_ordenadas = sorted(
            vivienda.zonas.values(),
            key=lambda zona: zona.nombre != robot.zona_limpieza
        )

        for zona in zonas_ordenadas:

            # Cambiar de habitación
            if zona.nombre != robot.zona_limpieza:
                robot.zona_limpieza = zona.nombre
                robot.objetivos_pasada.clear()
                robot.sentido_pasada = 1
                robot.numero_pasada = 1

            orden = self.obtener_orden_cobertura(zona)

            # Obtener únicamente los cuadrantes alcanzables
            rutas = {}

            for destino in orden:
                ruta = self.calcular_ruta(
                    vivienda, origen, destino
                )

                if ruta is not None:
                    rutas[destino] = ruta

            # Comprobar si queda suciedad pendiente o desconocida
            if not any(
                robot.suciedad_detectada.get(destino) != 0
                for destino in rutas
            ):
                continue

            # Buscar objetivos de la pasada actual
            for intento in range(2):

                if robot.numero_pasada == 1:

                    recorrido = orden

                else:

                    recorrido = sorted(
                        rutas.keys(),
                        key=lambda destino: (
                            len(rutas[destino]),
                            -(robot.suciedad_detectada.get(destino) or 0)
                        )
                    )

                for destino in recorrido:

                    if destino in robot.objetivos_pasada:
                        continue

                    if destino not in rutas:
                        continue

                    # Ignorar cuadrantes limpios únicamente durante los repasos
                    if robot.numero_pasada > 1:
                        if robot.suciedad_detectada.get(destino) == 0:
                            continue

                    if robot.numero_pasada > 1:
                        print("\n--- DECISIÓN DEL ROBOT ---")
                        print("Posición actual:", origen)
                        print("Objetivo elegido:", destino)
                        print("Ruta elegida:", rutas[destino])

                        for posicion in rutas:
                            suciedad = robot.suciedad_detectada.get(posicion)

                            if suciedad is not None and suciedad > 0:
                                print(
                                    "Cuadrante:", posicion,
                                    "| Suciedad:", round(suciedad, 2),
                                    "| Distancia:", len(rutas[posicion]),
                                    "| Visitado:", posicion in robot.objetivos_pasada
                                )
                    if destino == origen:

                        suciedad = self.detectar_suciedad(robot, vivienda)

                        if suciedad is not None and suciedad > 0:
                            robot.objetivo_pendiente = destino
                            return destino, []

                        robot.objetivos_pasada.add(destino)
                        continue

                    robot.objetivo_pendiente = destino
                    return destino, rutas[destino]

                # Comenzar otra pasada en sentido contrario
                robot.objetivos_pasada.clear()
                robot.sentido_pasada *= -1
                robot.numero_pasada += 1

        return None

    def iterar_movimiento_limpieza(self, robot, vivienda, x, y, zona_destino, cargador):
        origen = (robot.zona_actual, robot.x, robot.y)
        destino = (zona_destino, x, y)

        # Comprobar que el movimiento es válido
        if destino not in vivienda.obtener_vecinos(*origen):
            return False

        # Comprobar la autonomía antes de avanzar
        if cargador is None:
            return False

        consumo_regreso = self.calcular_bateria_regreso(
            vivienda, destino, cargador
        )

        if consumo_regreso is None:
            return False

        consumo_maximo = (
            self.CONSUMO_MOVIMIENTO
            + self.CONSUMO_MAX_LIMPIEZA
        )

        reserva = consumo_regreso + self.MARGEN_BATERIA

        if robot.obtener_bateria() < consumo_maximo + reserva:
            return False

        inicio_x = robot.pos_x
        inicio_y = robot.pos_y
        misma_zona = origen[0] == destino[0]
        progreso = 0.0

        try:
            while progreso < 1.0:

                # Detectar qué cuadrante está recorriendo
                posicion = origen if progreso < 0.5 else destino
                cuadrante = vivienda.obtener_cuadrante(*posicion)

                suciedad = cuadrante.suciedad
                bateria = robot.obtener_bateria()

                # Calcular velocidad y potencia mediante fuzzy
                velocidad, potencia = (
                    self.controlador_fuzzy.calcular_parametros(
                        suciedad, bateria
                    )
                )

                if velocidad <= 0:
                    return False

                if cuadrante.esta_limpio():
                    potencia = 0

                robot.establecer_velocidad(velocidad)
                robot.establecer_potencia(potencia)

                # Calcular el siguiente pequeño desplazamiento
                limite = 0.5 if progreso < 0.5 else 1.0

                avance = min(
                    0.25 * (velocidad / 100),
                    limite - progreso
                )

                # Consumo proporcional al desplazamiento
                consumo = self.CONSUMO_MOVIMIENTO * avance

                # Limpiar mientras avanza
                if potencia > 0:
                    cantidad, consumo_limpieza = (
                        self.calcular_limpieza_tramo(
                            velocidad, potencia, avance
                        )
                    )

                    cuadrante.limpiar(cantidad)
                    consumo += consumo_limpieza

                robot.consumir_bateria(consumo)

                # Actualizar la memoria del robot
                robot.suciedad_detectada[posicion] = (
                    cuadrante.suciedad
                )

                progreso += avance

                # Actualizar la posición visual
                if misma_zona:
                    robot.pos_x = inicio_x + (x - inicio_x) * progreso
                    robot.pos_y = inicio_y + (y - inicio_y) * progreso

                elif progreso >= 0.5:
                    robot.moverse(zona_destino, x, y)

                yield robot.estado

            robot.moverse(zona_destino, x, y)
            self.detectar_suciedad(robot, vivienda)

            return True

        finally:
            robot.pos_x = float(robot.x)
            robot.pos_y = float(robot.y)
            robot.establecer_velocidad(0)
            robot.establecer_potencia(0)

    # Desplazamiento progresivo y ejecución síncrona
    def iterar_movimiento(self, robot, vivienda, x, y, zona_destino=None, limpiar=False, cargador=None):
        """Cede el control en cada avance visual; devuelve si se completó el paso."""
        if limpiar:
            return (yield from self.iterar_movimiento_limpieza(robot,vivienda,x,y,zona_destino or robot.zona_actual,cargador))
        consumo = self.CONSUMO_MOVIMIENTO
        if zona_destino is None:
            zona_destino = robot.zona_actual
        origen = (robot.zona_actual, robot.x, robot.y)
        destino = (zona_destino, x, y)
        if destino not in vivienda.obtener_vecinos(*origen):
            return False
        if robot.obtener_bateria() < consumo:
            return False
        velocidad, _ = self.controlador_fuzzy.calcular_parametros(
            0,
            robot.obtener_bateria()
        )
        if velocidad <= 0:
            return False
        robot.establecer_velocidad(velocidad)
        robot.establecer_potencia(0)
        try:
            if zona_destino == robot.zona_actual:
                inicio_x = robot.pos_x
                inicio_y = robot.pos_y
                avance = 0.25 * (velocidad / 100)
                progreso = 0.0
                while progreso < 1:
                    progreso = min(1.0, progreso + avance)
                    robot.pos_x = inicio_x + (x - inicio_x) * progreso
                    robot.pos_y = inicio_y + (y - inicio_y) * progreso
                    if progreso < 1:
                        yield robot.estado
            robot.consumir_bateria(consumo)
            robot.moverse(zona_destino, x, y)
            self.detectar_suciedad(robot, vivienda)
            yield robot.estado
            return True
        finally:
            robot.pos_x = float(robot.x)
            robot.pos_y = float(robot.y)
            robot.establecer_velocidad(0)

    def mover_robot(self, robot, vivienda, x, y, zona_destino=None):
        """Versión síncrona de un desplazamiento entre cuadrantes vecinos."""
        return self.ejecutar_generador(
            self.iterar_movimiento(
                robot, vivienda, x, y, zona_destino
            )
        )

    def iterar_ruta(self, robot, vivienda, ruta,limpiar=False, cargador=None):
        """Recorre una ruta y cede el control en cada avance del robot."""
        try:
            if ruta is None:
                return False
            for zona, x, y in ruta:
                resultado = yield from self.iterar_movimiento(robot, vivienda, x, y, zona,limpiar=limpiar,cargador=cargador)
                if not resultado:
                    print("No se puede continuar la ruta.")
                    return False
                print(f"Robot en {zona}, cuadrante ({x}, {y})")
            return True
        finally:
            robot.establecer_velocidad(0)
            robot.establecer_potencia(0)

    def seguir_ruta(self, robot, vivienda, ruta):
        """Versión síncrona del recorrido de una ruta."""
        return self.ejecutar_generador(
            self.iterar_ruta(robot, vivienda, ruta)
        )

    def ejecutar_generador(self, generador):
        """Consume un generador y recupera el valor de su return."""
        try:
            while True:
                next(generador)
        except StopIteration as resultado:
            return resultado.value

    def detectar_suciedad(self, robot, vivienda):
        cuadrante = robot.obtener_cuadrante_actual(vivienda)

        if cuadrante is None or cuadrante.obstaculo:
            return None

        posicion = (robot.zona_actual, robot.x, robot.y)

        robot.suciedad_detectada[posicion] = cuadrante.suciedad

        return cuadrante.suciedad

    # Limpieza de cuadrantes
    def actualizar_parametros(self, robot, vivienda):
        """Calcula y aplica velocidad y potencia difusas al cuadrante actual."""
        cuadrante = robot.obtener_cuadrante_actual(vivienda)
        if cuadrante is None or cuadrante.obstaculo:
            return False
        suciedad = cuadrante.suciedad
        bateria = robot.obtener_bateria()
        velocidad, potencia = self.controlador_fuzzy.calcular_parametros(
            suciedad,
            bateria
        )
        robot.establecer_velocidad(velocidad)
        robot.establecer_potencia(potencia)
        return velocidad, potencia
    
    def calcular_limpieza_tramo(self, velocidad, potencia, fraccion):
        # Normalizar velocidad y potencia
        v = velocidad / 100
        p = potencia / 100

        # Calcular suciedad eliminada durante el tramo
        cantidad_limpieza = (40 + 40 * p * (1 - 0.5 * v)) * fraccion

        # Calcular consumo energético de la limpieza
        consumo = (0.5 + 0.3 * v + 0.7 * p) * fraccion

        return cantidad_limpieza, consumo
    
    def iterar_limpieza_adicional(self, robot, vivienda, cargador):

        cuadrante = robot.obtener_cuadrante_actual(vivienda)

        if cuadrante is None or cuadrante.obstaculo:
            return False

        origen = (robot.zona_actual, robot.x, robot.y)

        consumo_regreso = self.calcular_bateria_regreso(
            vivienda, origen, cargador
        )

        if consumo_regreso is None:
            return False

        reserva = consumo_regreso + self.MARGEN_BATERIA
        ha_limpiado = False

        try:
            # Máximo de dos intervalos adicionales de limpieza
            for _ in range(2):

                umbral_suciedad = 30 if robot.numero_pasada == 1 else 0

                if cuadrante.suciedad <= umbral_suciedad:
                    break

                _, potencia = self.controlador_fuzzy.calcular_parametros(
                    cuadrante.suciedad,
                    robot.obtener_bateria()
                )

                if potencia <= 0:
                    break

                cantidad, consumo = self.calcular_limpieza_tramo(
                    0, potencia, 0.25
                )

                # Garantizar que puede regresar al cargador
                if robot.obtener_bateria() < consumo + reserva:
                    break

                robot.establecer_velocidad(0)
                robot.establecer_potencia(potencia)

                cuadrante.limpiar(cantidad)
                robot.consumir_bateria(consumo)

                self.detectar_suciedad(robot, vivienda)
                ha_limpiado = True

                yield robot.estado

            return ha_limpiado

        finally:
            robot.establecer_potencia(0)

    def limpiar_cuadrante(self, robot, vivienda):
        """Realiza una iteración de limpieza y descuenta su consumo simulado."""
        cuadrante = robot.obtener_cuadrante_actual(vivienda)
        if cuadrante is None or cuadrante.obstaculo:
            return False
        if cuadrante.esta_limpio():
            return False
        if robot.obtener_bateria() <= 0:
            return False
        # Calcular velocidad y potencia mediante lógica difusa
        resultado = self.actualizar_parametros(robot, vivienda)
        if resultado is False:
            return False
        velocidad, potencia = resultado
        cantidad_limpieza, consumo = self.calcular_limpieza_tramo(
            velocidad,
            potencia,
            1.0
        )
        # Comprobar que existe batería suficiente
        if robot.obtener_bateria() < consumo:
            return False
        # Limpiar el cuadrante
        cuadrante.limpiar(cantidad_limpieza)
        self.detectar_suciedad(robot, vivienda)
        # Consumir batería
        robot.consumir_bateria(consumo)
        return True

    # Autonomía y regreso al cargador

    def calcular_bateria_regreso(self, vivienda, origen, cargador):
        """Devuelve el coste de regreso en puntos de batería o None si no hay ruta."""
        destino = (cargador.zona, cargador.x, cargador.y)
        ruta = self.calcular_ruta(
            vivienda, origen, destino
        )
        if ruta is None:
            return None
        return len(ruta) * self.CONSUMO_MOVIMIENTO

    def debe_regresar(self, suciedad, bateria, reserva):
        """Aplica primero la reserva obligatoria y después la decisión difusa."""
        # Condición obligatoria de seguridad
        if bateria < reserva + self.CONSUMO_MAX_LIMPIEZA:
            print("Reserva de batería alcanzada.")
            return True
        # Calcular batería disponible para limpiar
        bateria_disponible = max(0, bateria - reserva)
        # Evaluar la decisión difusa
        urgencia = self.controlador_fuzzy.calcular_urgencia_regreso(
            suciedad,
            bateria_disponible
        )
        if urgencia >= self.UMBRAL_REGRESO:
            print(f"Urgencia de regreso: {urgencia:.2f}")
            print("Decisión difusa: regresar al cargador.")
            return True
        return False

    def iterar_regreso_base(self, robot, vivienda, cargador):
        """Calcula y recorre progresivamente la ruta hasta el cargador."""
        origen = (robot.zona_actual, robot.x, robot.y)
        destino = (cargador.zona, cargador.x, cargador.y)
        ruta = self.calcular_ruta(
            vivienda, origen, destino
        )
        if ruta is None:
            print("No existe una ruta hasta el cargador.")
            return False
        bateria_necesaria = (
            len(ruta) * self.CONSUMO_MOVIMIENTO
        )
        print("\nREGRESANDO A LA BASE")
        print(f"Ruta: {ruta}")
        print(f"Batería necesaria: {bateria_necesaria:.2f}%")
        if robot.obtener_bateria() < bateria_necesaria:
            print("Batería insuficiente para regresar.")
            return False
        resultado = yield from self.iterar_ruta(
            robot, vivienda, ruta
        )
        if not resultado:
            return False
        if cargador.esta_robot_en_cargador(robot):
            print("Robot en la base de carga.")
            return True
        return False

    def regresar_base(self, robot, vivienda, cargador):
        """Versión síncrona del regreso a la base."""
        return self.ejecutar_generador(
            self.iterar_regreso_base(
                robot, vivienda, cargador
            )
        )

    # Máquina de estados

    def iterar_limpieza(self, robot, vivienda, cargador):
        """Ejecuta la máquina de estados y cede el control para actualizar la vista."""
        robot.estado = EstadoRobot.BUSCAR_ZONA
        progreso_desde_recarga = True
        motivo_regreso = None
        try:
            # El mapa y la posición inicial deben ser válidos antes de navegar.
            origen = (robot.zona_actual, robot.x, robot.y)
            base = (cargador.zona, cargador.x, cargador.y)
            if self.calcular_ruta(vivienda, origen, base) is None:
                print("Posición inicial o cargador inaccesible.")
                robot.estado = EstadoRobot.ERROR
                robot.establecer_velocidad(0)
                robot.establecer_potencia(0)
                yield robot.estado
                return

            while robot.estado not in (
                EstadoRobot.FINALIZADO,
                EstadoRobot.ERROR
            ):
                # ESTADO: BUSCAR ZONA
                if robot.estado == EstadoRobot.BUSCAR_ZONA:
                    if all(
                        robot.suciedad_detectada.get((zona.nombre, cuadrante.x, cuadrante.y)) == 0
                        for zona in vivienda.zonas.values()
                        for cuadrante in zona.cuadrantes
                        if not cuadrante.obstaculo
                    ):
                        print("\nToda la vivienda está limpia.")
                        motivo_regreso = "finalizar"
                        robot.estado = EstadoRobot.REGRESAR_BASE
                    else:
                        objetivo = self.seleccionar_objetivo(
                            robot, vivienda
                        )
                        if objetivo is None:
                            print("No quedan objetivos alcanzables.")
                            motivo_regreso = "error"
                            robot.estado = EstadoRobot.REGRESAR_BASE
                        else:
                            destino, ruta = objetivo
                            cuadrante = vivienda.obtener_cuadrante(
                                *destino
                            )
                            consumo_ida = (
                                len(ruta) * self.CONSUMO_MOVIMIENTO
                            )
                            consumo_regreso = self.calcular_bateria_regreso(
                                vivienda, destino, cargador
                            )
                            if consumo_regreso is None:
                                robot.estado = EstadoRobot.ERROR
                            else:
                                reserva = (
                                    consumo_regreso + self.MARGEN_BATERIA
                                )
                                bateria_prevista = (
                                    robot.obtener_bateria() - consumo_ida
                                )
                                regresar = (
                                    bateria_prevista < reserva + self.CONSUMO_MAX_LIMPIEZA
                                )

                                if regresar:
                                    motivo_regreso = "recargar"
                                    robot.estado = EstadoRobot.REGRESAR_BASE
                                else:
                                    print(f"\nObjetivo: {destino}")
                                    print(f"Ruta calculada: {ruta}")
                                    robot.estado = EstadoRobot.NAVEGAR
                # ESTADO: NAVEGAR
                elif robot.estado == EstadoRobot.NAVEGAR:

                    for zona, x, y in ruta:

                        destino_tramo = (zona, x, y)

                        consumo_regreso = self.calcular_bateria_regreso(
                            vivienda, destino_tramo, cargador
                        )

                        if consumo_regreso is None:
                            motivo_regreso = "error"
                            robot.estado = EstadoRobot.REGRESAR_BASE
                            break

                        consumo_necesario = (
                            self.CONSUMO_MOVIMIENTO
                            + self.CONSUMO_MAX_LIMPIEZA
                            + consumo_regreso
                            + self.MARGEN_BATERIA
                        )

                        if robot.obtener_bateria() < consumo_necesario:
                            motivo_regreso = "recargar"
                            robot.estado = EstadoRobot.REGRESAR_BASE
                            break

                        memoria_anterior = robot.suciedad_detectada.copy()

                        resultado = yield from self.iterar_movimiento(
                            robot, vivienda, x, y, zona,
                            limpiar=True,
                            cargador=cargador
                        )

                        if not resultado:
                            motivo_regreso = "error"
                            robot.estado = EstadoRobot.REGRESAR_BASE
                            break

                        # Registrar los cuadrantes atravesados durante la primera pasada
                        if robot.numero_pasada == 1:
                            if zona == robot.zona_limpieza:
                                robot.objetivos_pasada.add((zona, x, y))

                    else:
                        robot.estado = EstadoRobot.EVALUAR_BATERIA
                # ESTADO: EVALUAR BATERÍA
                elif robot.estado == EstadoRobot.EVALUAR_BATERIA:

                    if (yield from self.iterar_limpieza_adicional(
                        robot, vivienda, cargador
                    )):
                        progreso_desde_recarga = True

                    self.detectar_suciedad(robot, vivienda)

                    robot.objetivos_pasada.add(
                        (robot.zona_actual, robot.x, robot.y)
                    )

                    robot.objetivo_pendiente = None

                    robot.estado = EstadoRobot.BUSCAR_ZONA
                # ESTADO: LIMPIAR
                elif robot.estado == EstadoRobot.LIMPIAR:
                    if self.limpiar_cuadrante(robot, vivienda):
                        progreso_desde_recarga = True
                        print(
                            f"Suciedad: {cuadrante.suciedad:.2f}% | "
                            f"Batería: {robot.bateria:.2f}% | "
                            f"Velocidad: {robot.velocidad:.2f}% | "
                            f"Potencia: {robot.potencia:.2f}%"
                        )
                        robot.estado = EstadoRobot.EVALUAR_BATERIA
                    else:
                        motivo_regreso = "error"
                        robot.estado = EstadoRobot.REGRESAR_BASE
                # ESTADO: REGRESAR A BASE
                elif robot.estado == EstadoRobot.REGRESAR_BASE:
                    if not (yield from self.iterar_regreso_base(
                        robot, vivienda, cargador
                    )):
                        robot.estado = EstadoRobot.ERROR
                    elif motivo_regreso == "finalizar":
                        robot.estado = EstadoRobot.FINALIZADO
                    elif motivo_regreso == "error":
                        robot.estado = EstadoRobot.ERROR
                    elif not progreso_desde_recarga:
                        print("Autonomía insuficiente tras recargar.")
                        robot.estado = EstadoRobot.ERROR
                    else:
                        robot.estado = EstadoRobot.CARGAR
                # ESTADO: CARGAR
                elif robot.estado == EstadoRobot.CARGAR:
                    print("\nRECARGANDO BATERÍA")
                    print(f"Batería inicial: {robot.bateria:.2f}%")
                    if cargador.recargar_robot(robot):
                        print(f"Batería recargada: {robot.bateria:.2f}%")
                        print("Reanudando limpieza automática.")
                        progreso_desde_recarga = False
                        robot.estado = EstadoRobot.BUSCAR_ZONA
                    else:
                        robot.estado = EstadoRobot.ERROR
                if robot.estado in (
                    EstadoRobot.FINALIZADO,
                    EstadoRobot.ERROR
                ):
                    robot.establecer_velocidad(0)
                    robot.establecer_potencia(0)
                yield robot.estado
        finally:
            robot.establecer_velocidad(0)
            robot.establecer_potencia(0)

    def limpiar_vivienda(self, robot, vivienda, cargador):
        """Ejecuta la simulación completa; devuelve True si finaliza correctamente."""
        estado_anterior = None
        for estado in self.iterar_limpieza(
            robot, vivienda, cargador
        ):
            if estado != estado_anterior:
                print(f"Estado: {estado.value}")
                estado_anterior = estado
        return robot.estado == EstadoRobot.FINALIZADO
