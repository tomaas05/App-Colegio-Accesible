# 0010 · Cómo me siento: cuándo se pregunta, qué se guarda y quién lo ve

- **Estado:** propuesta (rama `HU-06-01-como-me-siento`, pendiente de revisión del equipo)
- **Fecha:** 2026-12-07
- **Responsable:** Manu Izquierdo (con Tomás, dueño de la agenda, por el cambio en «Terminar»)
- **Historia:** HU-06-01 · Expresar cómo me siento (AGENDA-58). Boceto B09.

## Contexto

El estudiante dice cómo se ha sentido al terminar una actividad y al terminar el día, con una
carita o un pictograma, para que su tutor y su familia lo sepan sin que tenga que escribir.
Puede no responder, y eso no le penaliza ni avisa a nadie (PA4 y PA5).

Hay que encajarlo en lo que ya existe sin rehacerlo:

- el flujo de la agenda de Tomás: «He terminado» y la pantalla de «¡Bravo!» de la
  retrospectiva del 19/11;
- el seguimiento de hoy del tutor y del profesional (HU-06-02) y el día del familiar
  (HU-06-03);
- sin desplazamiento (0005), la letra del perfil (0007) y las pantallas del estudiante de la
  visita al colegio (0008).

B10 («¿Qué te ha gustado hoy?») no está en Jira y no se hace.

## Decisión

### Qué se pregunta (B09)

- **Una pantalla para las dos preguntas:** `seguimiento/como_me_siento.html`.
  - Al terminar una tarea, «¿Cómo te has sentido?», con el pictograma y el nombre de la
    actividad. Si la hizo con plan B, la alternativa que eligió.
  - Al terminar el día, «¿Cómo ha ido el día?», con la fecha: «Hoy, lunes 7 de diciembre».
- **Tres caras de ARASAAC con su palabra:** Bien (13630, «estoy bien»), Regular (37183,
  «estoy regular») y Mal (37182, «estoy mal»). Están en `static/img/pictogramas/` como el
  resto de pictogramas de la interfaz.
- **«No responder»** al pie, como en el boceto. No hay botón de volver: esa es la salida.
- **Nada que suene a error:** sin «¿Seguro?», sin ventanas, sin avisos y sin sonidos ni
  animaciones, también con baja sobrecarga sensorial.
- **Encaje:** si caben con la letra del perfil, las tres caras van una al lado de otra.
  Si no, van una debajo de otra con el dibujo a la izquierda (una container query en `em`).
  Con Sofía (letra 32, botones 88) caben en 360×640 sin pasar de página.

### Cuándo se pregunta

- **Tras terminar una tarea:** «He terminado» lleva a B09 de esa tarea. Al elegir una cara o
  al pulsar «No responder» se sigue igual: al «¡Bravo!» de siempre, que no cambia. **En la
  agenda solo cambia la redirección de `terminar`** (`agenda/views.py`, de Tomás).
- **Si era lo último del día**, antes del «¡Bravo!» sale B09 del día (`?bravo=<tarea>`), y
  después el «¡Bravo!».
- **Si no llega a terminar la última** (se le pasa la hora, no puede hacerla…), cuando ya no le
  queda nada por hacer hoy, al abrir su inicio o «Tareas de hoy» sale antes «¿Cómo ha ido el
  día?». Sale hasta que conteste o pulse «No responder». Lo hace un middleware
  (`seguimiento.middleware.PreguntarComoHaIdoElDia`), para no tocar esas vistas (de Javi y de
  Tomás). Al contestar vuelve adonde iba.
- **Cuándo se da el día por acabado:** tenía tareas hoy y todas están hechas, vencidas, sin
  poder hacer (sin plan B que elegir todavía) o canceladas.
- **Los fines de semana y los días sin tareas no se pregunta por el día.** Las tareas sí se
  preguntan siempre (también una de casa en sábado).
- **Una vez:** cada tarea y cada día se contestan una sola vez. «No responder» se recuerda en
  la sesión del estudiante, para no volver a preguntar si da «Atrás» o vuelve a sus pantallas.

### Qué se guarda (`apps/seguimiento/models.py`)

- **`EmocionTarea`:** OneToOne a `Ejecucion`, la emoción y cuándo. La fecha y la actividad
  salen de la ejecución: la planificada o la del plan B (`Ejecucion.plan_b`, `actividad`).
- **`EmocionDia`:** estudiante, fecha, emoción y cuándo. Una por estudiante y día (restricción
  única).
- **«No responder» no guarda nada** ni crea `Notificacion`.
- **Todo en cascada desde el estudiante** (por la ejecución, la asignación y el estudiante).
  `usuarios/bajas.py` lo enumera al eliminarlo: «sus emociones: N veces ha dicho cómo se
  sentía».

### Quién lo ve (siempre con `estudiantes_de()`)

- **Seguimiento de hoy (tutor y profesional):**
  - en la tarjeta de cada estudiante, un plegable «Cómo se ha sentido» con la cara del día a
    la vista;
  - al abrirlo, la cara y la palabra de cada tarea hecha. Ocupan el sitio de las cuentas y del
    aviso, como los pasos en «Ver su día», para que la tarjeta siga cabiendo en el móvil;
  - si no ha contestado, «Sin contestar», en neutro: un guion y un borde discontinuo, sin
    color de aviso. El día sale «sin contestar» solo cuando ya se le podía preguntar.
- **Día del familiar:** una tercera parte, «Cómo se ha sentido» (B35), con la del día y la de
  cada tarea hecha de ese día. Como mucho se ven dos partes a la vez.
- **En el móvil**, si la tarjeta del seguimiento lleva el aviso de plan B, la etiqueta
  «↺ N con plan B» se lee pero no se ve, porque el aviso ya lo dice.

## Alternativas descartadas

- **Guardar «No responder» como una emoción más (vacía):** las pruebas de aceptación piden que
  no se guarde nada y que no cuente como algo malo. Basta con la sesión para no volver a
  preguntar.
- **Preguntar el día desde las vistas de la agenda y del inicio:** habría que cambiar el código
  de Tomás y de Javi en varios sitios. El middleware solo mira dos pantallas, solo con un
  estudiante y solo con GET.
- **Poner B09 dentro del «¡Bravo!»:** el «¡Bravo!» es de Tomás y la historia pide no tocarlo.
- **Una ventana (`<dialog>`) para preguntar:** el boceto solo admite ventanas en tres casos,
  y B09 es una pantalla.
- **Avisar al tutor cuando dice «Mal»:** es otra historia (alertas de estado emocional). Aquí
  nunca hay avisos.

## Consecuencias

- Rutas nuevas:
  - `/seguimiento/como-me-siento/tarea/<asignación>/`: 404 si no es suya o no toca hoy; si no
    está hecha, vuelve a la tarea;
  - `/seguimiento/como-me-siento/dia/`.

  Solo el estudiante: un adulto recibe 403.
- `config/settings/base.py`: un middleware más, después de HTMX.
- Datos de prueba:
  - Lucía y Hugo tienen emociones del último día lectivo, con una tarea sin contestar y otra
    hecha con plan B;
  - con `--tarea-ahora`, también las de hoy (sin la del día, porque aún les quedan tareas).
- Pruebas:
  - `tests/test_como_me_siento.py` (cada PA, seguridad, quién lo ve, bajas y datos);
  - `tests/e2e/test_como_me_siento.py` (B09 en 7 tamaños con Hugo y con Sofía, teclado y
    pantallas de los adultos);
  - B09 está también en `tests/e2e/test_encuadre.py`.
- Para Tomás: `terminar` ya no lleva directamente al «¡Bravo!», sino a B09. Una prueba suya
  (`test_retrospectiva_19_11.py::test_12…`) y una e2e de los pasos pasan ahora por B09.
