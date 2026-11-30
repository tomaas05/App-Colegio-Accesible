# Informe de accesibilidad y usabilidad: pantallas cambiadas tras la sesión con el colegio

**Fecha:** 30/11/2026 · **Herramientas:** axe-core 4.11, Lighthouse 13.6, recorrido con teclado
(Playwright, skill `a11y-colegio`), las pruebas de navegador del proyecto (`revisar` en los 6
tamaños con el perfil por defecto y con el peor) y revisión manual de las capturas.
**Dispositivos medidos:** tableta 1024×768 y móvil 390×844 (skill); 360×640, 393×659, 412×780,
1024×768, 1280×800 y 1366×768 (pruebas del proyecto).

Rama `correciones-reunion-colegio-tomas`. Acta en [actas/2026-11-sesion-colegio.md](actas/2026-11-sesion-colegio.md)
y decisión en [decisiones/0008-sesion-con-el-colegio.md](decisiones/0008-sesion-con-el-colegio.md).

## Resumen

Sin fallos de axe en ninguna pantalla revisada. Lighthouse da 100/100 en accesibilidad y en
buenas prácticas, en móvil y escritorio, en «Mi horario» (días y un día) y en el comedor del
encargado. La auditoría encontró dos fallos y se corrigieron: el rol `group` en un `<form>` y la
separación de 7 px entre los botones de «Se acabó el tiempo». Quedan dos avisos que son falsos
positivos (abajo).

## Corregido durante la auditoría

| # | Problema | Dónde | Criterio | Arreglo |
| --- | --- | --- | --- | --- |
| 1 | Los botones de «Se acabó el tiempo» estaban a 7,2 px: con poca precisión se pulsa el de al lado (ya pasaba en `main`) | `.tiempo__agotado-opciones` | 2.5.8 y regla del proyecto (12 px) | `gap: var(--separacion)` |
| 2 | `role="group"` sobre un `<form>` (axe, buena práctica) | comedor B61 | ARIA | El grupo pasa a un `<div class="comedor__botones">` dentro del formulario |
| 3 | Con dos botones por compañero, 15 paradas de barrido en la tableta | comedor B61 | Usabilidad con pulsador (umbral del proyecto: 12) | Como mucho las «Tarjetas a la vez» del perfil (3 por defecto): 10 paradas |
| 4 | Números del reloj de 11 px (en unidades del SVG): en un reloj pequeño no se leían | «Mi horario» de un día | 1.4.4 / legibilidad | Solo 12, 3, 6 y 9, a 15/100 del reloj, y solo si el reloj mide 5,4 veces la letra del perfil y 107 px o más (container query); si no, marcas largas |

## Orden de barrido

- **Mi horario (días):** 1 «Saltar al contenido» → 2 Salir → 3–7 lunes a viernes → 8 Tareas de hoy.
- **Mi horario (un día):** Días → ‹ → (las asignaturas no se pulsan) → › → Tareas de hoy: 4 paradas.
  Antes (`main`): 5 días + «Antes / Después» + Tareas = 8.
- **Tareas de hoy:** Salir → ‹ → tarjetas → › → Mi semana → Mi horario. Las flechas van antes y
  después de la lista en el DOM: el orden de barrido es el que se ve.
- **Comedor B61:** Clases → (Come, No come) × 3 → › → Clase terminada: 10 paradas.

## Tamaños, texto y contraste

| Elemento | Ahora | Motivo |
| --- | --- | --- |
| Flechas a los lados | ≥ 64 px de ancho y hasta 14 em de alto; en el móvil, ½ del ancho y el alto del perfil | Objetivo grande, sin texto, con nombre «Antes» / «Después» |
| «Terminar» / «No puedo hacerla» | Mismo tamaño, ≥ 64 px de alto (3,4 em), uno al lado del otro | Acta 2.4.2 |
| Flecha «Ahora» | 2,2 em de ancho (≈ 53 px con letra 24) | Acta 2.2 |
| Día en «Elegir día» | 100–160 px en la tableta, 68 px en un móvil de 360 con letra 32 | Caben los cinco sin desplazarse |
| «No puedo hacerla» | `--error` sobre `--error-fondo`: 4,9:1; blanco sobre `--error`: 5,4:1 | 1.4.3 |
| Franja del reloj | `--verde` sobre la esfera: 3,05:1, con borde `--verde-oscuro` | 1.4.11 (objeto gráfico) |

## Falsos positivos (explicados, no ocultados)

- **«Textos entre 12 y 16 px» en «Mi horario» de un día (skill):** son los números del reloj. La
  herramienta lee el tamaño en unidades del SVG (15); en pantalla miden 26 px o más, porque solo
  se ven cuando el reloj es grande. `tests/e2e/ayudas.py` ya mide el texto de un SVG con el
  tamaño con el que se ve.
- **«El orden de tabulación no sigue el orden visual» en el comedor (skill, 1 salto):** la flecha
  › es más alta que las tarjetas y empieza por encima de ellas; está a la derecha de la última
  tarjeta, que es donde se lee después. El recorrido (tarjetas → › → Clase terminada) es el visual.

## Para decidir en el equipo

- El pictograma de «Tareas de hoy» (agenda, 5898) es provisional hasta que lo vea el colegio.
- Con letra 24 o 32 en el móvil se dejan de ver (y se siguen leyendo): la frase «Aún no ha
  llegado» de «Mi horario», el subtítulo «¿Quién come hoy?», el tutor de cada clase y qué clases
  faltan en el comedor, y «Te faltan N pasos» con la tarea en marcha. Es lo que hace falta para
  que quepan el contenido y sus botones sin desplazarse en 360×640.
- La tarea en marcha con el peor perfil en móviles de 360 y 393 px sigue desplazando `<main>` (ya
  estaba en `PENDIENTES` de `test_encuadre.py`; decisión 0007). En el de 412×780 ya cabe y sale
  de la lista.

## Qué se midió y qué no

- **Medido con herramienta:** axe (WCAG 2.0, 2.1 y 2.2 AA), Lighthouse, objetivos y separación,
  letra mínima, orden de foco, sin desplazamiento ni nada fuera de su caja en los 6 tamaños con el
  perfil por defecto (ahora letra 24) y el peor (letra 32, botones 80, alto contraste).
- **Revisado a ojo con las capturas:** los relojes (franja, agujas y números), los días, el
  comedor con letra 32, las flechas en la tableta y en el móvil, la confirmación.
- **No verificable aquí:** VoiceOver y TalkBack reales y un pulsador físico.
- **Pendiente con personas:** volver a probarlo con el alumnado y la profesora.
