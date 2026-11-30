# Acta · Sesión con la profesora y el alumnado del colegio (noviembre de 2026)

> Fecha exacta de la sesión: pendiente de completar por el secretario (después del 25/11/2026,
> con la versión de `main` de ese día).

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

Lo aplicado está en la rama `correciones-reunion-colegio-tomas` y en la
[decisión 0008](../decisiones/0008-sesion-con-el-colegio.md).

### Alumnado

| # | Qué dijeron | Qué se ha hecho |
| --- | --- | --- |
| 2.1 | Contraseñas: demasiadas opciones; menos, para recordarla y que no abrume | Rejilla de 6 imágenes (antes 12) y se eligen 2 (antes 3). «Has elegido 0 de 2» solo se lee. Cambia HU-01-06 |
| 2.2 | La flecha de la hora, pequeña | Flecha «Ahora» al doble y en `em` (crece con la letra del perfil) |
| 2.3 | Días de la semana: separar los días y el horario del día; solo los iconos del colegio | «Mi horario» en dos pantallas: los días (solo su forma, hoy con flecha y marco) y el horario del día elegido. Se entra por la de los días |
| 2.4 | Dentro de una tarea, sin etiquetas «Pendiente»: solo la de ahora | Fuera «Pendiente» en la ficha, en los pasos y en «Tareas de hoy» (se sigue leyendo). En «Mi horario», fuera «Ya ha pasado» y «Después» |
| 2.4.1 | Comedor: botones que se descolocan al agrandar; otra forma de marcar a quien no come; iconos en come / no come; más sencillo | Cada compañero con dos botones con el pictograma del comedor («Come» y, tachado, «No come»), `aria-pressed`. Rejilla en `em`: ya no se monta con letra 32 y botones de 80 |
| 2.4.2 | «He terminado» y «No puedo hacerlo», mucho más grandes y sin duda de que son las opciones | Dos botones grandes, iguales y juntos, con icono |
| 2.4.3 | En el horario, muchas menos cosas por defecto y siempre clara la tarea de ahora o la más cercana | Por defecto 3 tarjetas (antes 6) también en «Mi horario»; «▶ Ahora» o «› Lo siguiente», y se abre por ella (o por la última si el día ha acabado) |
| 2.4.4 | Flechas a los lados en lugar de «Antes / Después» abajo | Flechas grandes a los lados (en el móvil, juntas al pie) en horario, tareas, semana y comedor |
| 2.4.5 | Que quede claro cómo ir a sus tareas | Botón grande «Tareas de hoy», abajo a la derecha en las dos pantallas de «Mi horario» |
| 2.4.6 | En «No puedo hacerla» pulsaban «No» después | La confirmación ya no tiene «Sí / No»: «✕ No puedo hacerla» y «‹ Volver a la tarea» (igual en «Terminar»: «✓ He terminado») |
| 2.4.7 | Pictograma para el botón de tareas | Pictograma de la agenda de ARASAAC (5898). Si preferís otro, se cambia su id en `static/img/pictogramas/listado.csv` |
| 2.4.8 | Perfil: ver cada tamaño de letra antes de elegirlo; tamaños por defecto más grandes | Cada opción escrita con su tamaño; letra 24 por defecto (antes 20) |
| 2.4.9 | El dibujo de las clases del día invita a pulsarlo y no lleva a nada | Las asignaturas ya no tienen forma de tarjeta ni borde (no se pulsan: no son tareas) |

### Profesora

| # | Qué dijo | Qué se ha hecho |
| --- | --- | --- |
| 3.1 | Contraseñas: mucha información | Ver 2.1 |
| 3.2 | Un reloj de agujas debajo de cada asignatura, en grande y con la franja resaltada, en vez de la hora encima | Reloj SVG con la franja resaltada y las agujas en la hora de empezar. La hora escrita solo se lee |
| 3.3 | Que los alumnos rellenen su propio horario | **No se hace (por ahora):** se pidió por primera vez en esta sesión, sin margen |
| 3.4 | Que los alumnos personalicen su app (con posibilidad de capárselo) y creen sus tareas | **Iteración 3**, como estaba previsto (HU-04-05, HU-03-09 y HU-03-10; el permiso ya existe: «Crear tareas» en el perfil) |

## 4. Otros fallos corregidos en la misma rama

- La CI de `main` fallaba: «Mi horario» se desplazaba con el peor perfil en la tableta horizontal.
- El comedor del administrador respondía 400 sin decir por qué en un mes ya pasado, y su prueba
  fallaba cuando el lunes y el miércoles de la semana caían en meses distintos.
- Un aviso de Pillow (`getdata`, que se quita en Pillow 14) en una prueba.

## 5. Tareas

| Tarea | Responsable | Fecha |
| --- | --- | --- |
| Revisar y fusionar la rama `correciones-reunion-colegio-tomas` | Úrsula (calidad) y un compañero | Pendiente |
| Actualizar HU-01-06 (2 imágenes) y HU-02-07 (textos de la confirmación) en Jira y en el Product Backlog | Javi | Pendiente |
| Completar la fecha de esta acta | Jorge | Pendiente |
| Confirmar con el colegio el pictograma de «Tareas de hoy» | Manu | Próxima sesión |
