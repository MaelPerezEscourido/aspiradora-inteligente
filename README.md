# Aspiradora inteligente

Prototipo de robot aspirador con planificación de rutas BFS, lógica difusa y arquitectura MVC. El mapa es conocido de antemano y se representa mediante zonas conectadas y cuadrantes con suciedad y obstáculos.

## Instalación y ejecución

Desde la raíz del repositorio, con Python 3.9 o posterior:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 main.py
```

Si ya existe un entorno virtual, basta con activarlo. El fichero `Modelo/requirements.txt` conserva la compatibilidad con la instalación anterior.

En Windows (PowerShell), sin necesidad de activar el entorno:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

La aplicación abre un monitor Pygame por cuadrículas. Pulsa **Iniciar** para comenzar.
La perspectiva isométrica queda para una fase posterior.

| Acción | Control |
|---|---|
| Iniciar / pausar / reanudar | Botón correspondiente o espacio |
| Reiniciar con el escenario original | Reiniciar o R |
| Aumentar / disminuir reproducción | Botones de velocidad o + / − |
| Desplazar mapa | Rueda, Mayús + rueda o flechas |
| Salir | Cerrar ventana o Escape |

El monitor muestra batería, velocidad fuzzy, potencia, suciedad, habitación,
posición continua y cuadrante lógico. La base aparece señalada y los cuadrantes
con conexiones reales tienen borde azul y una `P`. Al cambiar de habitación se
ajusta el desplazamiento para mostrar el robot; el resto del tiempo se puede
desplazar el mapa manualmente. La ventana admite redimensionado desde 960 × 760.

## Organización

```text
Control/
    controlador.py          # BFS, selección de objetivos, movimiento y estados
    reproductor.py          # Generador, pausa, reinicio y tiempo de reproducción
Modelo/
    robot.py                # Posición, batería, velocidad, potencia y estados
    vivienda.py             # Zonas, cuadrantes y conexiones
    zona.py                 # Suciedad media y cuadrantes
    cuadrante.py            # Suciedad y obstáculos
    cargador.py             # Posición de la base y recarga
    fuzzy/
        variables.py        # Funciones de pertenencia
        reglas.py           # 18 reglas de limpieza y 4 de autonomía
        controlador_fuzzy.py
Vista/
    vista.py                # Renderizado Pygame y recogida de acciones
main.py                     # Fábrica de escenario y bucle de eventos
tests/
    test_prototipo.py       # Pruebas de regresión
    test_integracion_grafica.py # Reproducción y eventos Pygame
requirements.txt
```

## Comportamiento

1. Selecciona la zona de mayor suciedad media (sin obstáculos) y su cuadrante sucio alcanzable de mayor suciedad.
2. Calcula una ruta BFS y comprueba la reserva de batería antes de navegar.
3. Ajusta la velocidad y la potencia mediante lógica difusa. Durante la limpieza comprueba la autonomía antes de cada iteración.
4. Regresa al cargador cuando lo exige la reserva o la decisión difusa. Recarga al 100 % y vuelve a evaluar los objetivos.
5. Cuando toda la vivienda está limpia, vuelve a la base y termina.

Los estados se definen en `Modelo.robot.EstadoRobot`: `BUSCAR_ZONA`, `NAVEGAR`, `EVALUAR_BATERIA`, `LIMPIAR`, `REGRESAR_BASE`, `CARGAR`, `FINALIZADO` y `ERROR`. Una posición inicial inválida, una base inaccesible o una limpieza incompleta sin objetivos alcanzables provocan `ERROR`.

## Integración con la interfaz gráfica

`main.py` mantiene un único bucle a un máximo de 60 FPS: recoge las acciones,
las aplica al `Reproductor`, actualiza la reproducción y dibuja un fotograma.
`Vista.recoger_acciones()` y `Vista.dibujar(...)` no contienen bucles de espera
ni avanzan el generador. La Vista consulta el Modelo sin modificarlo.

`Reproductor(crear_escenario)` recibe una fábrica que devuelve
`(vivienda, robot, cargador, controlador)`. Ofrece `iniciar()`, `pausar()`,
`reanudar()`, `reiniciar()`, `cambiar_velocidad(direccion)`, `actualizar(segundos)`
y `cerrar()`. La dirección es −1 o +1. Sus estados de reproducción son
independientes de los estados del robot; `Cerrado` indica cancelación, no éxito.

El ritmo base es de 15 avances del generador por segundo, con multiplicadores
0,25×, 0,5×, 1×, 2× y 4×. Se avanza como máximo una vez por fotograma y se descartan
pasos temporales atrasados, por lo que en equipos lentos el ritmo puede ser menor.
La velocidad de reproducción nunca cambia la velocidad fuzzy ni el consumo.
No se omiten estados del generador para recuperar tiempo perdido.

La pausa conserva el generador y el tiempo pendiente. Reiniciar cierra primero
el generador anterior y crea todos los objetos de nuevo; vuelve a preparado y 1×.
El cierre, la finalización y los errores liberan el generador y ejecutan sus
bloques `finally`. La ventana sigue abierta tras `FINALIZADO` o `ERROR` del Modelo.

`CARGAR` permanece visible durante un segundo de reproducción (también pausable).
Durante esa espera la batería conserva el valor del Modelo. Al avanzar de nuevo,
el cargador la lleva instantáneamente al 100 %. Los cambios de habitación también
son instantáneos y siguen exclusivamente las conexiones del Modelo.

### Uso directo del controlador progresivo

El controlador no depende de una biblioteca gráfica. La interfaz debe crear una vivienda válida, un robot colocado en un cuadrante accesible y un cargador alcanzable. Ejemplo mínimo:

```python
from Control.controlador import Controlador
from Modelo.cargador import Cargador
from Modelo.robot import EstadoRobot, Robot
from Modelo.vivienda import Vivienda

vivienda = Vivienda()
vivienda.agregar_zona("Salon", 2, 2)
vivienda.obtener_cuadrante("Salon", 1, 0).establecer_suciedad(90)
robot = Robot(bateria=80)
robot.actualizar_posicion("Salon", 0, 0)
cargador = Cargador("Salon", 0, 0)
controlador = Controlador()

simulacion = controlador.iterar_limpieza(robot, vivienda, cargador)
```

Crear el generador una única vez por simulación. En cada llamada del temporizador de la interfaz, avanzar con `next(simulacion)` y actualizar los elementos visuales leyendo los atributos del modelo:

```python
def avanzar_simulacion():
    try:
        estado = next(simulacion)
    except StopIteration:
        return False

    # Actualizar la interfaz a partir del robot y la vivienda.
    # estado.value, robot.zona_actual, robot.pos_x, robot.pos_y, ...
    return estado not in (EstadoRobot.FINALIZADO, EstadoRobot.ERROR)
```

El valor devuelto permite decidir si debe programarse otro avance. Al detener definitivamente la simulación, llamar a `simulacion.close()` para ejecutar los bloques de limpieza del generador. No ejecutar `limpiar_vivienda()` en el hilo de eventos de la interfaz: consume el generador completo y bloquea la actualización visual.

| Dato | Atributo / método |
|---|---|
| Estado | `robot.estado.value` |
| Habitación actual | `robot.zona_actual` |
| Posición visual continua | `robot.pos_x`, `robot.pos_y` |
| Cuadrante lógico | `robot.x`, `robot.y` |
| Batería | `robot.bateria` |
| Velocidad y potencia | `robot.velocidad`, `robot.potencia` |
| Suciedad de un cuadrante | `cuadrante.suciedad` |
| Suciedad media de una zona | `zona.calcular_suciedad()` |
| Obstáculo | `cuadrante.obstaculo` |
| Conexiones | `vivienda.conexiones` |
| Posición del cargador | `cargador.zona`, `cargador.x`, `cargador.y` |

Las posiciones son locales a cada habitación. Durante el movimiento, las coordenadas visuales avanzan antes que las lógicas; estas últimas se actualizan al completar el desplazamiento. Los estados emitidos indican el estado actual tras la transición, no necesariamente la operación que se acaba de completar. Consultar los atributos después de cada `next()`; las referencias al robot y a la vivienda son mutables.

Mantener el mapa, las conexiones, el cargador y los atributos del robot sin modificaciones externas mientras se ejecuta la simulación. La pausa consiste en dejar de llamar a `next()` y la reanudación en volver a llamarlo sobre el mismo generador. Cerrar un generador no equivale a finalizar correctamente la limpieza.

### Métodos conservados y migración

- `limpiar_vivienda(robot, vivienda, cargador)`: ejecución síncrona, devuelve `True` al finalizar correctamente.
- `iterar_limpieza(robot, vivienda, cargador)`: ejecución progresiva para la vista gráfica.
- `mover_robot`, `seguir_ruta`, `regresar_base`: versiones síncronas conservadas; también existen sus equivalentes `iterar_*`.
- `ControladorFuzzy.calcular_velocidad`: conservado para consultas de velocidad.

Se han eliminado cuatro métodos antiguos sin llamadas desde el ZIP revisado: `mover_aleatorio`, `limpiar_zona`, `limpiar_hasta_terminar`, `regresar_y_recargar`. Si la interfaz externa usa alguno, migrar al ciclo de `iterar_limpieza` o consultar los métodos de navegación y limpieza de una iteración. La antigua llamada bloqueante `Vista.mostrar_interfaz` se sustituye por `recoger_acciones()` y `dibujar(robot, vivienda, cargador, estado_reproduccion, multiplicador)`.

## Pruebas

```bash
python3 -m unittest discover -s tests -v
```

Incluyen navegación BFS, obstáculos, prioridad, inferencia difusa, reserva energética, recarga antes y durante la limpieza, movimiento progresivo, cancelación de movimiento, casos inaccesibles y validaciones iniciales.

Las pruebas de integración usan tiempo controlado y SDL `dummy` para comprobar
equivalencia exacta con la ejecución síncrona (incluido el escenario del arranque),
pausa, recarga, reinicio, cierre de generadores delegados, errores y eventos durante
toda la simulación. No requieren una pantalla ni esperas reales. En PowerShell:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Para comprobar visualmente, iniciar la aplicación y observar navegación, limpieza,
cambio de habitación, regreso, recarga y finalización; probar pausa, reinicio,
velocidad, desplazamiento y cierre durante el movimiento.

## Simplificaciones del prototipo

- Coste de desplazamiento fijo de 0,5 puntos porcentuales por arista. La velocidad determina el número de pasos visuales, no el coste de desplazamiento.
- Consumo de limpieza simulado: `0.5 + 0.3*v + 0.7*p`, con velocidad y potencia normalizadas a 0–1. Suciedad eliminada por iteración: `5 + 15*p*(1-0.5*v)`. Son parámetros de diseño, no mediciones físicas; la eficacia incluye un término base de 5.
- Reserva de regreso calculada por BFS más 2 puntos de margen. Umbral difuso de regreso: 50. Las reglas pueden provocar recargas anticipadas.
- Recarga instantánea y cambio directo entre habitaciones conectadas. No se recarga al finalizar toda la limpieza.
- El mapa es estático durante una ejecución. No se implementa SLAM ni detección dinámica de obstáculos.
- Los mensajes de diagnóstico de consola se conservan para facilitar las pruebas; la vista gráfica debe consultar el modelo en lugar de interpretar estos mensajes.
