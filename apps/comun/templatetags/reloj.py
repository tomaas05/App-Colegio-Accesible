"""Reloj de agujas con la franja resaltada (visita al colegio, decisión 0008).

En el colegio trabajan la hora con el reloj de agujas: «De 10:00 a 11:00» se dibuja como una
esfera con el trozo de 10 a 11 coloreado y las agujas en la hora de empezar. El dibujo se
calcula aquí (solo números) y lo pinta templates/_reloj.html: sin HTML en Python.
El tutor elige en el perfil si se ve el reloj, la hora en números, los dos o nada
(Perfil.muestra_hora), y el reloj se puede tocar para verlo en grande (static/js/reloj.js).

    {% load reloj %}{% reloj casilla.franja.hora_inicio casilla.franja.hora_fin %}
"""

import math
from datetime import time

from django import template

register = template.Library()

CENTRO = 50
RADIO = 46  # la esfera
RADIO_FRANJA = 42  # el trozo coloreado, dentro del borde
MINUTOS_ESFERA = 12 * 60


def _minutos(hora):
    return hora.hour * 60 + hora.minute


def _punto(angulo_grados, radio):
    """Punto de la esfera: 0 grados son las 12 y se gira en el sentido de las agujas."""
    angulo = math.radians(angulo_grados - 90)
    return round(CENTRO + radio * math.cos(angulo), 2), round(CENTRO + radio * math.sin(angulo), 2)


def _angulo(minutos):
    return (minutos % MINUTOS_ESFERA) / MINUTOS_ESFERA * 360


def franja(inicio, fin):
    """Trazado SVG del trozo de esfera entre dos horas (en una esfera de 12 horas).

    Si dura 12 horas o más, la esfera entera. Si no dura nada, ningún trozo.
    """
    duracion = (_minutos(fin) - _minutos(inicio)) % (24 * 60)
    if duracion == 0:
        return ""
    if duracion >= MINUTOS_ESFERA:
        r = RADIO_FRANJA
        return f"M {CENTRO} {CENTRO - r} A {r} {r} 0 1 1 {CENTRO - 0.01} {CENTRO - r} Z"
    a0 = _angulo(_minutos(inicio))
    barrido = duracion / MINUTOS_ESFERA * 360
    x0, y0 = _punto(a0, RADIO_FRANJA)
    x1, y1 = _punto(a0 + barrido, RADIO_FRANJA)
    grande = 1 if barrido > 180 else 0
    return (
        f"M {CENTRO} {CENTRO} L {x0} {y0} A {RADIO_FRANJA} {RADIO_FRANJA} 0 {grande} 1 {x1} {y1} Z"
    )


def agujas(hora):
    """Puntas de la aguja de las horas y de los minutos para una hora."""
    minutos = _minutos(hora)
    horaria = _punto(_angulo(minutos), 24)
    minutero = _punto(hora.minute / 60 * 360, 34)
    return horaria, minutero


# Cómo se ve la hora (Perfil.muestra_hora). Los adultos, sin perfil, ven las dos cosas.
CON_RELOJ = ("reloj", "ambos")
CON_NUMEROS = ("numero", "ambos")


@register.inclusion_tag("_reloj.html", takes_context=True)
def reloj(context, inicio, fin, clase="", modo="", ampliable=True, titulo=""):
    """La hora de una franja como la quiere ver el estudiante: reloj, números, los dos o nada.

    modo: si se da, manda sobre el del perfil (vistas previas). ampliable: si el reloj se
    puede tocar para verlo en grande (no dentro de un enlace, como la tarjeta de una tarea).
    titulo: el nombre de la clase o la tarea, para la ventana del reloj grande.
    """
    if not modo:
        perfil = context.get("perfil_activo")
        modo = getattr(perfil, "muestra_hora", "") or "ambos"
    return _datos(inicio, fin, clase, modo, ampliable, titulo)


@register.inclusion_tag("_reloj.html")
def reloj_muestra(modo):
    """Muestra de un modo (perfil del tutor y «Mi pantalla»): una clase de 10:00 a 11:00."""
    return _datos(time(10), time(11), "", modo, False, "")


def _datos(inicio, fin, clase, modo, ampliable, titulo):
    """Esfera con la franja de inicio a fin, las agujas en el inicio y el texto al lado."""
    marcas = []
    for hora in range(12):
        larga = hora % 3 == 0
        x0, y0 = _punto(hora * 30, RADIO - 2)
        x1, y1 = _punto(hora * 30, RADIO - (7 if larga else 5))
        marcas.append({"x0": x0, "y0": y0, "x1": x1, "y1": y1, "larga": larga})
    numeros = []
    for numero in (12, 3, 6, 9):
        # Números grandes (26 unidades), un poco hacia dentro para no pisar las marcas.
        x, y = _punto(numero % 12 * 30, RADIO - 20)
        numeros.append({"texto": numero, "x": x, "y": y})
    horaria, minutero = agujas(inicio)
    return {
        "inicio": inicio,
        "fin": fin,
        "franja": franja(inicio, fin),
        "marcas": marcas,
        "numeros": numeros,
        "horaria": {"x": horaria[0], "y": horaria[1]},
        "minutero": {"x": minutero[0], "y": minutero[1]},
        "centro": CENTRO,
        "radio": RADIO,
        "clase": clase,
        "modo": modo,
        "con_reloj": modo in CON_RELOJ,
        "con_numeros": modo in CON_NUMEROS,
        "ampliable": bool(ampliable) and modo in CON_RELOJ,
        "titulo": titulo,
    }
