"""Integración con tiempo controlado y SDL dummy, sin esperas reales."""
import inspect
import io
import os
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from unittest.mock import patch

import pygame

from Control.controlador import Controlador
from Control.reproductor import Reproductor
from Modelo.robot import EstadoRobot, Robot
from Modelo.vivienda import Vivienda
from Modelo.cargador import Cargador
from Vista.vista import Vista
from main import crear_escenario, ejecutar_fotograma, main


def escenario_pequeno(bateria=35):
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
    return vivienda, robot, Cargador('Salon', 0, 0), Controlador()


def instantanea(vivienda, robot):
    return (deepcopy(vars(robot)),
            [(c.zona, c.x, c.y, c.suciedad, c.obstaculo)
             for z in vivienda.zonas.values() for c in z.cuadrantes])


class TestReproductor(unittest.TestCase):
    def setUp(self):
        contexto = redirect_stdout(io.StringIO())
        contexto.__enter__()
        self.addCleanup(contexto.__exit__, None, None, None)
        self.r = Reproductor(escenario_pequeno)
        self.addCleanup(self.r.cerrar)

    def avanzar_hasta(self, condicion):
        for _ in range(30000):
            if condicion():
                return
            self.r.actualizar(1)
        self.fail("La simulación no alcanzó la condición esperada")

    def en_movimiento(self):
        robot = self.r.robot
        return (robot.pos_x, robot.pos_y) != (robot.x, robot.y)

    def test_equivalencia_sincrona_en_escenarios_y_velocidades(self):
        for fabrica in (escenario_pequeno, crear_escenario):
            vivienda, robot, cargador, control = fabrica()
            self.assertTrue(control.limpiar_vivienda(robot, vivienda, cargador))
            esperado = instantanea(vivienda, robot)
            for multiplicador in (0.25, 1, 4):
                with self.subTest(escenario=fabrica.__name__, velocidad=multiplicador):
                    r = Reproductor(fabrica)
                    self.addCleanup(r.cerrar)
                    r.multiplicador = multiplicador
                    r.iniciar()
                    generador = r.generador
                    for _ in range(30000):
                        r.actualizar(1 / multiplicador)
                        if r.estado != "Ejecutando":
                            break
                    self.assertEqual(r.estado, "Finalizado")
                    self.assertEqual(instantanea(r.vivienda, r.robot), esperado)
                    self.assertIsNone(r.generador)
                    self.assertEqual(inspect.getgeneratorstate(generador), inspect.GEN_CLOSED)

    def test_pausa_conserva_modelo_generador_y_tiempo_pendiente(self):
        self.r.iniciar()
        self.avanzar_hasta(self.en_movimiento)
        self.r.actualizar(0.01)
        anterior = instantanea(self.r.vivienda, self.r.robot)
        pendiente, generador = self.r.pendiente, self.r.generador
        self.r.pausar()
        for _ in range(10):
            self.r.actualizar(100)
        self.assertEqual(instantanea(self.r.vivienda, self.r.robot), anterior)
        self.assertEqual(self.r.pendiente, pendiente)
        self.r.reanudar()
        self.assertIs(self.r.generador, generador)
        self.r.actualizar(pendiente / 2)
        self.assertEqual(instantanea(self.r.vivienda, self.r.robot), anterior)
        self.r.actualizar(pendiente / 2)
        self.assertNotEqual(instantanea(self.r.vivienda, self.r.robot), anterior)

    def test_recarga_visible_pausable_y_sin_bateria_inventada(self):
        # Condición inicial que requiere recargar en este escenario.
        self.r.robot.bateria = 12
        self.r.iniciar()
        self.avanzar_hasta(lambda: self.r.robot.estado == EstadoRobot.CARGAR)
        self.assertTrue(self.r.cargador.esta_robot_en_cargador(self.r.robot))
        self.assertLess(self.r.robot.bateria, 100)
        anterior = instantanea(self.r.vivienda, self.r.robot)
        self.r.actualizar(0.4)
        self.assertEqual(instantanea(self.r.vivienda, self.r.robot), anterior)
        self.r.pausar()
        self.r.actualizar(100)
        self.r.reanudar()
        self.r.actualizar(0.5)
        self.assertEqual(instantanea(self.r.vivienda, self.r.robot), anterior)
        self.r.actualizar(0.1)
        self.assertEqual(self.r.robot.bateria, 100)
        self.assertEqual(self.r.robot.estado, EstadoRobot.BUSCAR_ZONA)

    def test_reiniciar_y_cerrar_liberan_generadores_delegados(self):
        inicial = instantanea(self.r.vivienda, self.r.robot)
        for accion in (self.r.reiniciar, self.r.cerrar):
            self.r.iniciar()
            self.avanzar_hasta(self.en_movimiento)
            robot, vivienda, control = self.r.robot, self.r.vivienda, self.r.controlador
            bateria = robot.bateria
            generadores = []
            g = self.r.generador
            while inspect.isgenerator(g):
                generadores.append(g)
                g = g.gi_yieldfrom
            self.assertGreater(len(generadores), 1)
            accion()
            for g in generadores:
                self.assertEqual(inspect.getgeneratorstate(g), inspect.GEN_CLOSED)
            self.assertEqual((robot.pos_x, robot.pos_y), (robot.x, robot.y))
            self.assertEqual((robot.velocidad, robot.potencia), (0, 0))
            self.assertEqual(robot.bateria, bateria)
            self.assertIsNone(self.r.generador)
            if self.r.estado == "Preparado":
                self.assertIsNot(self.r.robot, robot)
                self.assertIsNot(self.r.vivienda, vivienda)
                self.assertIsNot(self.r.controlador, control)
                self.assertEqual(instantanea(self.r.vivienda, self.r.robot), inicial)
        self.r.cerrar()  # Cierre idempotente.

    def test_temporizacion_y_limites_independientes_del_modelo(self):
        self.r.iniciar()
        with patch.object(self.r, "generador", wraps=self.r.generador) as g:
            for _ in range(60):
                self.r.actualizar(1 / 60)
            self.assertEqual(g.__next__.call_count, 15)
            anterior = instantanea(self.r.vivienda, self.r.robot)
            for _ in range(10):
                self.r.cambiar_velocidad(1)
            self.assertEqual(self.r.multiplicador, 4)
            self.assertEqual(instantanea(self.r.vivienda, self.r.robot), anterior)
            g.reset_mock()
            self.r.actualizar(1000)
            self.assertEqual(g.__next__.call_count, 1)
            for _ in range(10):
                self.r.cambiar_velocidad(-1)
            self.assertEqual(self.r.multiplicador, 0.25)

    def test_error_del_modelo_y_excepcion_liberan_generador(self):
        self.r.robot.zona_actual = None
        self.r.iniciar()
        g = self.r.generador
        self.r.actualizar(1)
        self.assertEqual(self.r.estado, "Error")
        self.assertEqual(inspect.getgeneratorstate(g), inspect.GEN_CLOSED)
        self.r.reiniciar()
        self.r.iniciar()
        g = self.r.generador
        with patch.object(self.r.controlador, "calcular_ruta", side_effect=RuntimeError("fallo")):
            with self.assertRaises(RuntimeError):
                self.r.actualizar(1)
        self.assertIsNone(self.r.generador)
        self.assertEqual(inspect.getgeneratorstate(g), inspect.GEN_CLOSED)


class TestEventosPygame(unittest.TestCase):
    def setUp(self):
        entorno = patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"})
        entorno.start()
        self.addCleanup(entorno.stop)
        contexto = redirect_stdout(io.StringIO())
        contexto.__enter__()
        self.addCleanup(contexto.__exit__, None, None, None)
        self.r = Reproductor(escenario_pequeno)
        self.v = Vista()
        self.addCleanup(self.v.cerrar)
        self.addCleanup(self.r.cerrar)
        self.v.dibujar(self.r.robot, self.r.vivienda, self.r.cargador,
                       self.r.estado, self.r.multiplicador)
        pygame.event.clear()

    def tecla(self, tecla):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=tecla))
        return ejecutar_fotograma(self.r, self.v, 1)

    def test_botones_pausa_reinicio_redimensionado_y_salida(self):
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                          button=1, pos=self.v.botones["iniciar"].center))
        ejecutar_fotograma(self.r, self.v, 1)
        ejecutar_fotograma(self.r, self.v, 1)
        g = self.r.generador
        self.tecla(pygame.K_SPACE)
        anterior = instantanea(self.r.vivienda, self.r.robot)
        pygame.event.post(pygame.event.Event(pygame.VIDEORESIZE, w=960, h=760))
        ejecutar_fotograma(self.r, self.v, 100)
        self.assertEqual(self.v.pantalla.get_size(), (960, 760))
        self.assertEqual(instantanea(self.r.vivienda, self.r.robot), anterior)
        self.tecla(pygame.K_PLUS)
        self.assertEqual(self.r.multiplicador, 2)
        self.tecla(pygame.K_MINUS)
        self.assertEqual(self.r.multiplicador, 1)
        self.tecla(pygame.K_SPACE)
        self.assertEqual(self.r.estado, "Ejecutando")
        self.tecla(pygame.K_r)
        self.assertEqual(self.r.estado, "Preparado")
        self.assertEqual(inspect.getgeneratorstate(g), inspect.GEN_CLOSED)
        self.assertFalse(self.tecla(pygame.K_ESCAPE))

    def test_eventos_y_dibujo_durante_toda_la_simulacion(self):
        # Forzar un ciclo que incluya navegación, limpieza y recarga.
        self.r.robot.bateria = 12
        self.tecla(pygame.K_SPACE)
        estados, zonas = set(), set()
        for _ in range(3000):
            pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=-1))
            self.assertTrue(ejecutar_fotograma(self.r, self.v, 1))
            self.assertFalse(pygame.event.peek(pygame.MOUSEWHEEL))
            estados.add(self.r.robot.estado)
            zonas.add(self.r.robot.zona_actual)
            if self.r.estado == "Finalizado":
                break
        self.assertEqual(self.r.estado, "Finalizado")
        self.assertTrue({EstadoRobot.CARGAR, EstadoRobot.NAVEGAR,
                         EstadoRobot.EVALUAR_BATERIA, EstadoRobot.REGRESAR_BASE}.issubset(estados))
        self.assertEqual(zonas, {"Salon", "Cocina"})
        self.assertTrue(all(z.esta_limpia() for z in self.r.vivienda.zonas.values()))
        self.assertTrue(self.r.cargador.esta_robot_en_cargador(self.r.robot))
        self.assertNotIn("iniciar", self.v.botones)
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        self.assertFalse(ejecutar_fotograma(self.r, self.v, 1))

    def test_renderizado_usa_posicion_continua_sin_mutar_modelo(self):
        self.r.iniciar()
        for _ in range(1000):
            self.r.actualizar(1)
            robot = self.r.robot
            if (robot.pos_x, robot.pos_y) != (robot.x, robot.y):
                break
        anterior = instantanea(self.r.vivienda, robot)
        area = pygame.Rect(0, 0, 500, 500)
        with patch.object(self.v, "_robot") as dibujar_robot:
            self.v._vivienda(self.v.pantalla, area, self.r.vivienda, robot, self.r.cargador)
            self.assertEqual(dibujar_robot.call_count, 1)
            centro_continuo = dibujar_robot.call_args.args[1]
            # Otra representación del mismo robot en su celda lógica.
            from copy import copy
            logico = copy(robot)
            logico.pos_x, logico.pos_y = robot.x, robot.y
            self.v._vivienda(self.v.pantalla, area, self.r.vivienda, logico, self.r.cargador)
            self.assertNotEqual(centro_continuo, dibujar_robot.call_args.args[1])
        self.assertEqual(instantanea(self.r.vivienda, robot), anterior)

    def test_main_cierra_en_quit_y_excepcion_de_renderizado(self):
        for fallo in (False, True):
            r = Reproductor(escenario_pequeno)
            r.iniciar()
            r.actualizar(1)
            g = r.generador
            with patch("main.Reproductor", return_value=r), patch("main.Vista", return_value=self.v):
                if fallo:
                    with patch.object(self.v, "dibujar", side_effect=RuntimeError("render")):
                        with self.assertRaises(RuntimeError):
                            main()
                else:
                    pygame.event.post(pygame.event.Event(pygame.QUIT))
                    main()
            self.assertEqual(inspect.getgeneratorstate(g), inspect.GEN_CLOSED)
            self.assertFalse(pygame.display.get_init())


if __name__ == "__main__":
    unittest.main()
