"""{% reloj inicio fin %}: reloj de agujas con la franja de una clase resaltada.

Sesión con el colegio: en el colegio trabajan mucho con el reloj de agujas, así que en «Mi
horario» cada asignatura lleva debajo un reloj grande con su franja resaltada (como un
sector del círculo), en lugar de «De 9:00 a 10:00» escrito encima. Las agujas marcan la hora
de empezar. El dibujo es decorativo: la hora escrita sigue en la tarjeta para el lector de
pantalla. La geometría se calcula aquí y el SVG está en horario/_reloj.html (sin HTML en
Python, docs/contribuir.md).
"""

import math

from django import template

register = template.Library()

CENTRO = 50
RADIO_ESFERA = 46
RADIO_FRANJA = 44
RADIO_NUMEROS = 32
AGUJA_HORAS = 15
AGUJA_MINUTOS = 22  # sin llegar a los números, para que no los tape


def _angulo(hora, minuto):
    """Grados en el sentido de las agujas desde las 12 (una vuelta son 12 horas)."""
    return ((hora % 12) * 60 + minuto) / 720 * 360


def _punto(grados, radio):
    rad = math.radians(grados)
    return (
        round(CENTRO + radio * math.sin(rad), 2),
        round(CENTRO - radio * math.cos(rad), 2),
    )


def franja(inicio, fin):
    """El sector del círculo entre dos horas: el «d» de un <path> SVG."""
    a = _angulo(inicio.hour, inicio.minute)
    b = _angulo(fin.hour, fin.minute)
    barrido = (b - a) % 360
    if barrido == 0:  # 12 horas o más: el círculo entero (no pasa en un horario escolar)
        barrido = 359.99
    x1, y1 = _punto(a, RADIO_FRANJA)
    x2, y2 = _punto(a + barrido, RADIO_FRANJA)
    grande = 1 if barrido > 180 else 0
    r = RADIO_FRANJA
    return f"M{CENTRO} {CENTRO} L{x1} {y1} A{r} {r} 0 {grande} 1 {x2} {y2} Z"


@register.inclusion_tag("horario/_reloj.html")
def reloj(inicio, fin):
    # Solo 12, 3, 6 y 9, grandes: con los 12 números no se leían en un reloj pequeño.
    numeros = [
        {"n": n, "x": _punto(n * 30, RADIO_NUMEROS)[0], "y": _punto(n * 30, RADIO_NUMEROS)[1]}
        for n in (12, 3, 6, 9)
    ]
    marcas = []
    for n in range(12):
        grande = n % 3 == 0  # las de 12, 3, 6 y 9, más largas
        x1, y1 = _punto(n * 30, RADIO_ESFERA - 1)
        x2, y2 = _punto(n * 30, RADIO_ESFERA - (6 if grande else 4))
        marcas.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2, "grande": grande})
    horas = _punto(_angulo(inicio.hour, inicio.minute), AGUJA_HORAS)
    minutos = _punto(inicio.minute * 6, AGUJA_MINUTOS)
    return {
        "franja": franja(inicio, fin),
        "numeros": numeros,
        "marcas": marcas,
        "horas": {"x": horas[0], "y": horas[1]},
        "minutos": {"x": minutos[0], "y": minutos[1]},
        "centro": CENTRO,
        "radio": RADIO_ESFERA,
    }
