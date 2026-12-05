"""Regresiones específicas de geometría y presentación; SDL en memoria."""
from copy import deepcopy
import os
import unittest
from unittest.mock import patch

import pygame

from Modelo.robot import EstadoRobot
from Modelo.vivienda import Vivienda
from Vista.plano import Plano
from Vista.vista import Vista
from main import crear_escenario


class TestPlano(unittest.TestCase):
    def test_puerta_compartida_y_ocupacion_del_escenario(self):
        vivienda, _, _, _ = crear_escenario()
        plano = Plano(vivienda)
        a = plano.mundo("Salon", 7, 3)
        b = plano.mundo("Cocina", 0, 1)
        self.assertEqual(b, (a[0]+1, a[1]))
        self.assertEqual(plano.puertas[a[0], a[1], (1, 0)], plano.puertas[b[0], b[1], (-1, 0)])
        self.assertEqual(len(plano.celdas), 117)
        self.assertEqual(len(plano.celdas), sum(
            len(z.cuadrantes) for z in vivienda.zonas.values()))
        for (x, y), c in plano.celdas.items():
            self.assertIs(vivienda.obtener_cuadrante(c.zona, c.x, c.y), c)
            self.assertEqual(plano.mundo(c.zona, c.x, c.y), (x, y))

    def test_gira_habitacion_y_separa_componente_desconectado(self):
        vivienda = Vivienda()
        for nombre in ("A", "B", "C"):
            vivienda.agregar_zona(nombre, 3, 3)
        vivienda.conectar_zonas("A", 2, 1, "B", 1, 0)
        plano = Plano(vivienda)
        self.assertEqual(len(plano.celdas), 27)
        self.assertNotEqual(plano.zonas["B"].giro, 0)
        ax, ay = plano.mundo("A", 2, 1)
        self.assertEqual(plano.mundo("B", 1, 0), (ax+1, ay))
        self.assertEqual(len(plano.puertas), 2)

    def test_enlace_remoto_tiene_dos_marcas(self):
        vivienda = Vivienda()
        for nombre in ("A", "B"):
            vivienda.agregar_zona(nombre, 3, 3)
        vivienda.conectar_zonas("A", 2, 1, "B", 0, 1)
        vivienda.conectar_zonas("A", 0, 1, "B", 2, 1)
        plano = Plano(vivienda)
        self.assertEqual(len(plano.enlaces_remotos), 1)
        numero, = plano.enlaces_remotos
        self.assertEqual(sum(numero in ids for ids in plano.puertas.values()), 2)


class TestCapas(unittest.TestCase):
    def setUp(self):
        entorno = patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy"})
        entorno.start()
        self.addCleanup(entorno.stop)
        self.vivienda, self.robot, self.base, self.control = crear_escenario()
        self.vista = Vista()
        self.addCleanup(self.vista.cerrar)

    def dibujar(self, estado="Ejecutando"):
        self.vista.dibujar(self.robot, self.vivienda, self.base, estado, 1,
                           self.control.calcular_ruta)

    def test_capas_consultan_ruta_real_y_solo_cambian_la_vista(self):
        self.robot.estado = EstadoRobot.NAVEGAR
        self.robot.objetivo_pendiente = ("Cocina", 0, 0)
        inicial = deepcopy(vars(self.robot))
        suciedad = [c.suciedad for z in self.vivienda.zonas.values() for c in z.cuadrantes]
        self.dibujar()
        for tecla in (pygame.K_g, pygame.K_n, pygame.K_t):
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=tecla))
        self.assertEqual(self.vista.recoger_acciones(), [])
        self.dibujar()
        self.assertTrue(all(self.vista.capas.values()))
        ruta = self.control.calcular_ruta(self.vivienda, ("Salon", 0, 0), ("Cocina", 0, 0))
        self.assertEqual(self.vista.ruta, [self.vista.plano.mundo(*p) for p in ruta])
        self.assertEqual(vars(self.robot), inicial)
        self.assertEqual(suciedad, [c.suciedad for z in self.vivienda.zonas.values() for c in z.cuadrantes])

    def test_pausa_congela_animacion_y_recarga_se_cuenta_al_terminar(self):
        self.dibujar()
        self.robot.estado = EstadoRobot.CARGAR
        self.dibujar()
        fase = self.vista.fase
        self.dibujar("Pausado")
        self.assertEqual(self.vista.fase, fase)
        self.assertEqual(self.vista.recargas, 0)
        self.base.recargar_robot(self.robot)
        self.robot.estado = EstadoRobot.BUSCAR_ZONA
        self.dibujar()
        self.dibujar()
        self.assertEqual(self.vista.recargas, 1)
        self.vista.reiniciar_presentacion()
        self.assertEqual(self.vista.recargas, 0)
