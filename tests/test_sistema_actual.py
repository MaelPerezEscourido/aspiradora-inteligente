"""Validación de la versión con zigzag, repasos y navegación con aspiración.
Guardar en tests/. Ejecutar desde la raíz con unittest discover.
No modifica los archivos del simulador.
"""
import io
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from math import isfinite

from Control.controlador import Controlador
from Control.reproductor import Reproductor
from Modelo.cargador import Cargador
from Modelo.cuadrante import Cuadrante
from Modelo.robot import EstadoRobot, Robot
from Modelo.vivienda import Vivienda


def escenario(filas=3, columnas=3, bateria=100, suciedad=70):
    vivienda = Vivienda()
    vivienda.agregar_zona('Salon', filas, columnas)
    for c in vivienda.zonas['Salon'].cuadrantes:
        c.establecer_suciedad(suciedad)
    robot = Robot(bateria=bateria)
    robot.actualizar_posicion('Salon', 0, 0)
    return vivienda, robot, Cargador('Salon', 0, 0), Controlador()


def celdas(vivienda):
    return [c for z in vivienda.zonas.values() for c in z.cuadrantes]


def foto(vivienda, robot):
    return deepcopy(vars(robot)), [(c.zona, c.x, c.y, c.suciedad, c.obstaculo)
                                  for c in celdas(vivienda)]


def crear_real():
    # Importación local: las pruebas unitarias no necesitan Pygame.
    from main import crear_escenario
    return crear_escenario()


class PruebasBase(unittest.TestCase):
    def setUp(self):
        contexto = redirect_stdout(io.StringIO())
        contexto.__enter__()
        self.addCleanup(contexto.__exit__, None, None, None)

    def simular(self, vivienda, robot, base, control):
        estados, recargas = set(), 0
        bateria_anterior = robot.bateria
        suciedad_anterior = sum(c.suciedad for c in celdas(vivienda))
        g = control.iterar_limpieza(robot, vivienda, base)
        try:
            for i, estado in enumerate(g, 1):
                self.assertLess(i, 100000, 'La simulación no termina')
                estados.add(estado)
                self.assertTrue(0 <= robot.bateria <= 100)
                self.assertTrue(0 <= robot.velocidad <= 100)
                self.assertTrue(0 <= robot.potencia <= 100)
                actual = vivienda.obtener_cuadrante(robot.zona_actual, robot.x, robot.y)
                self.assertIsNotNone(actual)
                self.assertFalse(actual.obstaculo)
                suciedad = sum(c.suciedad for c in celdas(vivienda))
                self.assertLessEqual(suciedad, suciedad_anterior + 1e-8)
                suciedad_anterior = suciedad
                if robot.bateria > bateria_anterior + 1e-8:
                    recargas += 1
                    self.assertTrue(base.esta_robot_en_cargador(robot))
                    self.assertEqual(robot.bateria, 100)
                bateria_anterior = robot.bateria
        finally:
            g.close()
        return estados, recargas

    def comprobar_exito(self, vivienda, robot, base):
        self.assertEqual(robot.estado, EstadoRobot.FINALIZADO)
        self.assertTrue(base.esta_robot_en_cargador(robot))
        self.assertEqual((robot.velocidad, robot.potencia), (0, 0))
        for c in celdas(vivienda):
            if not c.obstaculo:
                self.assertEqual(c.suciedad, 0)
                self.assertEqual(robot.suciedad_detectada.get((c.zona,c.x,c.y)), 0)


class TestModeloPlanificacion(PruebasBase):
    def test_01_limites_y_obstaculos(self):
        c = Cuadrante(0, 0, 'Salon', 120)
        self.assertEqual(c.suciedad, 100)
        self.assertTrue(c.limpiar(200))
        self.assertEqual(c.suciedad, 0)
        c.obstaculo = True
        self.assertFalse(c.establecer_suciedad(50))
        self.assertFalse(c.limpiar(10))
        r = Robot(10)
        self.assertFalse(r.consumir_bateria(-1))
        self.assertTrue(r.consumir_bateria(30))
        self.assertEqual(r.bateria, 0)
        self.assertFalse(r.establecer_velocidad(101))
        self.assertFalse(r.establecer_potencia(-1))

    def test_02_bfs_rodea_obstaculo(self):
        v, _, _, ctrl = escenario(2, 3)
        v.establecer_obstaculo('Salon', 1, 0)
        a, b = ('Salon', 0, 0), ('Salon', 2, 0)
        self.assertEqual(ctrl.calcular_ruta(v, a, b), [('Salon',0,1),('Salon',1,1),('Salon',2,1),b])
        self.assertEqual(ctrl.calcular_ruta(v, a, a), [])
        self.assertIsNone(ctrl.calcular_ruta(v, a, ('Salon',1,0)))

    def test_03_conexion_bidireccional(self):
        v, _, _, ctrl = escenario(2, 2)
        v.agregar_zona('Cocina', 2, 2)
        a, b = ('Salon',1,1), ('Cocina',0,1)
        self.assertTrue(v.conectar_zonas(*a,*b))
        self.assertEqual(ctrl.calcular_ruta(v,a,b), [b])
        self.assertEqual(ctrl.calcular_ruta(v,b,a), [a])
        v.establecer_obstaculo(*a)
        self.assertIsNone(ctrl.calcular_ruta(v,b,a))

    def test_04_orden_zigzag(self):
        v, _, _, ctrl = escenario(3, 3)
        v.establecer_obstaculo('Salon',1,0)
        esperado = [(0,0),(2,0),(2,1),(1,1),(0,1),(0,2),(1,2),(2,2)]
        self.assertEqual(ctrl.obtener_orden_cobertura(v.zonas['Salon']),
                         [('Salon',x,y) for x,y in esperado])

    def test_05_prioridad_zona_actual(self):
        v,r,_,ctrl = escenario(suciedad=20)
        v.agregar_zona('Cocina',2,2)
        for c in v.zonas['Cocina'].cuadrantes: c.establecer_suciedad(100)
        v.conectar_zonas('Salon',2,0,'Cocina',0,0)
        self.assertEqual(ctrl.seleccionar_objetivo(r,v), (('Salon',0,0),[]))

    def test_06_repaso_distancia_y_desempate(self):
        v,r,_,ctrl = escenario(suciedad=0)
        r.actualizar_posicion('Salon',1,1)
        r.zona_limpieza, r.numero_pasada = 'Salon',2
        for c in celdas(v):
            s={(0,1):20,(2,1):65,(2,2):90}.get((c.x,c.y),0)
            c.establecer_suciedad(s)
            r.suciedad_detectada[(c.zona,c.x,c.y)]=s
        destino,ruta = ctrl.seleccionar_objetivo(r,v)
        self.assertEqual(destino,('Salon',2,1))
        self.assertEqual(len(ruta),1)

    def test_07_recuperacion_objetivo(self):
        v,r,_,ctrl = escenario()
        r.objetivo_pendiente=('Salon',2,2)
        destino,ruta=ctrl.seleccionar_objetivo(r,v)
        self.assertEqual(destino,r.objetivo_pendiente)
        self.assertEqual(len(ruta),4)


class TestFuzzyEnergia(PruebasBase):
    def test_08_fuzzy_dominios_y_tendencias(self):
        f=Controlador().controlador_fuzzy
        for s in (0,25,50,75,100):
            for b in (0,25,50,75,100):
                with self.subTest(suciedad=s,bateria=b):
                    v,p=f.calcular_parametros(s,b)
                    self.assertTrue(isfinite(v) and 0<=v<=100)
                    self.assertTrue(isfinite(p) and 0<=p<=100)
        v0,p0=f.calcular_parametros(0,100)
        v1,p1=f.calcular_parametros(100,100)
        self.assertGreater(v0,v1)
        self.assertLess(p0,p1)
        for s,b in ((-1,50),(101,50),(50,-1),(50,101)):
            with self.assertRaises(ValueError): f.calcular_parametros(s,b)

    def test_09_fuzzy_autonomia_aislado(self):
        f=Controlador().controlador_fuzzy
        self.assertGreaterEqual(f.calcular_urgencia_regreso(90,5),50)
        self.assertLess(f.calcular_urgencia_regreso(90,100),50)

    def test_10_reserva_y_recarga(self):
        v,r,base,ctrl=escenario(bateria=3)
        self.assertAlmostEqual(ctrl.calcular_bateria_regreso(v,('Salon',2,2),base),2)
        self.assertFalse(ctrl.ejecutar_generador(ctrl.iterar_movimiento(r,v,1,0,limpiar=True,cargador=base)))
        self.assertEqual(r.bateria,3)
        self.assertEqual((r.x,r.y),(0,0))
        r.actualizar_posicion('Salon',1,0)
        self.assertFalse(base.recargar_robot(r))
        r.actualizar_posicion('Salon',0,0)
        self.assertTrue(base.recargar_robot(r))
        self.assertEqual(r.bateria,100)

    def test_11_limpieza_en_movimiento(self):
        v,r,base,ctrl=escenario(1,2)
        g=ctrl.iterar_movimiento(r,v,1,0,limpiar=True,cargador=base)
        next(g)
        self.assertTrue(0<r.pos_x<1)
        self.assertEqual(r.x,0)
        self.assertLess(v.obtener_cuadrante('Salon',0,0).suciedad,70)
        self.assertTrue(ctrl.ejecutar_generador(g))
        self.assertEqual(r.x,1)
        self.assertLess(v.obtener_cuadrante('Salon',1,0).suciedad,70)
        self.assertLess(r.bateria,100)

    def test_12_regreso_sin_aspiracion(self):
        v,r,base,ctrl=escenario(1,3)
        r.actualizar_posicion('Salon',2,0)
        antes=[c.suciedad for c in celdas(v)]
        self.assertTrue(ctrl.ejecutar_generador(ctrl.iterar_regreso_base(r,v,base)))
        self.assertEqual(antes,[c.suciedad for c in celdas(v)])
        self.assertAlmostEqual(r.bateria,99)
        self.assertTrue(base.esta_robot_en_cargador(r))


class TestCicloActual(PruebasBase):
    def test_13_recarga_antes_de_limpiar(self):
        v,r,base,ctrl=escenario(1,2,bateria=3)
        estados,recargas=self.simular(v,r,base,ctrl)
        self.assertIn(EstadoRobot.CARGAR,estados)
        self.assertGreaterEqual(recargas,1)
        self.comprobar_exito(v,r,base)

    def test_14_inaccesibilidad(self):
        v,r,base,ctrl=escenario(1,3,suciedad=0)
        v.establecer_obstaculo('Salon',1,0)
        v.obtener_cuadrante('Salon',2,0).establecer_suciedad(90)
        self.simular(v,r,base,ctrl)
        self.assertEqual(r.estado,EstadoRobot.ERROR)
        self.assertEqual(v.obtener_cuadrante('Salon',2,0).suciedad,90)

    def test_15_vivienda_ya_limpia(self):
        v,r,base,ctrl=escenario(2,2,suciedad=0)
        self.simular(v,r,base,ctrl)
        self.comprobar_exito(v,r,base)

    def test_16_pausa_reinicio(self):
        rep=Reproductor(escenario)
        self.addCleanup(rep.cerrar)
        inicial=foto(rep.vivienda,rep.robot)
        rep.iniciar()
        for _ in range(10): rep.actualizar(1)
        rep.pausar()
        anterior=foto(rep.vivienda,rep.robot)
        for _ in range(10): rep.actualizar(1)
        self.assertEqual(foto(rep.vivienda,rep.robot),anterior)
        rep.reanudar()
        self.assertEqual(rep.estado,'Ejecutando')
        rep.reiniciar()
        self.assertEqual(rep.estado,'Preparado')
        self.assertEqual(foto(rep.vivienda,rep.robot),inicial)

    def test_17_escenario_completo(self):
        try:
            v,r,base,ctrl=crear_real()
        except ModuleNotFoundError as e:
            if e.name=='pygame': self.skipTest('Pygame no disponible para importar main.py')
            raise
        self.assertEqual(len(celdas(v)),117)
        self.assertEqual(sum(not c.obstaculo for c in celdas(v)),89)
        estados,recargas=self.simular(v,r,base,ctrl)
        self.assertIn(EstadoRobot.CARGAR,estados)
        self.assertGreaterEqual(recargas,1)
        self.comprobar_exito(v,r,base)


if __name__ == '__main__':
    unittest.main(verbosity=2)
