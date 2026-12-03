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

    # Colocar un obstáculo en el cuadrante (1, 0)
    for x, y in [(1, 0), (3, 1), (5, 2), (2, 4), (6, 5), (4, 6)]:
        vivienda.establecer_obstaculo("Salon", x, y)

    # Crear una segunda habitación
    vivienda.agregar_zona("Cocina", 2, 2)

    # Asignar suciedad a la cocina
    vivienda.obtener_cuadrante("Cocina", 0, 0).establecer_suciedad(100)
    vivienda.obtener_cuadrante("Cocina", 1, 0).establecer_suciedad(95)
    vivienda.obtener_cuadrante("Cocina", 0, 1).establecer_suciedad(40)

    # Conectar las habitaciones
    vivienda.conectar_zonas(
        "Salon", 7, 3,
        "Cocina", 0, 1
    )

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
