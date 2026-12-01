# Acta · Sesión con la profesora y el alumnado del colegio (30/11/2026)

> Redactada a partir de la de Tomás (rama `correciones-reunion-colegio-tomas`). Lo que se ha
> hecho, en la rama conjunta `diseno/visita-colegio` y en la
> [decisión 0008](../decisiones/0008-pantallas-del-estudiante-mas-visuales.md).

## 1. Asistentes y roles

- Javier Romero Gálvez · Coordinador
- Úrsula Barato Berdugo · Gestora de Calidad
- Tomás Serrano Borrego · Catalogador
- Manuel Jesús Izquierdo Izquierdo · Presentador
- Jorge García Rubio · Secretario

Por el colegio: una profesora y alumnos del centro.

## 2. Orden del día

1. Manu presenta al cliente la versión actual de la aplicación.
2. Apuntes del alumnado.
3. Apuntes de la profesora.

## 3. Apuntes y qué se ha hecho

### Alumnado

| # | Qué dijeron | Qué se ha hecho |
| --- | --- | --- |
| 2.1 | Contraseñas: demasiadas opciones; menos, para recordarla y que no abrume | Rejilla de 6 imágenes (antes 12) y se eligen 2 (antes 3). Empiezan en gris y cogen color al elegirlas. «Has elegido 1 de 2» se lee pero no se ve; si tocan una tercera, se ve el aviso. El administrador pone las 2 nuevas en «Editar cuenta». Cambia HU-01-06 |
| 2.2 | La flecha de la hora, pequeña | Flecha «Ahora» más grande, con la palabra y la hora de ahora encima |
| 2.3 | Días de la semana: separar los días y el horario del día; solo los iconos del colegio | Al entrar, la semana: los días con su forma, en grande, y hoy destacado. Al tocar uno, «Mi horario» de ese día (sin la fila de días). La barra completa solo está en esa pantalla |
| 2.4 | Dentro de una tarea, sin etiquetas «Pendiente»: solo la de ahora | Fuera «Pendiente». Solo el paso de ahora dice «Ahora» (en texto) y los demás van en gris |
| 2.4.1 | Comedor: botones que se descolocan al agrandar; otra forma de marcar a quien no come; iconos en come / no come; más sencillo | Dos botones por compañero, «Come» y «No come», con pictograma y `aria-pressed`. Rejilla en `em`: ya no se descoloca con la letra grande |
| 2.4.2 | «He terminado» y «No puedo hacerlo», mucho más grandes y sin duda de que son las opciones | «Empezar», «Terminar» y «No puedo hacerla», grandes e iguales, con icono |
| 2.4.3 | En el horario, muchas menos cosas por defecto y siempre clara la tarea de ahora o la más cercana | Por defecto 3 tarjetas a la vez (antes 6), también en «Mi horario». Se abre por la de ahora (o la siguiente; con el día acabado, por la última) |
| 2.4.4 | Flechas a los lados en lugar de «Antes / Después» abajo | Flechas grandes a los lados (en el móvil, arriba y abajo de la lista) |
| 2.4.5 | Que quede claro cómo ir a sus tareas | Botón grande «Tareas de hoy» con pictograma en «Mi horario» |
| 2.4.6 | En «No puedo hacerla» pulsaban «No» después | Sin «Sí / No»: el pictograma de la tarea y dos botones que dicen lo que hacen. El foco empieza en «Seguir con la tarea» |
| 2.4.7 | Pictograma para el botón de tareas | Pictograma de ARASAAC en «Tareas de hoy» y en todos los botones de volver |
| 2.4.8 | Perfil: ver cada tamaño de letra antes de elegirlo; tamaños por defecto más grandes | Vista previa en cada opción (letra, botones, tema, colores y hora). Tamaños más grandes: letra 20, 24, 28 o 32 y botones 56, 72 u 88 |
| 2.4.9 | El dibujo de las clases del día invita a pulsarlo y no lleva a nada | «Ahora» y «Después» en texto, sin forma de botón. Lo que sí se pulsa es el reloj, para verlo en grande |

### Profesora

| # | Qué dijo | Qué se ha hecho |
| --- | --- | --- |
| 3.1 | Contraseñas: mucha información | Ver 2.1 |
| 3.2 | Un reloj de agujas debajo de cada asignatura, en grande y con la franja resaltada, en vez de la hora encima | Reloj de agujas con la franja resaltada en cada clase y en cada tarea. Se toca para verlo en grande. El tutor elige por alumno qué se ve: el reloj (por defecto), la hora en números, los dos o ninguno |
| 3.3 | Que los alumnos rellenen su propio horario | **No se hace por ahora:** se pidió por primera vez en esta sesión |
| 3.4 | Que los alumnos personalicen su app (con posibilidad de capárselo) y creen sus tareas | **Personalizar, sí (se adelanta HU-04-05):** el tutor marca qué puede cambiar cada alumno, que lo cambia en «Mi pantalla». **Crear sus tareas:** iteración 3 (HU-03-09 y HU-03-10) |

## 4. Otros cambios y fallos corregidos en la misma rama

- **«Mi semana»:** retirada de momento (demasiada información). Su código se conserva.
- **Buscador en todas las listas de los adultos:** no mira tildes ni mayúsculas y admite varias palabras.
- **Plan B:** el buscador de pictogramas de ARASAAC no enseñaba los resultados.
- **De la rama de Tomás:**
  - el comedor del administrador respondía 400 sin decir por qué en un mes ya pasado;
  - los botones de «Se acabó el tiempo» estaban a 7 px;
  - dos pruebas dependían de la fecha (la del comedor y una de «Asignar»);
  - un aviso de Pillow.

## 5. Tareas

| Tarea | Responsable | Fecha |
| --- | --- | --- |
| Revisar y fusionar la rama `diseno/visita-colegio` (la de Tomás queda cerrada: lo útil está incluido) | Úrsula (calidad) y un compañero | Pendiente |
| Actualizar en Jira y en el Product Backlog: HU-01-06 (2 imágenes), HU-02-07 (textos de la confirmación), HU-04-05 (adelantada), HU-02-06 («Mi semana» retirada de momento) y HU-05-04 (dos botones) | Javi | Pendiente |
| Poner las 2 imágenes nuevas a cada estudiante que entraba con imágenes | Administración (Manu) | Al fusionar |
| Confirmar con el colegio los pictogramas de «Tareas de hoy» y de los botones de volver | Manu | Próxima sesión |
