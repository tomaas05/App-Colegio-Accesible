"""HU-07-05 · Recibir un aviso de un cambio en mi agenda. Dueño: Tomás.

Los textos de los avisos que recibe el estudiante cuando un adulto le cambia o le cancela
una tarea (HU-03-04, HU-03-05) o le dice que hoy no se puede hacer (HU-07-04). Las vistas del
adulto (apps/tareas/views.py) los crean con `avisar()`; el estudiante los ve como una
ventana en cualquier pantalla (agenda.views.aviso_cambio_ventana) y en «Tareas de hoy».

Pruebas de aceptación de HU-07-05:

- PA2: dice qué cambia y qué va a hacer en su lugar (las horas nuevas; lo que tiene
  después, o que ese rato lo tiene libre; elegir otra cosa del plan B).
- PA3: una sola frase (y el pictograma de la tarea, que pone la plantilla).

Frases cortas y en presente, sin «se ha …» encadenados: las lee un alumno que puede tener
dificultades de lectura (RNF2.3.3).
"""

from apps.tareas import planificacion


def cambio_un_dia(tarea, fecha, inicio, fin):
    """«Regar las plantas» cambia el jueves 19 de noviembre: será de 13:00 a 13:30."""
    return (
        f"«{tarea.nombre}» cambia el {planificacion.fecha_en_texto(fecha)}: "
        f"será {planificacion.horas_en_texto(inicio, fin)}."
    )


def cambio_serie(tarea, inicio, fin, dias):
    """«Regar las plantas» cambia: ahora es de 12:45 a 13:15, todos los días."""
    return (
        f"«{tarea.nombre}» cambia: ahora es {planificacion.horas_en_texto(inicio, fin)}, "
        f"{planificacion.dias_en_texto(dias)}."
    )


def _lo_que_tiene_despues(estudiante, fecha, desde, excluir):
    """La primera tarea de ese día que empieza a partir de `desde` (sin la cancelada)."""
    for o in planificacion.ocurrencias_del_dia(estudiante, fecha, con_canceladas=False):
        if o.asignacion.pk != excluir.pk and o.hora_inicio >= desde:
            return o
    return None


def cancelada_un_dia(estudiante, asignacion, fecha, inicio):
    """Una sola frase: qué se cancela y qué tiene en su lugar.

    «Música» del lunes 14 de diciembre se cancela: después tienes «Recreo» a las 11:00.
    «Música» del lunes 14 de diciembre se cancela: ese rato lo tienes libre.

    `inicio` es la hora a la que empezaba ese día (antes de cancelarla).
    """
    nombre = asignacion.tarea.nombre
    cuando = planificacion.fecha_en_texto(fecha)
    despues = _lo_que_tiene_despues(estudiante, fecha, inicio, asignacion)
    if despues is None:
        return f"«{nombre}» del {cuando} se cancela: ese rato lo tienes libre."
    return (
        f"«{nombre}» del {cuando} se cancela: después tienes "
        f"«{despues.asignacion.tarea.nombre}» a las {despues.hora_inicio:%H:%M}."
    )


def cancelada_serie(tarea):
    """«Regar las plantas» se cancela: ya no la tienes que hacer."""
    return f"«{tarea.nombre}» se cancela: ya no la tienes que hacer."


def no_se_puede(tarea, motivo, *, con_plan_b):
    """HU-07-04. «Hoy no se puede hacer «Regar las plantas» (llueve): elige otra cosa.»

    Sin plan B no hay nada que elegir: solo el motivo.
    """
    motivo = motivo.strip().rstrip(".")
    if con_plan_b:
        return f"Hoy no se puede hacer «{tarea.nombre}» ({_minuscula(motivo)}): elige otra cosa."
    return f"Hoy no se puede hacer «{tarea.nombre}»: {_minuscula(motivo)}."


def _minuscula(texto):
    """El motivo va dentro de la frase: «Llueve» → «llueve» (no toca siglas como «AMPA»)."""
    if len(texto) > 1 and texto[0].isupper() and not texto[1].isupper():
        return texto[0].lower() + texto[1:]
    return texto
