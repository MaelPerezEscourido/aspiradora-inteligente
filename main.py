from Modelo.vivienda import Vivienda
from Modelo.robot import Robot
from Control.controlador import Controlador
from Modelo.cargador import Cargador
from Vista.vista import Vista
from Control.reproductor import Reproductor
import pygame


def crear_escenario():

    # Crear vivienda
    vivienda = Vivienda()
    vivienda.agregar_zona("Salon", 8, 8)

    # Asignar suciedad
    for cuadrante in vivienda.obtener_zona("Salon").cuadrantes:
        cuadrante.establecer_suciedad(((cuadrante.x + 3 * cuadrante.y) % 11) * 10)

    vivienda.obtener_cuadrante("Salon", 0, 0).establecer_suciedad(70)
    vivienda.obtener_cuadrante("Salon", 1, 0).establecer_suciedad(30)
    vivienda.obtener_cuadrante("Salon", 0, 1).establecer_suciedad(90)

    # Mobiliario del salón
    obstaculos_salon = [
        # Mueble de televisión
        (0, 2), (0, 3), (0, 4), (0, 5),
        # Sofá chaise longue
        (5, 2), (5, 3), (5, 4), (5, 5), (4, 5),
        # Mesa de centro
        (2, 3), (2, 4),
        # Planta
        (1, 0),
        # Mesa auxiliar
        (5, 6),
        # Lámpara
        (6, 6)
    ]

    for x, y in obstaculos_salon:
        vivienda.obtener_cuadrante("Salon", x, y).establecer_suciedad(0)
        vivienda.establecer_obstaculo("Salon", x, y)

    # Crear una segunda habitación
    vivienda.agregar_zona("Cocina", 3, 5)

    # Asignar suciedad a la cocina
    for cuadrante in vivienda.obtener_zona("Cocina").cuadrantes:
        cuadrante.establecer_suciedad(
            ((2 * cuadrante.x + 5 * cuadrante.y + 4) % 11) * 10
        )

    # Mobiliario de la cocina
    for x, y in [(1, 0), (2, 0), (3, 0), (3, 2), (4, 2)]:
        vivienda.obtener_cuadrante("Cocina", x, y).establecer_suciedad(0)
        vivienda.establecer_obstaculo("Cocina", x, y)

    # Conectar las habitaciones
    vivienda.conectar_zonas(
        "Salon", 7, 3,
        "Cocina", 0, 1
    )

    # Crear pasillo
    vivienda.agregar_zona("Pasillo", 4, 2)

    # Asignar suciedad al pasillo
    for cuadrante in vivienda.obtener_zona("Pasillo").cuadrantes:
        cuadrante.establecer_suciedad(
            20 + ((3 * cuadrante.x + 2 * cuadrante.y + 1) % 9) * 10
        )

    # Conectar el salón con el pasillo
    vivienda.conectar_zonas(
        "Salon", 3, 7,
        "Pasillo", 0, 0
    )

    # Crear dormitorio
    vivienda.agregar_zona("Dormitorio", 5, 6)

    # Asignar suciedad al dormitorio
    for cuadrante in vivienda.obtener_zona("Dormitorio").cuadrantes:
        cuadrante.establecer_suciedad(
            ((4 * cuadrante.x + 7 * cuadrante.y + 2) % 9) * 10
        )

    # Conectar el pasillo con el dormitorio
    vivienda.conectar_zonas(
        "Pasillo", 1, 2,
        "Dormitorio", 0, 2
    )

    # Obstáculos de la cama
    for x in (4, 5):
        for y in (0, 1, 2):
            vivienda.obtener_cuadrante("Dormitorio", x, y).establecer_suciedad(0)
            vivienda.establecer_obstaculo("Dormitorio", x, y)

    # Obstáculos del escritorio y la silla
    for x, y in [(1, 0), (2, 0), (2, 1)]:
        vivienda.obtener_cuadrante("Dormitorio", x, y).establecer_suciedad(0)
        vivienda.establecer_obstaculo("Dormitorio", x, y)

    # Crear robot
    robot = Robot(bateria=35)
    robot.actualizar_posicion("Salon", 0, 0)

    return vivienda, robot, Cargador("Salon", 0, 0), Controlador()


def ejecutar_fotograma(reproductor, vista, segundos):
    """Procesa entradas antes de avanzar y dibuja también durante la pausa."""
    acciones = vista.recoger_acciones()
    if "salir" in acciones:
        return False
    for accion in acciones:
        reproductor.aplicar_accion(accion)
        if accion == "reiniciar":
            vista.reiniciar_presentacion()
    # El tiempo anterior a una acción no pertenece al nuevo estado.
    reproductor.actualizar(0 if acciones else segundos)
    vista.dibujar(reproductor.robot, reproductor.vivienda, reproductor.cargador,
                  reproductor.estado, reproductor.multiplicador, reproductor.controlador.calcular_ruta)
    return True


def main():
    reproductor = Reproductor(crear_escenario)
    vista = Vista()
    reloj = pygame.time.Clock()
    try:
        vista.dibujar(reproductor.robot, reproductor.vivienda, reproductor.cargador,
                      reproductor.estado, reproductor.multiplicador, reproductor.controlador.calcular_ruta)
        while ejecutar_fotograma(reproductor, vista, reloj.tick(60) / 1000):
            pass
    finally:
        try:
            reproductor.cerrar()
        finally:
            vista.cerrar()


if __name__ == "__main__":
    main()
