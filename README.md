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

## Organización

```text
Control/
    controlador.py          # BFS, selección de objetivos, movimiento y estados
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
    vista.py                # Vista de consola existente
main.py                     # Ejemplo de ejecución sin interfaz gráfica
tests/
    test_prototipo.py       # Pruebas de regresión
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

Se han eliminado cuatro métodos antiguos sin llamadas desde el ZIP revisado: `mover_aleatorio`, `limpiar_zona`, `limpiar_hasta_terminar`, `regresar_y_recargar`. Si la interfaz externa usa alguno, migrar al ciclo de `iterar_limpieza` o consultar los métodos de navegación y limpieza de una iteración. La interfaz gráfica de la otra rama no se ha revisado.

## Pruebas

```bash
python3 -m unittest discover -s tests -v
```

Incluyen navegación BFS, obstáculos, prioridad, inferencia difusa, reserva energética, recarga antes y durante la limpieza, movimiento progresivo, cancelación de movimiento, casos inaccesibles y validaciones iniciales.

## Simplificaciones del prototipo

- Coste de desplazamiento fijo de 0,5 puntos porcentuales por arista. La velocidad determina el número de pasos visuales, no el coste de desplazamiento.
- Consumo de limpieza simulado: `0.5 + 0.3*v + 0.7*p`, con velocidad y potencia normalizadas a 0–1. Suciedad eliminada por iteración: `5 + 15*p*(1-0.5*v)`. Son parámetros de diseño, no mediciones físicas; la eficacia incluye un término base de 5.
- Reserva de regreso calculada por BFS más 2 puntos de margen. Umbral difuso de regreso: 50. Las reglas pueden provocar recargas anticipadas.
- Recarga instantánea y cambio directo entre habitaciones conectadas. No se recarga al finalizar toda la limpieza.
- El mapa es estático durante una ejecución. No se implementa SLAM ni detección dinámica de obstáculos.
- Los mensajes de diagnóstico de consola se conservan para facilitar las pruebas; la vista gráfica debe consultar el modelo en lugar de interpretar estos mensajes.
