# Diseño · antes y después (visita al colegio del 30/11)

Rama `diseno/visita-colegio`. Esta página es para que el equipo lo revise antes de fusionar con `main`.

En la visita, los propios niños dijeron que las pantallas tenían demasiada información. Aquí está cada cambio, antes y después. La explicación técnica está en la [decisión 0008](decisiones/0008-pantallas-del-estudiante-mas-visuales.md), y la guía para el equipo en [.claude/skills/despega-maquetacion](../.claude/skills/despega-maquetacion/SKILL.md).

> **Sobre las capturas:** como en la revisión anterior, es una selección en WebP (unos 0,7 MB) en `docs/diseno/visita/`. El juego completo se genera en local con `capturas/test_capturar_visita.py` (`CAPTURAS_ETIQUETA=antes` en `main` y `despues` en la rama), y `capturas/` no se sube. «Perfil por defecto» es Hugo (letra 24, botones 56); «peor perfil» es Sofía (letra 32, botones 88 y alto contraste).

## Qué se ha comprobado

- **Pruebas unitarias:**
  - 977 pasan, entre ellas las nuevas de `tests/test_visita_colegio.py`;
  - 2 fallan, igual que en `main`, porque dependen de la fecha:
    - `test_asignar_tarea::test_error_vigencia_hasta_anterior` (el día 1 de cada mes, «ayer» sale igual que «hoy»);
    - `test_centro_comedor_menu::test_pa1_un_dia_que_ya_ha_pasado_no_se_asigna`.
- **Pruebas en navegador:** 643 pasan y 0 fallan.
  - Incluyen `test_encuadre.py`, con todas las pantallas del alumno y el comedor del encargado en los 6 tamaños y con los 2 perfiles.
  - Comprueban axe sin fallos, sin desplazamiento, nada fuera de su caja, objetivos de 48 px o más y ninguna letra por debajo del 80 % de la del perfil (también los números del reloj).
  - Una prueba por cada punto de la visita, en `tests/e2e/test_visita_colegio.py`.
- **Sigue pendiente, como antes:** la tarea en marcha con el peor perfil en 360×640 y 393×659. Son las 2 pruebas marcadas como fallo conocido.
- **Auditoría `a11y-colegio`:**
  - 0 fallos críticos;
  - los avisos de orden de barrido y de foco tapado son falsos positivos explicados: el barrido va compañero a compañero y la flecha va después de la lista;
  - los contrastes nuevos cumplen (el más justo, los números del reloj sobre la franja: 3,9:1, letra grande).

## 1 · La semana al entrar, y la barra solo ahí

Al entrar, el estudiante ve los días de la semana solo con su forma, y hoy bien distinto. Es la única pantalla con la barra completa y «Salir». Tocar un día abre su horario.

| Perfil por defecto, tableta (1024×768) | Peor perfil, iPhone 15 (393×659) |
| --- | --- |
| ![Inicio con la semana, perfil por defecto, tableta](diseno/visita/inicio__defecto__1024x768__despues.webp) | ![Inicio con la semana, peor perfil, iPhone 15](diseno/visita/inicio__peor__393x659__despues.webp) |

## 2 · Mi horario: un día, reloj de agujas, «Ahora» que no parece un botón

- **Lo que se quita:** la fila de días, la barra completa y las píldoras «▶ Ahora / ○ Después».
- **Lo que llega:**
  - el título es el día;
  - cada clase lleva un reloj con su franja coloreada;
  - la flecha «Ahora» es más grande;
  - «Ahora» y «Después» van en texto;
  - las clases que ya han pasado, en gris;
  - flechas a los lados para pasar.

| | Antes | Después |
| --- | --- | --- |
| Perfil por defecto, tableta | ![Mi horario antes, tableta](diseno/visita/mi-horario__defecto__1024x768__antes.webp) | ![Mi horario después, tableta](diseno/visita/mi-horario__defecto__1024x768__despues.webp) |
| Peor perfil, iPhone 15 | ![Mi horario antes, peor perfil, móvil](diseno/visita/mi-horario__peor__393x659__antes.webp) | ![Mi horario después, peor perfil, móvil](diseno/visita/mi-horario__peor__393x659__despues.webp) |

**Tareas de hoy:** lo mismo, con «Mi semana» retirada.

| Antes | Después |
| --- | --- |
| ![Tareas de hoy antes](diseno/visita/agenda__defecto__1024x768__antes.webp) | ![Tareas de hoy después](diseno/visita/agenda__defecto__1024x768__despues.webp) |

## 3 · Dentro de la tarea: menos etiquetas, botones de decidir grandes

- **Etiquetas:** sin «Pendiente». Solo el paso de ahora dice «Ahora» y los demás van en gris.
- **Botones:** «Empezar», «Terminar» y «No puedo hacerla» son iguales y muy grandes.
- **En un móvil bajo:**
  - el botón de volver se queda en la flecha y el pictograma;
  - «Te faltan 3 pasos» y el título «Pasos» se leen pero no se ven, porque ya lo dicen «Paso 1 de 3» y sus marcas.

| | Antes | Después |
| --- | --- | --- |
| Tarea en marcha, iPhone 15 | ![Tarea en marcha antes](diseno/visita/tarea-en-curso__defecto__393x659__antes.webp) | ![Tarea en marcha después](diseno/visita/tarea-en-curso__defecto__393x659__despues.webp) |
| Tarea por empezar, tableta | ![Tarea por empezar antes](diseno/visita/tarea-regar__defecto__1024x768__antes.webp) | ![Tarea por empezar después](diseno/visita/tarea-regar__defecto__1024x768__despues.webp) |

## 4 · «No puedo hacerla» sin «Sí / No»

Los niños pulsaban «No» queriendo decir «no puedo». Ahora la ventana tiene el pictograma de la tarea y dos botones que dicen lo que hacen. El foco empieza en «Seguir con la tarea».

| Antes | Después |
| --- | --- |
| ![Ventana de no puedo antes](diseno/visita/dialogo-no-puedo__defecto__1024x768__antes.webp) | ![Ventana de no puedo después](diseno/visita/dialogo-no-puedo__defecto__1024x768__despues.webp) |

## 5 · Comedor: dos botones por compañero

Antes, cada toque cambiaba la marca en ciclo, y con letra grande los botones se rompían. Ahora cada compañero lleva «Come» y «No come» con su pictograma. En el móvil con letra grande, los botones se quedan con el pictograma; la palabra se sigue leyendo.

| | Antes | Después |
| --- | --- | --- |
| Perfil por defecto, tableta | ![Comedor antes, tableta](diseno/visita/comedor-clase__defecto__1024x768__antes.webp) | ![Comedor después, tableta](diseno/visita/comedor-clase__defecto__1024x768__despues.webp) |
| Peor perfil, iPhone 15 | ![Comedor antes, peor perfil, móvil](diseno/visita/comedor-clase__peor__393x659__antes.webp) | ![Comedor después, peor perfil, móvil](diseno/visita/comedor-clase__peor__393x659__despues.webp) |

## 6 · Contraseña: 2 de 6 imágenes, en gris hasta elegirlas

| Antes (3 de 12) | Después (2 de 6) |
| --- | --- |
| ![Contraseña antes](diseno/visita/entrar-imagenes-una__defecto__393x659__antes.webp) | ![Contraseña después](diseno/visita/entrar-imagenes-una__defecto__393x659__despues.webp) |

> **Antes de fusionar:** las contraseñas de 3 imágenes dejan de valer. Hay que poner las 2 nuevas a cada estudiante en «Editar cuenta» (o cargando la lista de nuevo).

## 7 · Tamaños más grandes, vista previa y lo que puede cambiar el alumno

- **Tamaños:** letra 20 · 24 · 28 · 32 y botones 56 · 72 · 88.
- **En el perfil del tutor:**
  - cada opción se ve como quedaría;
  - en cada categoría se elige si el alumno puede cambiarla, con «Permitir todo» y «No permitir nada».

| Perfil del tutor: tamaño de letra, antes | Después |
| --- | --- |
| ![Perfil del tutor antes](diseno/visita/perfil-letra__tutor__1024x768__antes.webp) | ![Perfil del tutor después](diseno/visita/perfil-letra__tutor__1024x768__despues.webp) |

**«Mi pantalla» del alumno** (nueva): solo lo que su tutor le deja; cada opción se guarda al tocarla.

| Categorías | Tamaño de letra |
| --- | --- |
| ![Mi pantalla](diseno/visita/mi-pantalla__peor__1024x768__despues.webp) | ![Mi pantalla, tamaño de letra](diseno/visita/mi-pantalla-letra__peor__1024x768__despues.webp) |

## 8 · Un buscador en todas las listas de adultos

Todos buscan igual: sin mirar tildes ni mayúsculas («lucia» encuentra a Lucía) y con varias palabras.

- **Listas nuevas con buscador:** Tareas planificadas, Seguimiento de hoy y Reprografía.
- **Desplegables largos con un campo para filtrar:** Comedor, Reparto, Reprografía, Vínculos, Asignar y Horario escolar.

| Tareas planificadas, antes | Después |
| --- | --- |
| ![Tareas planificadas antes](diseno/visita/planificadas__tutor__1024x768__antes.webp) | ![Tareas planificadas después](diseno/visita/planificadas__tutor__1024x768__despues.webp) |

## 9 · Plan B: el buscador de pictogramas funciona

El buscador de ARASAAC del plan B no enseñaba los resultados, y además filtraba la biblioteca con la palabra buscada. Ya funciona; lo comprueba `tests/test_visita_colegio.py`.
