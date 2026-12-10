"""Reunión del 10/12 · El color favorito del estudiante (bloque 5).

Cada color sale de un tono (hue) y una saturación. A partir de ahí se calculan los colores de
toda la app (los mismos tokens que cambia una paleta en `static/css/tokens.css`) para el tema
claro y el oscuro. Si un color no llega al contraste que pide WCAG 2.2 AA, se oscurece (o se
aclara, en el oscuro) sin cambiar el tono hasta que llega. Así el alumno ve «su» azul y el texto
se sigue leyendo.

Los colores no se calculan en cada visita: `python manage.py generar_colores` escribe el CSS
entre las marcas COLORES:INICIO y COLORES:FIN de tokens.css, y una prueba
(tests/test_correcciones_10_12.py) comprueba que lo escrito es lo que sale de aquí y que todos
los contrastes cumplen.

Contrastes que se buscan (sobre --blanco, --menta y --menta-hover, que son los fondos):
  --petroleo (títulos y fondo del botón principal)  ≥ 7:1
  --verde-oscuro, --gris (texto)                     ≥ 4,5:1
  --verde (solo bordes y adornos, 1.4.11)            ≥ 3:1 sobre --blanco
"""

import colorsys
import re
from dataclasses import dataclass
from pathlib import Path

# El color de siempre (verde azulado, paleta «estandar») y «suave» y «alto contraste» están
# escritos a mano en tokens.css; estos son los colores nuevos. (clave, nombre, tono, saturación)
COLORES = [
    ("azul", "Azul", 212, 75),
    ("morado", "Morado", 270, 45),
    ("rosa", "Rosa", 330, 60),
    ("rojo", "Rojo", 355, 65),
    ("naranja", "Naranja", 25, 85),
    ("marron", "Marrón", 25, 40),
    ("gris", "Gris", 200, 10),
]

TEXTO_MINIMO = 4.5
TITULO_MINIMO = 7.0
ADORNO_MINIMO = 3.0

MARCA_INICIO = "/* COLORES:INICIO"
MARCA_FIN = "/* COLORES:FIN */"
TOKENS = Path(__file__).resolve().parents[2] / "static" / "css" / "tokens.css"


def hsl(tono, saturacion, luz):
    """#rrggbb de un color HSL (tono en grados; saturación y luz de 0 a 100)."""
    r, g, b = colorsys.hls_to_rgb(tono / 360, max(0, min(luz, 100)) / 100, saturacion / 100)
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def luminancia(color):
    canales = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lineal = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * lineal[0] + 0.7152 * lineal[1] + 0.0722 * lineal[2]


def contraste(a, b):
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _ajustar(tono, saturacion, luz, paso, *, contra, minimo):
    """Mueve la luz (sin tocar el tono) hasta que el color llega al contraste con todos los
    fondos de `contra`."""
    while 0 <= luz <= 100:
        color = hsl(tono, saturacion, luz)
        if all(contraste(color, fondo) >= minimo for fondo in contra):
            return color
        luz += paso
    raise ValueError(f"El tono {tono} no llega a {minimo}:1")


@dataclass(frozen=True)
class Paleta:
    clave: str
    nombre: str
    claro: dict
    oscuro: dict


def paleta(clave, nombre, tono, saturacion):
    """Los tokens de un color para el tema claro y el oscuro."""
    # Tema claro: fondos muy claros del mismo tono y el color, oscurecido hasta que se lee.
    blanco = "#ffffff"
    menta = hsl(tono, min(saturacion, 55), 94)
    menta_hover = hsl(tono, min(saturacion, 50), 90)
    fondos = (blanco, menta, menta_hover)
    claro = {
        "--petroleo": _ajustar(tono, saturacion, 30, -1, contra=fondos, minimo=TITULO_MINIMO),
        "--verde-oscuro": _ajustar(tono, saturacion, 40, -1, contra=fondos, minimo=TEXTO_MINIMO),
        "--verde": _ajustar(tono, saturacion, 50, -1, contra=(blanco,), minimo=ADORNO_MINIMO),
        "--menta": menta,
        "--menta-hover": menta_hover,
        "--gris": _ajustar(tono, min(saturacion, 12), 42, -1, contra=fondos, minimo=TEXTO_MINIMO),
    }
    # Tema oscuro: fondos oscuros del mismo tono y el color, aclarado hasta que se lee.
    negro = hsl(tono, min(saturacion, 35), 9)
    menta = hsl(tono, min(saturacion, 30), 16)
    menta_hover = hsl(tono, min(saturacion, 30), 21)
    fondos = (negro, menta, menta_hover)
    oscuro = {
        "--petroleo": _ajustar(
            tono, min(saturacion, 60), 84, 1, contra=fondos, minimo=TITULO_MINIMO
        ),
        "--verde-oscuro": _ajustar(
            tono, min(saturacion, 55), 70, 1, contra=fondos, minimo=TEXTO_MINIMO
        ),
        "--verde": _ajustar(
            tono, min(saturacion, 50), 52, 1, contra=(negro,), minimo=ADORNO_MINIMO
        ),
        "--menta": menta,
        "--menta-hover": menta_hover,
        "--gris": _ajustar(tono, min(saturacion, 15), 76, 1, contra=fondos, minimo=TEXTO_MINIMO),
        "--blanco": negro,
    }
    return Paleta(clave, nombre, claro, oscuro)


def paletas():
    return [paleta(*color) for color in COLORES]


def _bloque(selector, tokens):
    lineas = "".join(f"  {nombre}: {valor};\n" for nombre, valor in tokens.items())
    return f"{selector} {{\n{lineas}}}\n"


def css():
    """El CSS de todos los colores, tal como va entre las marcas de tokens.css."""
    partes = [
        f"{MARCA_INICIO} · lo escribe «python manage.py generar_colores» desde\n"
        "   apps/perfil/colores.py (reunión del 10/12). No lo cambies a mano: cambia allí el tono\n"
        "   y vuelve a generarlo. Cada color tiene su tema claro y su tema oscuro. */\n"
    ]
    for p in paletas():
        partes.append(f"/* {p.nombre} */\n")
        partes.append(_bloque(f'[data-paleta="{p.clave}"]:not([data-tema="oscuro"])', p.claro))
        partes.append(_bloque(f'[data-tema="oscuro"][data-paleta="{p.clave}"]', p.oscuro))
    partes.append(MARCA_FIN)
    return "".join(partes)


PATRON_BLOQUE = re.compile(re.escape(MARCA_INICIO) + r".*?" + re.escape(MARCA_FIN), re.S)


def bloque_en_tokens(texto):
    """Lo que hay ahora entre las marcas de tokens.css (o None si no están)."""
    encontrado = PATRON_BLOQUE.search(texto)
    return encontrado.group(0) if encontrado else None


def escribir_en_tokens(ruta=TOKENS):
    texto = ruta.read_text(encoding="utf-8")
    if bloque_en_tokens(texto) is None:
        raise ValueError(f"Faltan las marcas {MARCA_INICIO} y {MARCA_FIN} en {ruta}")
    ruta.write_text(PATRON_BLOQUE.sub(lambda _: css(), texto), encoding="utf-8")
