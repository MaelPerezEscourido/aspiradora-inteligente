from Modelo.vivienda import Vivienda
from Modelo.robot import Robot
from Control.controlador import Controlador
from Modelo.cargador import Cargador
from Vista.vista import Vista


def main():

    # Crear vivienda
    vivienda = Vivienda()
    vivienda.agregar_zona("Salon", 2, 2)

    # Asignar suciedad
    vivienda.obtener_cuadrante("Salon", 0, 0).establecer_suciedad(70)
    vivienda.obtener_cuadrante("Salon", 1, 0).establecer_suciedad(30)
    vivienda.obtener_cuadrante("Salon", 0, 1).establecer_suciedad(90)

    # Colocar un obstáculo en el cuadrante (1, 0)
    vivienda.establecer_obstaculo("Salon", 1, 0)

    # Crear una segunda habitación
    vivienda.agregar_zona("Cocina", 2, 2)

    # Asignar suciedad a la cocina
    vivienda.obtener_cuadrante("Cocina", 0, 0).establecer_suciedad(100)
    vivienda.obtener_cuadrante("Cocina", 1, 0).establecer_suciedad(95)
    vivienda.obtener_cuadrante("Cocina", 0, 1).establecer_suciedad(40)

    # Conectar las habitaciones
    vivienda.conectar_zonas(
        "Salon", 1, 1,
        "Cocina", 0, 1
    )

    # Crear robot
    robot = Robot(bateria=35)
    robot.actualizar_posicion("Salon", 0, 0)

    # Crear controlador y vista
    controlador = Controlador()
    vista = Vista()

    # Crear cargador
    cargador = Cargador("Salon", 0, 0)

    # Estado inicial
    print("\nANTES DE LIMPIAR")
    vista.mostrar_estado_robot(robot)
    vista.mostrar_vivienda(vivienda)

    # Limpiar toda la vivienda automáticamente
    print("\nINICIANDO LIMPIEZA AUTOMÁTICA")
    controlador.limpiar_vivienda(robot, vivienda, cargador)

    # Estado final
    print("\nDESPUÉS DE LIMPIAR")
    vista.mostrar_estado_robot(robot)
    vista.mostrar_vivienda(vivienda)


if __name__ == "__main__":
    main()
