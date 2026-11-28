"""Pruebas de regresión del prototipo sin interfaz gráfica."""
import io
import unittest
from contextlib import redirect_stdout

from Control.controlador import Controlador
from Modelo.cargador import Cargador
from Modelo.cuadrante import Cuadrante
from Modelo.robot import EstadoRobot, Robot
from Modelo.vivienda import Vivienda


def crear_escenario(bateria):
    vivienda = Vivienda()
    for nombre in ('Salon', 'Cocina'):
        vivienda.agregar_zona(nombre, 2, 2)
    for zona, x, y, suciedad in (
        ('Salon', 0, 0, 70), ('Salon', 1, 0, 30), ('Salon', 0, 1, 90),
        ('Cocina', 0, 0, 100), ('Cocina', 1, 0, 95), ('Cocina', 0, 1, 40),
    ):
        vivienda.obtener_cuadrante(zona, x, y).establecer_suciedad(suciedad)
    vivienda.establecer_obstaculo('Salon', 1, 0)
    vivienda.conectar_zonas('Salon', 1, 1, 'Cocina', 0, 1)
    robot = Robot(bateria=bateria)
    robot.actualizar_posicion('Salon', 0, 0)
    return vivienda, robot, Cargador('Salon', 0, 0)


class TestPrototipo(unittest.TestCase):
    def setUp(self):
        self.control = Controlador()
        self.salida = io.StringIO()
        self.contexto = redirect_stdout(self.salida)
        self.contexto.__enter__()
        self.addCleanup(self.contexto.__exit__, None, None, None)

    def comprobar_limpieza(self, bateria, bateria_final):
        vivienda, robot, cargador = crear_escenario(bateria)
        estados = list(self.control.iterar_limpieza(robot, vivienda, cargador))
        self.assertIn(EstadoRobot.CARGAR, estados)
        self.assertEqual(estados[-1], EstadoRobot.FINALIZADO)
        self.assertTrue(all(z.esta_limpia() for z in vivienda.zonas.values()))
        self.assertTrue(cargador.esta_robot_en_cargador(robot))
        self.assertAlmostEqual(robot.bateria, bateria_final, places=2)
        self.assertEqual((robot.velocidad, robot.potencia), (0, 0))
        return estados

    def test_recarga_antes_de_salir(self):
        estados = self.comprobar_limpieza(12, 49.40)
        self.assertLess(estados.index(EstadoRobot.CARGAR), estados.index(EstadoRobot.NAVEGAR))

    def test_recarga_durante_limpieza(self):
        estados = self.comprobar_limpieza(35, 55.84)
        self.assertLess(estados.index(EstadoRobot.LIMPIAR), estados.index(EstadoRobot.CARGAR))

    def test_bfs_y_obstaculos(self):
        vivienda, _, _ = crear_escenario(100)
        origen = ('Salon', 0, 0)
        destino = ('Cocina', 0, 0)
        self.assertEqual(self.control.calcular_ruta(vivienda, origen, destino), [
            ('Salon', 0, 1), ('Salon', 1, 1), ('Cocina', 0, 1), destino])
        self.assertEqual(self.control.calcular_ruta(vivienda, origen, origen), [])
        self.assertIsNone(self.control.calcular_ruta(vivienda, origen, ('Salon', 1, 0)))
        vivienda.establecer_obstaculo('Salon', 1, 1)
        self.assertIsNone(self.control.calcular_ruta(vivienda, origen, destino))

    def test_prioridad_de_zona(self):
        vivienda, robot, _ = crear_escenario(100)
        destino, _ = self.control.seleccionar_objetivo(robot, vivienda)
        self.assertEqual(destino, ('Cocina', 0, 0))

    def test_movimiento_progresivo(self):
        vivienda = Vivienda()
        vivienda.agregar_zona('Salon', 1, 2)
        vivienda.obtener_cuadrante('Salon', 1, 0).establecer_suciedad(90)
        robot = Robot()
        robot.actualizar_posicion('Salon', 0, 0)
        cargador = Cargador('Salon', 0, 0)
        ida, regreso = [], []
        for estado in self.control.iterar_limpieza(robot, vivienda, cargador):
            if estado == EstadoRobot.NAVEGAR:
                ida.append((robot.pos_x, robot.x))
            elif estado == EstadoRobot.REGRESAR_BASE:
                regreso.append((robot.pos_x, robot.x))
        self.assertTrue(any(0 < px < 1 and x == 0 for px, x in ida))
        self.assertTrue(any(0 < px < 1 and x == 1 for px, x in regreso))
        self.assertEqual(robot.estado, EstadoRobot.FINALIZADO)
        self.assertAlmostEqual(robot.bateria, 89.39, places=2)

    def test_cargador_fuera_de_alcance(self):
        vivienda, robot, cargador = crear_escenario(100)
        robot.actualizar_posicion('Cocina', 0, 0)
        vivienda.establecer_obstaculo('Salon', 1, 1)
        self.assertFalse(self.control.limpiar_vivienda(robot, vivienda, cargador))
        self.assertEqual(robot.estado, EstadoRobot.ERROR)
        self.assertEqual(robot.bateria, 100)

    def test_objetivo_inaccesible(self):
        vivienda = Vivienda()
        vivienda.agregar_zona('Salon', 1, 3)
        vivienda.establecer_obstaculo('Salon', 1, 0)
        vivienda.obtener_cuadrante('Salon', 2, 0).establecer_suciedad(90)
        robot = Robot()
        robot.actualizar_posicion('Salon', 0, 0)
        self.assertFalse(self.control.limpiar_vivienda(robot, vivienda, Cargador('Salon', 0, 0)))
        self.assertEqual(robot.estado, EstadoRobot.ERROR)
        self.assertEqual(vivienda.obtener_cuadrante('Salon', 2, 0).suciedad, 90)

    def test_reserva_prioritaria(self):
        self.assertTrue(self.control.debe_regresar(100, 4, 4))
        self.assertFalse(self.control.debe_regresar(100, 100, 4))

    def test_recarga_solo_en_base(self):
        vivienda, robot, cargador = crear_escenario(12)
        robot.actualizar_posicion('Cocina', 0, 0)
        self.assertFalse(cargador.recargar_robot(robot))
        self.assertEqual(robot.bateria, 12)
        robot.actualizar_posicion('Salon', 0, 0)
        self.assertTrue(cargador.recargar_robot(robot))
        self.assertEqual(robot.bateria, 100)

    def test_reglas_difusas(self):
        fuzzy = self.control.controlador_fuzzy
        for suciedad, bateria, esperado in ((90, 5, True), (10, 25, True),
                (90, 25, False), (90, 70, False), (0, 0, True), (100, 100, False)):
            with self.subTest(suciedad=suciedad, bateria=bateria):
                urgencia = fuzzy.calcular_urgencia_regreso(suciedad, bateria)
                self.assertEqual(urgencia >= 50, esperado)
        for suciedad in (0, 25, 50, 75, 100):
            for bateria in (0, 25, 50, 75, 100):
                v, p = fuzzy.calcular_parametros(suciedad, bateria)
                self.assertTrue(0 <= v <= 100 and 0 <= p <= 100)

    def test_validacion_inicial(self):
        vivienda, _, cargador = crear_escenario(100)
        robot = Robot()
        self.assertFalse(self.control.limpiar_vivienda(robot, vivienda, cargador))
        self.assertEqual(robot.estado, EstadoRobot.ERROR)
        self.assertEqual(Cuadrante(0, 0, 'Salon', 120).suciedad, 100)
        self.assertEqual(Cuadrante(0, 0, 'Salon', -5).suciedad, 0)

    def test_cancelar_movimiento(self):
        vivienda, robot, _ = crear_escenario(100)
        g = self.control.iterar_movimiento(robot, vivienda, 0, 1)
        next(g)
        self.assertTrue(0 < robot.pos_y < 1)
        g.close()
        self.assertEqual((robot.pos_x, robot.pos_y), (0, 0))
        self.assertEqual(robot.velocidad, 0)
        self.assertEqual(robot.bateria, 100)


if __name__ == '__main__':
    unittest.main()
