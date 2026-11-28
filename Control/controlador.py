"""Coordinación de la limpieza automática y la navegación del robot."""

from collections import deque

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

    def seleccionar_objetivo(self, robot, vivienda):
        """Prioriza la suciedad media de la zona y el cuadrante sucio alcanzable."""
        origen = (robot.zona_actual, robot.x, robot.y)
        # Ordenar las zonas de mayor a menor suciedad media
        zonas_ordenadas = sorted(
            vivienda.zonas.values(),
            key=lambda zona: zona.calcular_suciedad(),
            reverse=True
        )
        for zona in zonas_ordenadas:
            # Obtener los cuadrantes sucios sin obstáculos
            candidatos = [
                cuadrante for cuadrante in zona.cuadrantes
                if not cuadrante.obstaculo
                and not cuadrante.esta_limpio()
            ]
            # Ordenar los cuadrantes de mayor a menor suciedad
            candidatos.sort(
                key=lambda cuadrante: cuadrante.suciedad,
                reverse=True
            )
            for cuadrante in candidatos:
                destino = (
                    zona.nombre,
                    cuadrante.x,
                    cuadrante.y
                )
                ruta = self.calcular_ruta(
                    vivienda, origen, destino
                )
                if ruta is not None:
                    return destino, ruta
        return None

    # Desplazamiento progresivo y ejecución síncrona

    def iterar_movimiento(self, robot, vivienda, x, y, zona_destino=None):
        """Cede el control en cada avance visual; devuelve si se completó el paso."""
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

    def iterar_ruta(self, robot, vivienda, ruta):
        """Recorre una ruta y cede el control en cada avance del robot."""
        try:
            if ruta is None:
                return False
            for zona, x, y in ruta:
                resultado = yield from self.iterar_movimiento(
                    robot, vivienda, x, y, zona
                )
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
        # Normalizar los valores entre 0 y 1
        v = velocidad / 100
        p = potencia / 100
        # Calcular cantidad de suciedad eliminada
        cantidad_limpieza = 5 + 15 * p * (1 - 0.5 * v)
        # Calcular consumo energético
        consumo = 0.5 + 0.3 * v + 0.7 * p
        # Comprobar que existe batería suficiente
        if robot.obtener_bateria() < consumo:
            return False
        # Limpiar el cuadrante
        cuadrante.limpiar(cantidad_limpieza)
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
                        zona.esta_limpia()
                        for zona in vivienda.zonas.values()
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
                                if self.debe_regresar(
                                    cuadrante.suciedad,
                                    bateria_prevista,
                                    reserva
                                ):
                                    motivo_regreso = "recargar"
                                    robot.estado = EstadoRobot.REGRESAR_BASE
                                else:
                                    print(f"\nObjetivo: {destino}")
                                    print(f"Ruta calculada: {ruta}")
                                    robot.estado = EstadoRobot.NAVEGAR
                # ESTADO: NAVEGAR
                elif robot.estado == EstadoRobot.NAVEGAR:
                    if (yield from self.iterar_ruta(robot, vivienda, ruta)):
                        robot.estado = EstadoRobot.EVALUAR_BATERIA
                    else:
                        motivo_regreso = "error"
                        robot.estado = EstadoRobot.REGRESAR_BASE
                # ESTADO: EVALUAR BATERÍA
                elif robot.estado == EstadoRobot.EVALUAR_BATERIA:
                    if cuadrante.esta_limpio():
                        robot.estado = EstadoRobot.BUSCAR_ZONA
                    elif self.debe_regresar(
                        cuadrante.suciedad,
                        robot.obtener_bateria(),
                        reserva
                    ):
                        motivo_regreso = "recargar"
                        robot.estado = EstadoRobot.REGRESAR_BASE
                    else:
                        robot.estado = EstadoRobot.LIMPIAR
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
