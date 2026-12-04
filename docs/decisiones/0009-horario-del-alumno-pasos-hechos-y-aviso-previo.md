# 0009 · El alumno rellena su horario, ve los pasos hechos y se le avisa antes de una tarea

- **Estado:** propuesta (rama `feat/agenda-del-alumno`, pendiente de revisión del equipo)
- **Fecha:** 2026-12-03
- **Responsable:** Manu Izquierdo (con los dueños de cada pantalla: Javi, horario; Tomás,
  agenda; Jorge, perfil visual)
- **Petición:** la profesora del colegio, al ver la app el 03/12.

## Contexto

La profesora pidió tres cosas:

- **A · Rellenar el horario.** Que el alumno rellene él mismo su horario del día. El colegio no
  sigue una rejilla fija igual para todos: cada alumno tiene sus apoyos (logopedia,
  fisioterapia…) y su día.
- **B · Pasos hechos.** Dentro de una tarea, que los pasos hechos se sigan viendo junto al de
  ahora. Hoy solo se ve el paso que toca (un paso por pantalla, decisión 0005): al marcar uno,
  desaparece y el alumno pierde la cuenta de lo que lleva.
- **C · Aviso previo.** Un aviso tranquilo 5 minutos antes de que empiece una tarea, también si
  está dentro de otra.

Hay que respetar lo acordado: sin desplazamiento (0005), la letra del perfil (0007) y las
pantallas más visuales de la visita al colegio (0008).

## Decisión

### A · El alumno rellena «Mi horario»

**Ajuste del tutor.** `Perfil.horario_del_dia`, en el perfil visual, categoría «Mi horario»:

- «Lo rellena el alumno» (por defecto, como pidió la profesora);
- «Ve el horario de su clase» (`HorarioClase`, como hasta ahora).

Es una decisión de clase, no de gusto. Por eso no está en `CATEGORIAS_PERFIL`: no lleva casilla
de «puede cambiarlo» ni sale en «Mi pantalla» (`AJUSTES_DEL_TUTOR`).

**Datos.** `horario.ActividadDelDia`: alumno, fecha, actividad, hora de empezar y de acabar.

- Se guarda por día: cada día se rellena de nuevo.
- La base de datos impide que acabe antes de empezar y que se salga de la jornada.
- La lógica está en `apps/horario/del_alumno.py`.

**La jornada.** De 9:30 a 14:30 (`JORNADA_INICIO`, `JORNADA_FIN`). Nada se pone fuera.

**El catálogo.** Las asignaturas y los talleres de siempre (`Asignatura`), más un tipo nuevo,
«Actividad del colegio». Como no conocemos el catálogo real, hay 12 de ejemplo, cada una con su
pictograma de ARASAAC (`horario/catalogo.py`):

- Asamblea, Recreo, Almuerzo y Aseo;
- Logopedia, Fisioterapia y Psicomotricidad;
- Biblioteca, Informática, Plástica, Piscina y Relajación.

Se cargan con `python manage.py cargar_actividades_colegio`. El administrador las cambia en
/admin/. Para elegir: tarjetas con pictograma y flechas a los lados.

**El buscador** (revisado el 03/12, «que no se líen»): siempre a la vista, sin plegar. Una caja
grande, con la letra y el alto de botón del perfil, y el botón «Buscar» al lado. «Buscar» se ve
una sola vez: la caja no lleva etiqueta visible (el botón de al lado hace de etiqueta, técnica
G167 de WCAG) y el lector de pantalla la llama «Nombre de la actividad». No mira tildes ni
mayúsculas. Busca al pulsar «Buscar» o Intro; con algo buscado sale «Ver todas». Sin la «x»
pequeña del navegador para borrar.

**Cómo se combina con las tareas del tutor.** Las tareas mandan.

1. El alumno no puede poner nada encima de una tarea que le ha puesto un adulto. Lo libre son los
   **huecos**: la jornada menos sus actividades y las tareas.
2. Si un adulto pone una tarea **después**, encima de una actividad, la actividad se ve partida
   alrededor de la tarea: Plástica de 12:30 a 13:00, la tarea, y Plástica de 13:30 a 14:30.
   - No se borra nada. Si la tarea se cancela, la actividad vuelve a verse entera.
   - Nunca se ven dos cosas montadas.
3. Las tareas que caen solo en parte en la jornada (de 9:15 a 9:45) ocupan solo su parte.
4. Las que están fuera (9:00, 17:00) no salen en «Mi horario»: siguen en «Tareas de hoy».
5. Las canceladas no ocupan.
6. Cada tarea lleva su marca, «Tarea», con el pictograma de tareas: se distingue de lo que ha
   puesto el alumno sin depender del color. Al tocarla, se abre la tarea. En el móvil con letra
   grande la marca va debajo de la imagen y solo se ve el pictograma («Tarea» se sigue leyendo):
   con una fila más, la tarjeta no cabía en 360×640 con el peor perfil.

**Poner algo.** Al tocar un hueco:

- **Actividad:** se elige qué actividad va.
- **Hora de empezar:** la actividad empieza donde empieza el hueco. Un paso menos que elegir la
  hora: se rellena en orden.
- **Duración:** solo se ofrecen las que caben, sin pasar de las 14:30 ni montarse sobre nada:
  - de media hora en media hora: «30 minutos», «1 hora», «1 hora y media»…;
  - si lo que queda no es justo media hora, una última opción, «Hasta las 12:00»;
  - cada botón lleva tantos cuadraditos como medias horas, para verlo sin leer.
- **Resultado:** se vuelve a «Mi horario» con la actividad puesta, con su reloj y abierta por
  ella.
- **Comprobación:** el servidor vuelve a comprobarlo al guardar, bloqueando al alumno. Si otra
  pestaña ha ocupado el hueco, se dice «Ese hueco ya no está libre».

**Huecos pequeños.** Los de menos de 15 minutos no se ofrecen: no da tiempo a nada.

**Cambiar o quitar.** Al tocar una actividad suya, tres botones grandes:

- «Cambiar por otra»: las mismas horas;
- «Cambiar el tiempo»: desde la misma hora, solo lo que cabe;
- «Quitar».

«Quitar» pregunta en una ventana con botones que dicen lo que hacen, como «No puedo hacerla»
(0008): «Dejarla» y «Quitar Música». El foco empieza en «Dejarla». Sin JavaScript, la misma
pregunta sale en una página.

**Qué días.**

- **Hoy:** se rellena y se cambia.
- **Un día que ya ha pasado:** solo se mira (lo que tuvo, sin huecos).
- **Un día que no ha llegado:** «Aún no ha llegado. Ese día podrás rellenarlo».
- **Fin de semana:** no se rellena.

**Huecos que ya han pasado.** Los de hoy se pueden rellenar, para contar lo que hizo.

**El tutor.** En «Seguimiento de hoy», cada alumno que rellena su horario lleva una línea («2
actividades. Libre: 1 hora y media») y el botón «Su horario». Abre su día de 9:30 a 14:30, solo
para mirar: lo que ha puesto el alumno, las tareas y lo que falta por rellenar.

- Lo ven su tutor y el profesional que le atiende, los mismos que ven el seguimiento.
- Para cualquier otro alumno, 404.
- En el móvil, o si la tarjeta es estrecha (tres columnas con el menú lateral, en 1280×800), la
  línea del resumen no se ve (se sigue leyendo) para que la tarjeta del alumno quepa con sus
  avisos; «Su horario» sí se ve. Sin nada puesto: «Aún no ha puesto nada.».

**Permisos.**

- El alumno solo toca lo suyo y solo lo de hoy; lo demás da 404.
- Si su tutor tiene puesto «Ve el horario de su clase», 403.
- Los adultos no entran en las pantallas del alumno.

### B · Los pasos hechos se siguen viendo

En la cabecera de los pasos, una **tira** con un pictograma por paso, en orden:

| Paso | Cómo se ve |
| --- | --- |
| Hecho | El pictograma en color y una ✓ en un círculo: forma, no solo color. |
| El de ahora | Borde grueso y su número. |
| Los que faltan | Atenuados (gris y medio transparentes), con su número. |

**Dónde va.**

- **En el móvil:** en la fila de «Paso 2 de 4», si queda sitio; si no, en una fila suya,
  debajo. Cada pictograma mide 2,8 veces la letra pequeña, con un máximo del 8 % del alto de
  la pantalla, para que quepa en un móvil bajo.
- **En la tableta y el ordenador:** siempre en su propia fila, debajo de «Paso 2 de 4», con los
  pictogramas a 3 veces la letra del perfil (máximo, el 11 % del alto). La ✓ o el número, en
  proporción. Para dejarle sitio, el tiempo va en una sola fila: lo que queda, la barra o el
  círculo, y «Ocultar tiempo».

Revisión de Manu (04/12): al principio la tira medía 2 veces la letra pequeña (unos 38 px) y
apenas se veía.

**Con todos los pasos hechos.** La lista de pasos ya no se ve y su sitio se quedaba vacío, con
la tira pequeña en una esquina. Ahora, en ese sitio, los pasos en grande (hasta 12rem en la
tableta, en una fila; en el móvil, en filas de 3 o 4), cada uno con su ✓. Sin JavaScript se
sigue viendo la lista entera, como antes.

**Si la tira no cabe** (muchos pasos, letra 32 en el móvil), `agenda.js` la acorta. Quedan el
último hecho, el de ahora y «Te faltan N», en texto llano (sin borde: no parece un botón). N
son los que quedan, contando el de ahora: el mismo número que «Te faltan N pasos para poder
terminar». Se vuelve a medir al girar la tableta y al marcar un paso.

**El sitio que necesita.** En los móviles bajos ya no se veía «Te faltan N pasos para poder
terminar», porque repetía lo de encima. Ahora tampoco se ve el «Paso 2» de la tarjeta del paso
de ahora, que repite «Paso 2 de 4»; y las dos cosas, en cualquier móvil con letra grande (28
o 32). Las dos se siguen leyendo con el lector de pantalla.

Resultado: con 3, 5 y 8 pasos cabe sin desplazarse en todos los tamaños de revisión, con el
perfil por defecto y con el peor, salvo el peor en los dos móviles más pequeños (360×640 y
393×659). Ahí ya no cabía antes (pendiente de `tests/e2e/test_encuadre.py`): con letra 32 y
botones de 88, la parte «Hacerla» de una tarea en marcha mide más que la pantalla, y se
desplaza `<main>`, el último recurso de la 0005. Ahora se pasa menos (de 847 a 794 px en
640, y de 741 a 698 en 659), pero se pasa. Para quitarlo hay que partir «Hacerla» en dos
pantallas (el paso y «No puedo hacerla»): se decide con Tomás y con la profesora.

**Para el lector de pantalla.** La tira es un adorno (`aria-hidden`). Lo que se lee:

- «Paso 2 de 4», como antes;
- «Ya has hecho: Coger la agenda, Meter el estuche.», en un texto oculto a la vista.

El paso de ahora sigue siendo uno por pantalla, como pidió la profesora en la 0005: la tira es
más pequeña que él y no compite con él.

**El temporizador circular** (de paso, revisión de Manu del 04/12). Medía siempre 88 px y, con
letra grande, «35 min» se salía del aro. Ahora:

- crece con la letra: 3,2 veces en el móvil y 4,2 en la tableta;
- dentro, el número arriba y «min» debajo, en dos filas;
- `agenda.js` solo cambia el número;
- «Quedan 35 min» va a su izquierda, en la misma fila.

Lo comprueba `tests/e2e/test_agenda_del_alumno.py`: las cuatro esquinas del texto quedan dentro
del aro, en todos los tamaños y con los dos perfiles.

### C · «En 5 minutos: <tarea>»

**Ajuste.** `Perfil.aviso_antes_de_empezar`, por defecto activado. Está en la categoría
«Temporizador» del perfil del tutor, junto a los avisos de 5 y 1 minuto. Por eso sale en «Mi
pantalla» si el tutor deja cambiar esa categoría.

**Cuándo.** Cuando a una tarea de hoy, pendiente (sin empezar ni cancelar), le quedan 5 minutos o
menos para empezar. El texto dice los minutos de verdad: normalmente «En 5 minutos», o «En 2
minutos» si acaba de entrar.

**Dónde.** En todas las pantallas del alumno (`base.html`), también dentro de otra tarea. Esto
cambia lo que dijo la profesora en la 0005 («nada de otras tareas dentro de una tarea»): ahora lo
pide ella. Si la tarea que avisa es la que tiene abierta, no se avisa.

**Cómo.** Una ventana tranquila:

- el pictograma de la tarea;
- «En 5 minutos:» y su nombre, a las HH:MM;
- un botón grande, «Entendido», con el foco.

Esc también la cierra y el foco vuelve a donde estaba. No hay parpadeos ni animación.

**Sonido.** Uno suave al abrirse (el mismo de los avisos del temporizador, a media voz), solo
si «Sonidos de aviso» está activado y «Baja sobrecarga sensorial» no. Como en el temporizador,
la paleta «Suave» también lo quita. Si el navegador no deja sonar sin haber tocado antes la
pantalla, no suena, pero se ve igual.

**Nunca dos veces.** Se apunta en la sesión en cuanto se ha enseñado: ni al recargar ni al
cambiar de pantalla vuelve a salir esa tarea ese día.

**Cómo llega.** HTMX lo pide al cargar la pantalla y cada 30 segundos (como el aviso de la
siguiente, RNF2.1.3). Si no hay nada que avisar, la vista responde 204 y no se toca nada.

- La vista es `agenda:aviso_previo`; la ventana, `agenda/_aviso_previo.html`; la abre
  `static/js/aviso_previo.js`.
- La zona que la recibe está en `base.html` y no ocupa sitio. Solo se pinta si el perfil lo
  tiene activado: si no, ni se pregunta.
- La pantalla de una tarea dice cuál tiene abierta (`?abierta=<pk>`).
- Mientras la ventana está abierta no se pide otra. Si llega otra cosa (la sesión ha caducado),
  no se mete en la pantalla.

## Alternativas descartadas

**Elegir también la hora de empezar.** Un paso más y otra decisión con números. Rellenar en
orden, hueco a hueco, es más fácil de seguir. Si quiere otra hora, deja libre lo de antes con
«Hasta las…» o lo cambia después.

**Que el alumno pueda tapar una tarea, o que la actividad borre la tarea.** Las tareas las pone
un adulto con un motivo: el alumno no las quita desde su horario.

**Borrar la actividad cuando el tutor pone una tarea encima.** Se perdería lo que puso el alumno
y no volvería si la tarea se cancela.

**Partir la tarea en lugar de la actividad.** La tarea tiene su tiempo y su temporizador; partida
no se entiende.

**Una lista de todos los pasos en la misma pantalla.** Vuelve a lo que la profesora quitó en la
0005 (demasiada información) y no cabe con la letra 32. La tira da la idea de «llevo esto»
sin quitarle el sitio al paso de ahora.

**El aviso previo en el pie, como el de la siguiente tarea.** El pie solo está en «Tareas de
hoy» y es fácil no verlo. Se pidió que lo vea esté donde esté.

**Recordar el aviso en el navegador** (`localStorage`). No se puede probar en el servidor y
saldría otra vez en otra tableta; la sesión vale para los dos casos.

## Consecuencias

**Mi horario por defecto.** Por defecto, «Mi horario» de hoy es el del alumno, no el de la clase.

- La migración `perfil.0011` pone a todos «Lo rellena el alumno». El tutor lo cambia uno a uno.
- Las pruebas del horario de clase usan el fixture `horario_de_clase`.

**Dónde mirar la regla.** Las pantallas que necesiten saber qué está libre en la jornada usan
`del_alumno.bloques_del_dia` o `del_alumno.choque`, no filtran `ActividadDelDia` por su cuenta.

**Pendiente de antes, visto al probar C.** En un móvil de 360×640, en los 5 últimos minutos de
una tarea con pasos, el aviso del temporizador («¡Quedan 4 minutos!» y la siguiente tarea) hace
que se desplace `<main>`. Ya pasaba antes de este cambio. Se decide con los dueños del
temporizador (Jorge) y de la tarea (Tomás). Con el aviso previo activado, la siguiente tarea ya
se anuncia en su ventana: se podría quitar de ese aviso en el móvil.

**Pendiente, visto al agrandar la tira y el círculo (04/12).** Con el perfil de Lucía (letra
28, temporizador circular, «Ocultar tiempo» y «Escuchar») la tarea en marcha ya no cabía en un
móvil de 360×640 ni de 393×659, y sigue sin caber: el tiempo, con el círculo y su botón, ocupa
casi un tercio de la pantalla. A mitad de tarea se pasa algo menos que antes (902 px en 640,
antes 928); con todos los pasos hechos, más (759, antes 704), porque ahora se ven los pasos en
grande. Las pruebas miran el perfil por defecto y el peor, no este. Se decide con Jorge
(temporizador): por ejemplo, en el móvil, «Ocultar tiempo» en la fila del círculo o el círculo
sin el texto «Quedan 35 min» al lado.

**Planificar no mira el horario del alumno.** El tutor no ve las actividades del alumno al
asignar una tarea: si la pone encima, la parte (A.2).

**Preguntas para el colegio** (en el acta de la siguiente sesión):

- el catálogo real;
- si la jornada es igual todos los días;
- si quieren que el tutor vea un aviso cuando pone una tarea encima de una actividad;
- si los huecos ya pasados se deben poder rellenar;
- si, con letra 32 en un móvil pequeño, «No puedo hacerla» puede ir en una segunda pantalla
  de la tarea para que el paso de ahora quepa sin desplazarse.

**Pruebas.**

- Unitarias: `tests/test_horario_del_alumno.py`, `tests/test_pasos_hechos.py` y
  `tests/test_aviso_previo.py`.
- En navegador: `tests/e2e/test_agenda_del_alumno.py`, en los tamaños de revisión y con el peor
  perfil.
