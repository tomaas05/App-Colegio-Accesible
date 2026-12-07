# 0008 · Pantallas del estudiante más visuales (visita al colegio)

- **Estado:** propuesta (rama `diseno/visita-colegio`, pendiente de revisión del equipo)
- **Fecha:** 2026-12-01 (visita del 30/11)
- **Responsable:** Manu Izquierdo (con los dueños de cada pantalla). Con aportaciones de la rama
  de Tomás (`correciones-reunion-colegio-tomas`), que resolvía lo mismo por otro camino; lo útil
  de la suya está incluido aquí y su rama no se fusiona.
- **Acta:** [docs/actas/2026-11-30-sesion-colegio.md](../actas/2026-11-30-sesion-colegio.md)

## Contexto

El 30/11 probamos la app en el colegio con el alumnado. Los propios niños nos dijeron que las
pantallas tenían demasiada información. Pedían algo más visual: menos texto, los iconos que ya
conocen, botones más grandes y una hora que se entienda.

Lo que vimos:

- **La hora.** La flecha «Ahora» era pequeña. «De 10:00 a 11:00» no lo leían, pero en clase
  trabajan con el reloj de agujas.
- **Lo que parecía un botón.** La píldora «▶ Ahora» parecía un botón y la pulsaban esperando que
  pasara algo.
- **«No puedo hacerla».** Ante «¿No puedes hacerla? Sí / No», pulsaban «No» queriendo decir «no
  puedo».
- **Los botones de decidir.** «Empezar», «Terminar» y «No puedo» no destacaban como las únicas
  opciones de la pantalla.
- **El comedor.** Con letra grande, los botones del comedor se rompían.
- **La contraseña.** Tres imágenes de doce les costaba.
- **El inicio.** Querían empezar por la semana: los días con su forma, sin texto.
- **Los tamaños.** Los tutores pidieron tamaños más grandes y poder dejar al alumno cambiar su
  pantalla.

Además, el buscador de pictogramas del plan B no funcionaba y cada lista de adultos buscaba de
una forma distinta.

## Decisión

### Inicio y barra

- **Pantalla de inicio** (`horario:inicio`, `/horario/semana/`) al entrar:
  - los días de lunes a viernes, uno junto a otro, solo con su forma;
  - hoy, más ancho, con borde grueso, fondo y «Hoy» encima (no solo el color);
  - tocar un día abre «Mi horario» de ese día;
  - en fin de semana, la semana que viene;
  - si hay un aviso de cambio sin ver, primero el aviso;
  - si el tutor lo permite, el botón «Mi pantalla».
- **La barra completa** (fecha, nombre, avatar, hora y «Salir») **solo está en el inicio.** Las
  demás pantallas del estudiante extienden `base_estudiante.html`, que lleva la barra sencilla:
  - un botón grande de volver con el pictograma de ARASAAC (`_volver_picto.html`);
  - el título.

  En el móvil, el botón de volver se queda en la flecha y el pictograma (la palabra se sigue
  leyendo), salvo con el perfil «solo texto».
- **«Mi semana» se retira** de momento: `agenda.views.SEMANA_ACTIVA = False`. Sus direcciones
  llevan al inicio y el código y sus pruebas se conservan.

### Mi horario y Tareas de hoy

- «Mi horario» es de un día, sin la fila de días (se llega desde el inicio). El título es la forma
  del día y su nombre, con «hoy» si lo es. «Tareas de hoy», con su pictograma, solo sale hoy.
- **Menos cosas a la vez** (de la rama de Tomás):
  - los perfiles nuevos ven 3 tarjetas a la vez (antes 6), y «Mi horario» también respeta ese
    máximo;
  - con el día ya acabado, «Mi horario» se abre por la última clase.
- **Reloj de agujas** (`{% reloj inicio fin %}`, `apps/comun/templatetags/reloj.py`):
  - la esfera con el trozo de la franja coloreado y las agujas en la hora de empezar;
  - es una imagen con su nombre («De 10:00 a 11:00»);
  - nunca es más pequeño que tres veces la letra del perfil, así que sus números se leen como el
    resto;
  - va en «Mi horario», en las tarjetas de las tareas y en la tarea.
- **Cómo se ve la hora, por alumno** (`Perfil.muestra_hora`, categoría «Cómo se ve la hora»):
  - la profesora pidió el reloj en vez de la hora escrita, así que es lo que sale por defecto;
  - el tutor puede elegir por alumno el reloj, la hora en números, los dos o ninguno (la hora se
    sigue leyendo con lector de pantalla);
  - también la puede dejar cambiar al alumno en «Mi pantalla»;
  - los adultos, sin perfil, ven los dos.
- **El reloj se toca para verlo en grande** (`static/js/reloj.js`):
  - una ventana con el reloj casi a pantalla completa, el nombre de la clase o la tarea y un botón
    «Cerrar» con el foco;
  - solo donde el reloj no está dentro de un enlace: en «Mi horario» y dentro de la tarea. En
    «Tareas de hoy» cada tarjeta ya abre su tarea, y un botón dentro de un enlace no es válido
    (lía al pulsador y al lector);
  - sin JavaScript el reloj se ve igual, solo que no se amplía.
- **«Ahora» no parece un botón:**
  - «Ahora» y «Después» van en texto, sin píldora;
  - la tarjeta de ahora lleva borde grueso y fondo, y las que han pasado van en gris con ✓;
  - la flecha «Ahora» es más grande y lleva la palabra encima. La palabra se corre hacia dentro
    según la hora, así nunca se sale de la pantalla.
- **Flechas a los lados** (`_flecha.html`, `data-pag-de` en `paginar.js`) en lugar de
  «Anterior / Siguiente» al pie:
  - en el DOM van antes y después de la lista, que es como se ven y como se barren;
  - en el móvil van arriba y abajo y ocupan todo el ancho, con un alto mínimo de 48 px.

### Dentro de la tarea

- Sin «Pendiente»: solo el paso de ahora lleva «Ahora» (en texto) y los demás van en gris.
- **Botones de decidir.** «Empezar», «Terminar» y «No puedo hacerla» son iguales y muy grandes:
  `max(var(--toque-grande), 12dvh)`, con icono y `--letra-xl`.
- **Confirmar sin Sí / No.** La ventana lleva el pictograma, el nombre de la tarea y dos botones
  que dicen lo que hacen: «Seguir con la tarea» (con el foco) y «He terminado» o «No puedo
  hacerla».
- **En un móvil bajo** (360×640, 393×659) no hay sitio para todo:
  - «Te faltan N pasos» y el título «Pasos» se siguen leyendo pero no se ven;
  - ya lo dicen «Paso 1 de 3» y sus marcas.

### Contraseña con imágenes

- **2 de 6, igual para todos** (`IMAGENES_POR_CONTRASENA = 2`, `IMAGENES_EN_LA_REJILLA = 6`).
- Al principio las imágenes van un poco en gris y, al elegirlas, toman color, borde grueso y ✓.
- Una tercera no se elige: se ve el aviso «Ya están las 2: quita una para cambiarla».
- «Has elegido 1 de 2» se lee pero no se ve (menos información; como en la rama de Tomás). El
  título ya dice «Elige tus 2 imágenes».
- La migración `usuarios 0004` deja activas las 6 primeras.
- **Las contraseñas de 3 imágenes dejan de valer** (van con hash): el administrador pone las 2
  nuevas en «Editar cuenta». Ver la decisión 0002.

### Tamaños más grandes y que se puedan ampliar

- **Letra 20 · 24 · 28 · 32. Botones 56 · 72 · 88.** Los perfiles guardados pasan al tamaño de su
  mismo puesto en la escala (migración `perfil 0007`).
- Los ajustes de letra grande van con `html[data-letra-grande]` (28 o más, `Perfil.letra_grande`),
  nunca con `[data-letra="32"]`.
- Una prueba comprueba que cada tamaño del modelo tiene su regla en `tokens.css`.
- **Peor perfil:** letra 32, botones 88 y alto contraste (Sofía, A03).

### Lo que el alumno puede cambiar (HU-04-05, adelantada)

- `Perfil.puede_cambiar`: la lista de categorías que el tutor deja cambiar.
- **En el perfil del tutor:**
  - una casilla en cada categoría, al final de su lista de opciones (en el móvil, si no cabe, pasa
    a la última pantalla), con la letra y los botones del adulto aunque esté dentro de la vista
    previa;
  - un candado en la lista de categorías (en el móvil, solo el dibujo; el texto se sigue leyendo);
  - «Permitir todo» y «No permitir nada», en un plegable que en la tableta y el ordenador empieza
    abierto y en el móvil ocupa una línea;
  - una vista previa en cada opción: cada tamaño de letra en su tamaño, cada botón en su alto, y
    el tema y los colores pintados.
- **«Mi pantalla» del alumno** (`/perfil/mi-pantalla/`):
  - solo las categorías permitidas;
  - cada opción, como quedaría;
  - tocarla la guarda al momento.
- **En el servidor:**
  - lo no permitido da 403;
  - una opción que no existe da 400.

#### Cierre en la iteración 3 (HU-04-05, AGENDA-250)

- **El temporizador son tres categorías,** como en el boceto B55:
  - «Tipo de temporizador»;
  - «Mostrar u ocultar el temporizador» (verlo al abrir una tarea y poder esconderlo);
  - «Sonidos».
- **Solo el tutor** cambia los avisos (5 minutos, 1 minuto y antes de empezar) y la baja sobrecarga
  sensorial (`AJUSTES_DEL_TUTOR`), como «Mi horario»:
  - no tienen casilla y su tarjeta dice «Solo el tutor»;
  - no salen en «Mi pantalla», tampoco con «Permitir todo»;
  - un envío a mano da 403.
- **Quien podía cambiar «Temporizador»** puede cambiar las tres nuevas (migración `perfil 0012`,
  que se puede deshacer).
- **Una preferencia nueva** se puede permitir (por ejemplo, la posición de los botones de HU-04-06)
  con tres cosas:
  - una entrada en `CATEGORIAS_PERFIL`;
  - su campo en el formulario;
  - su panel, su tarjeta y su paginador en `perfil/editar.html`.

  Una prueba avisa si falta alguna.
- **En el perfil del tutor, cada cosa con su letra.** La vista previa son las tarjetas de las
  categorías y las opciones con muestra: van con la letra del alumno. Lo que es para el tutor va
  con la suya (`--letra-tutor` en `perfil.css` y `data-letra="20"`):
  - el título y el nombre de cada grupo;
  - las ayudas;
  - las casillas de sí o no;
  - «puede cambiarlo».

  Con la letra 32 de Sofía en un móvil de 360 px, un título en tres líneas no dejaba sitio ni
  para una opción. La prueba e2e recorre cada pantalla de categorías y cada panel en los 7
  tamaños.
- **En «Mi pantalla»,** al elegir una opción la pantalla vuelve a la página de esa opción, para
  que el alumno vea su ✓.

### Comedor del encargado (HU-05-04)

- **Dos botones por compañero,** «Come» y «No come», con su pictograma y `aria-pressed`, en lugar
  de un toque que cambiaba la marca en ciclo.
- Con HTMX los botones no se sustituyen, así que el foco se queda.
- La espera contra la pulsación larga es por botón.
- Los anchos van en `em`.
- En el móvil con letra grande, los botones se quedan con el pictograma.
- Las clases llevan flechas a los lados.

### Un buscador en todas las listas de adultos

- **`apps/comun/buscar.py`:**
  - no mira tildes ni mayúsculas y admite varias palabras, cada una en algún campo;
  - en la base de datos usa `TRANSLATE` y `LOWER`, sin la extensión `unaccent`, que pide permisos
    de superusuario;
  - para listas ya calculadas, `coincide()`.
- **Listas de página** (`_buscador.html`, por GET; cuántos salen va en `role="status"`):
  - Alumnos, Biblioteca, Plan B, Mis estudiantes, Tareas planificadas, Seguimiento de hoy y
    Reprografía;
  - donde cada tarjeta es alta (Seguimiento y Reprografía), plegado (`plegado=True`). En
    Seguimiento va en la cabecera, junto a «Actualizar», y en el móvil es solo la lupa: así la
    tarjeta con aviso sigue cabiendo entera.
- **Desplegables y casillas dentro de un formulario** (`_filtrar.html` + `buscar.js`):
  - filtran al escribir, sin enviar ni perder lo escrito;
  - están en Comedor y Reparto, Reprografía, Vínculos (tutor y familiar), Asignar (tarea y
    alumnos) y Horario escolar.
- `ClaseAdmin.search_fields`.

### Foco tras marcar un paso

- Al pulsar «Hecho», `agenda.js` lleva el foco al «Hecho» siguiente después de que `paginar.js`
  reparta los pasos (dos fotogramas más tarde). Antes, a veces la página del botón se ocultaba un
  instante y el foco se perdía. Pasaba también en `main`, y es justo lo que necesita quien usa
  pulsador.

### Arreglos de la rama de Tomás

- El comedor del administrador, en un mes ya pasado, decía 400 sin explicar por qué. Ahora dice
  «No se ha guardado: ese mes ya ha pasado».
- Los botones de «Se acabó el tiempo» estaban a 7 px; ahora, a `var(--separacion)` (12 px).
- Dos pruebas dependían de la fecha y dejaban la CI en rojo algunos días: la del comedor y la de
  la vigencia en «Asignar» (el día 1 de cada mes).
- Un aviso de Pillow 14 en una prueba (`getdata` → `get_flattened_data`).

### Ajustes que no hacían lo que decían (revisión del 01/12)

Se buscaron opciones que se pudieran elegir y no tuvieran efecto. Para cada una se escribió
primero una prueba que reproducía el fallo:

- **«Crear tareas»** (`creacion_tareas`) se guardaba pero no hacía nada. Sus pantallas del
  estudiante (B31 y B32) son de la iteración 3 (HU-03-09 y HU-03-10).
  - Hasta entonces no se ofrece, ni al tutor ni en «Mi pantalla». El dato se conserva.
  - Además, al estar en «Mi pantalla», un alumno podía darse ese permiso a sí mismo.
- **«La semana completa»** («Qué tareas ve») hacía lo mismo que «Todo el día» con «Mi semana»
  retirada.
  - No se ofrece mientras «Mi semana» esté retirada (`alcances_disponibles`).
  - Quien la tenía ve elegido «Todo el día», que es lo que ve.
  - Si «Mi semana» vuelve, la opción vuelve sola.
- **Los avisos del temporizador** (HU-07-02) salían siempre, los quitara o no el tutor.
  - `agenda.js` leía `dataset.aviso1`, pero el atributo es `data-aviso-1`, y un guion seguido de
    un número no se convierte.
  - Además, el de 1 minuto salía si estaba puesto el de 5.
  - Ahora cada uno suena solo si está puesto.
- **Alumnos que entran con contraseña:**
  - no se les podía poner una nueva desde la app (solo desde `/admin/`);
  - a ningún alumno se le podía cambiar cómo entra.

  Ahora «Editar cuenta» deja elegir «Cómo entra» y poner las 2 imágenes o la contraseña nuevas.
  Si cambia cómo entra, hay que poner lo nuevo; si no, no se guarda.

### Plan B

- **El buscador de pictogramas ya funciona.** `pictogramas:buscar` acepta el campo
  `arasaac_id_alternativa` (antes lo cambiaba por el de la tarea y el resultado no llegaba).
- Su texto se llama `q_picto` y ya no choca con el filtro `q` de la biblioteca.

## Alternativas descartadas

- **Barra completa en todas las pantallas:** es lo que había, y era lo que sobraba.
- **Mantener 3 de 12 imágenes con ayudas:** la profesora prefirió 2 de 6 para todos.
- **Reloj solo en texto («10:00 – 11:00») para todos:** no es como trabajan la hora en clase.
  Queda como opción del perfil para quien lo necesite.
- **Entrar por el horario de hoy, con un botón para cambiar de día** (de la decisión de Tomás):
  los alumnos pidieron separar los días del horario de un día.
- **«Mi horario» en dos pantallas, días y horario, con la barra completa en las dos** (la rama de
  Tomás): el inicio con la semana hace lo mismo y deja la barra solo ahí, que era lo que sobraba.
- **Flechas juntas al pie en el móvil** (la rama de Tomás): las dos valían; se quedan arriba y
  abajo, apuntando hacia donde está lo de antes y lo de después.
- **Comedor «todos comen y se toca a quien no»** (de la decisión de Tomás): más rápido, pero
  cambia la PA5 de HU-05-04 (hay que marcar a todos antes de terminar la clase).
- **La extensión `unaccent` de PostgreSQL:** pide permisos de superusuario que quizá no haya en el
  servidor del colegio.
- **Un desplegable propio (combobox ARIA)** para buscar en los formularios: más difícil de hacer
  accesible y con pulsador. Se queda el `<select>` nativo y un campo encima que lo filtra.

## Consecuencias

- **Hay que poner las 2 imágenes nuevas** a cada estudiante que entraba con imágenes, en
  «Editar cuenta» o con una carga nueva. Hasta entonces no puede entrar con imágenes.
- **Pruebas de aceptación de Jira que cambian:**
  - HU-01-06: 2 de 6 imágenes; al entrar, la semana;
  - HU-04-05: se adelanta de la iteración 3;
  - HU-02-06: «Mi semana» retirada de momento;
  - HU-05-04: marcar con dos botones, sin ciclo.
- **Sigue pendiente (Tomás):** con el peor perfil (letra 32 y botones 88) en 360×640 y 393×659,
  «Hacerla» de una tarea en marcha no cabe y se desplaza `<main>` (ver la decisión 0007). En
  412×780 ya cabe.
- **No se hace ahora** (iteración 3): que el alumno rellene su horario o cree sus propias tareas.
- **Pruebas:**
  - `tests/test_visita_colegio.py` (unitarias);
  - `tests/e2e/test_visita_colegio.py` (una por punto de la visita);
  - `test_encuadre.py` con las pantallas nuevas (inicio, Mi pantalla y comedor) en los 6 tamaños
    y con los dos perfiles.
