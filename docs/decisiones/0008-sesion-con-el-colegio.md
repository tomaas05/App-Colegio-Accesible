# 0008 · Sesión con el colegio: dos pantallas en «Mi horario», flechas a los lados y menos cosas

- **Estado:** propuesta (rama `correciones-reunion-colegio-tomas`, pendiente de revisión del equipo)
- **Fecha:** 2026-11-30
- **Responsable:** el equipo (dueños de cada pantalla: Javi en horario y comedor, Tomás en agenda,
  Manu en la entrada y Jorge en el perfil)

## Contexto

Manu presentó la versión de `main` a una profesora y a alumnos del colegio (acta en
[docs/actas/2026-11-sesion-colegio.md](../actas/2026-11-sesion-colegio.md)). Lo que vieron
usándola:

- La contraseña tenía demasiadas opciones (12 imágenes, elegir 3) y demasiada información.
- «Mi horario» mezclaba los días y el horario de un día, con el nombre de cada día escrito
  (redundante: en el colegio usan los iconos de los días). Las asignaturas tenían forma de
  tarjeta y el alumnado intentaba pulsarlas, aunque no son tareas. En el colegio trabajan con el
  reloj de agujas: mejor eso que la hora escrita.
- No encontraban sus tareas hasta que se les enseñaba (un botón pequeño, más texto que icono).
- «Antes / Después» al pie se confundía; mejor flechas a los lados.
- Dentro de una tarea sobraban las etiquetas «Pendiente». «Terminar» y «No puedo hacerla» tenían
  que ser lo único que se pulsa, y grandes. Ante «¿No puedes hacerla?» pulsaban «No» queriendo
  decir que no podían.
- En el comedor, al agrandar, los compañeros se descolocaban, y marcar a quien no come costaba
  dos toques (el botón iba pasando por «Come»).
- La flecha de la hora era pequeña; en el perfil, el tamaño de letra no se podía ver antes de
  elegirlo, y los tamaños por defecto se quedaban cortos.

Además, la CI de `main` estaba en rojo: «Mi horario» se desplazaba con el peor perfil en la
tableta horizontal (813 px en 768), y una prueba del comedor del administrador fallaba cuando el
lunes y el miércoles de la semana caían en meses distintos.

## Decisión

- **Contraseña de imágenes: 2 de una rejilla de 6** (`IMAGENES_POR_CONTRASENA = 2`). La rejilla
  sigue en la tabla `ImagenAcceso` (los datos de prueba crean 6: perro, gato, sol, flor, coche y
  casa; Lucía entra con perro y sol). «Has elegido 0 de 2» ya no se ve, solo se lee.
  **Cambia HU-01-06** (decía 3 imágenes): hay que actualizarla en Jira y en el Product Backlog.
- **«Mi horario» en dos pantallas** (`/horario/mi-horario/`): sin `?dia`, los cinco días solo con
  su forma (`_dia_forma.html`, en grande), hoy marcado con la flecha de «Ahora» y un marco grueso;
  es donde se entra al iniciar sesión. Con `?dia=1…5`, el horario de ese día; «‹ Días» vuelve.
- **Asignaturas sin aspecto de botón** (`.clase`, sin borde): dibujo, nombre y un **reloj de
  agujas** (`{% reloj %}` en `apps/horario/templatetags/reloj.py`) con la franja resaltada y las
  agujas en la hora de empezar. La hora escrita queda solo para el lector de pantalla.
- **Siempre claro qué toca:** hoy se destaca la clase o la tarea de ahora («▶ Ahora») o, si no hay,
  la siguiente («› Lo siguiente»), y la línea se abre por ella; con el día acabado, por la última.
  «Mi horario» respeta también el máximo de tarjetas del perfil.
- **Menos cosas por defecto:** perfiles nuevos con 3 tarjetas a la vez (antes 6) y letra 24
  (antes 20). Migración `perfil/0007`. No se tocan los perfiles ya guardados.
- **Flechas a los lados** (`templates/_flecha_lado.html` y, en el móvil, `_flechas_pie.html`):
  en «Mi horario», «Tareas de hoy», otro día, «Mi semana» y el comedor del encargado. ‹ va antes
  de la lista en el DOM y › después (orden de barrido = visual). En el móvil la línea va en
  vertical y no hay sitio a los lados con la letra grande: van juntas al pie, en una fila, como
  iba «Antes / Después». `paginar.js` admite varios paginadores con el mismo `data-paginador`.
  La flecha que no lleva a nada no se ve (no deja hueco que mueva la lista) y el foco pasa a la
  otra. «Página 2 de 3» se sigue anunciando.
- **Botón «Tareas de hoy» grande con pictograma** (`templates/_boton_tareas.html`), el de la agenda
  de ARASAAC (id 5898, `mis-tareas.png`), abajo a la derecha en las dos pantallas de «Mi horario».
- **Tarea:** sin etiqueta «Pendiente» a la vista (en la ficha ni en los pasos; se lee). «Empezar» o
  «Terminar» y «No puedo hacerla» son dos botones grandes del mismo tamaño, uno al lado del otro,
  con icono SVG (✓, ✕, ▶) en lugar de glifos en `::before`. «No puedo hacerla» con borde y texto
  `--error`.
- **Confirmaciones sin «Sí / No»:** el botón que confirma repite la acción («✓ He terminado»,
  «✕ No puedo hacerla») y el otro es siempre «‹ Volver a la tarea», con el foco.
- **Comedor (B61):** cada compañero, una tarjeta con su avatar, su nombre y dos botones con el
  pictograma del comedor (tachado para «No come») y `aria-pressed`. `centro.js` pone
  `aria-pressed` cuando llega la marca guardada; los botones no se sustituyen y el foco se queda.
  La rejilla mide en `em`: con letra grande caben menos por fila y por página. En el móvil con
  letra 24 o 32, lo que no cabe se lee pero no se ve (subtítulo, tutor de cada clase, qué clases
  faltan).
- **Flecha «Ahora»** al doble, en `em`. **Perfil visual:** cada tamaño de letra escrito con su
  tamaño (la única excepción a «nunca rem en la letra», marcada `/* muestra absoluta */`).
- **Fallos que había:** «Mi horario» ya cabe con el peor perfil en los 7 tamaños; el comedor del
  administrador, en un mes que ya ha pasado, dice por qué no se guarda (antes, 400 sin aviso), y
  su prueba ya no depende del día en que se pasa.

## Alternativas descartadas

- **Entrar por el horario de hoy** con un botón para cambiar de día: el equipo eligió entrar por
  la pantalla de días, como propusieron los alumnos.
- **Comedor «todos comen y se toca a quien no»:** más rápido, pero cambia la PA5 de HU-05-04
  (hay que marcar a todos antes de terminar la clase).
- **Flechas arriba y abajo en el móvil:** dos filas de botones de 80 px; con el peor perfil no
  cabía ni una clase.
- **Hora escrita y reloj a la vez:** más cosas en pantalla, que es lo que se pidió quitar.

## Consecuencias

- Cambian HU-01-06 (2 imágenes) y el texto de las confirmaciones de HU-02-07 («He terminado» /
  «No puedo hacerla» / «Volver a la tarea» en lugar de «Sí / No»): actualizar Jira.
- Una base de datos ya cargada con 12 imágenes y combinaciones de 3 necesita
  `cargar_datos_prueba --reiniciar` (las combinaciones de 3 ya no entran).
- No se hacen ahora (acta, 3.3 y 3.4): que el alumnado rellene su horario, ni que personalice su
  app o cree sus tareas (iteración 3, HU-04-05 y HU-03-09/10).
- Pruebas: `tests/test_sesion_colegio.py`, `tests/e2e/test_sesion_colegio.py` y «Mi horario» de un
  día en `tests/e2e/test_encuadre.py`.
