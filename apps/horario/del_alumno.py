"""«Mi horario» que rellena el propio alumno (sesión con la profesora del 03/12, decisión 0009).

Dueño: Javi (horario). Lo usan las vistas del alumno (poner, cambiar y quitar) y la del tutor
(seguimiento), así que todas ven lo mismo.

Reglas (decisión 0009):

- La jornada va de JORNADA_INICIO a JORNADA_FIN (9:30 a 14:30). Nada se sale de ahí.
- Las tareas que le ha puesto un adulto mandan: el alumno no puede poner nada encima. Si un
  adulto pone una tarea después, encima de una actividad, la actividad se ve partida alrededor
  de la tarea (no se borra: si la tarea se cancela, vuelve a verse entera).
- Lo que queda libre son los huecos. Al tocar uno, la actividad empieza donde empieza el hueco
  y solo se ofrecen las duraciones que caben: de media hora en media hora y, si sobra un trozo
  que no llega a la media hora, «Hasta las HH:MM».
- Los huecos de menos de HUECO_MINIMO no se ofrecen: no da tiempo a nada.
"""

from dataclasses import dataclass
from datetime import time

from django.db import transaction

from apps.tareas import planificacion
from apps.usuarios.models import Estudiante

from .models import JORNADA_FIN, JORNADA_INICIO, ActividadDelDia
from .servicios import ErrorDeHorario

HUECO_MINIMO = 15  # minutos
PASO = 30  # minutos: las duraciones van de media hora en media hora


def minutos(hora):
    return hora.hour * 60 + hora.minute


def hora(minutos_del_dia):
    return time(minutos_del_dia // 60, minutos_del_dia % 60)


INICIO = minutos(JORNADA_INICIO)
FIN = minutos(JORNADA_FIN)


def texto_duracion(total):
    """30 → «30 minutos», 60 → «1 hora», 90 → «1 hora y media», 150 → «2 horas y media»."""
    horas, resto = divmod(total, 60)
    if horas == 0:
        return f"{resto} minutos" if resto != 1 else "1 minuto"
    texto = "1 hora" if horas == 1 else f"{horas} horas"
    if resto == 0:
        return texto
    if resto == 30:
        return f"{texto} y media"
    return f"{texto} y {resto} minutos"


# --- Lo que ya hay ese día ---


def tareas_en_la_jornada(estudiante, fecha):
    """Las tareas de ese día (sin las canceladas) que caen, aunque sea en parte, en la jornada."""
    return [
        o
        for o in planificacion.ocurrencias_del_dia(estudiante, fecha, con_canceladas=False)
        if minutos(o.hora_inicio) < FIN and minutos(o.hora_fin) > INICIO
    ]


def actividades(estudiante, fecha):
    return list(
        ActividadDelDia.objects.filter(estudiante=estudiante, fecha=fecha).select_related(
            "asignatura"
        )
    )


def _recortar(inicio, fin):
    return max(inicio, INICIO), min(fin, FIN)


def _restar(trozos, inicio, fin):
    """Quita [inicio, fin) de una lista de trozos [(a, b)]."""
    resultado = []
    for a, b in trozos:
        if fin <= a or inicio >= b:
            resultado.append((a, b))
            continue
        if a < inicio:
            resultado.append((a, inicio))
        if fin < b:
            resultado.append((fin, b))
    return resultado


def ocupado(estudiante, fecha, *, sin=None):
    """[(inicio, fin, qué)] en minutos: sus actividades (salvo `sin`) y las tareas."""
    lista = [
        (*_recortar(minutos(o.hora_inicio), minutos(o.hora_fin)), o)
        for o in tareas_en_la_jornada(estudiante, fecha)
    ]
    lista += [
        (minutos(a.hora_inicio), minutos(a.hora_fin), a)
        for a in actividades(estudiante, fecha)
        if sin is None or a.pk != sin.pk
    ]
    return sorted(lista, key=lambda x: (x[0], x[1]))


def libres(ocupados):
    """Los trozos libres de la jornada [(inicio, fin)] en minutos, de HUECO_MINIMO o más."""
    trozos = [(INICIO, FIN)]
    for inicio, fin, _ in ocupados:
        trozos = _restar(trozos, inicio, fin)
    return [(a, b) for a, b in trozos if b - a >= HUECO_MINIMO]


def choque(estudiante, fecha, inicio, fin, *, sin=None):
    """Con qué choca [inicio, fin) (una actividad o una tarea), o None si está libre."""
    a, b = minutos(inicio), minutos(fin)
    return next((que for i, f, que in ocupado(estudiante, fecha, sin=sin) if i < b and f > a), None)


def nombre_de(cosa):
    """El nombre de lo que ocupa un hueco: la actividad o la tarea."""
    if isinstance(cosa, ActividadDelDia):
        return cosa.asignatura.nombre
    return cosa.asignacion.tarea.nombre


# --- Duraciones que caben ---


@dataclass(frozen=True)
class Duracion:
    minutos: int
    fin: time
    texto: str  # «1 hora», «Hasta las 11:00»
    detalle: str  # «De 9:30 a 10:30» o «15 minutos»
    medias_horas: int  # cuántos trocitos de media hora se dibujan (al menos 1)

    @property
    def trozos(self):
        """Para dibujar un cuadradito por media hora (como mucho 10: toda la jornada)."""
        return range(min(self.medias_horas, 10))


def hasta_donde(estudiante, fecha, inicio, *, sin=None):
    """Hasta qué minuto se puede alargar algo que empieza en `inicio` sin chocar con nada."""
    a = minutos(inicio)
    siguientes = [i for i, f, _ in ocupado(estudiante, fecha, sin=sin) if f > a]
    if any(i <= a for i in siguientes):
        return a  # `inicio` ya está ocupado
    return min([FIN, *siguientes])


def duraciones(estudiante, fecha, inicio, *, sin=None):
    """Las duraciones que caben desde `inicio` (decisión 0009): 30 min, 1 h, 1 h y media…

    Nunca una que se salga de la jornada o se monte sobre otra cosa. Si lo que queda hasta la
    siguiente no es justo media hora, una última opción «Hasta las HH:MM».
    """
    a = minutos(inicio)
    if a < INICIO or a >= FIN:
        return []
    limite = hasta_donde(estudiante, fecha, inicio, sin=sin)
    total = limite - a
    if total <= 0:
        return []
    opciones = [
        Duracion(
            m, hora(a + m), texto_duracion(m), f"De {inicio:%H:%M} a {hora(a + m):%H:%M}", m // PASO
        )
        for m in range(PASO, total + 1, PASO)
    ]
    if total % PASO:
        fin = hora(limite)
        opciones.append(
            Duracion(
                total,
                fin,
                f"Hasta las {fin:%H:%M}",
                texto_duracion(total),
                max(1, -(-total // PASO)),
            )
        )
    return opciones


def duracion_de(estudiante, fecha, inicio, total, *, sin=None):
    """La opción de `total` minutos si cabe; si no, ErrorDeHorario con el porqué."""
    for d in duraciones(estudiante, fecha, inicio, sin=sin):
        if d.minutos == total:
            return d
    fin = minutos(inicio) + total
    if fin > FIN:
        raise ErrorDeHorario(f"No cabe: el colegio acaba a las {JORNADA_FIN:%H:%M}.")
    otra = choque(estudiante, fecha, inicio, hora(min(fin, FIN)), sin=sin)
    if otra is not None:
        raise ErrorDeHorario(f"No cabe: se montaría sobre «{nombre_de(otra)}».")
    raise ErrorDeHorario("Ese tiempo no se puede elegir.")


# --- Poner, cambiar y quitar ---


def _bloquear(estudiante):
    """Uno cada vez por alumno: dos toques seguidos (o dos pestañas) no pueden solaparse."""
    Estudiante.objects.select_for_update().filter(pk=estudiante.pk).first()


def hueco_que_empieza(estudiante, fecha, inicio):
    """El hueco libre que empieza justo en `inicio`, o None."""
    a = minutos(inicio)
    return next(((i, f) for i, f in libres(ocupado(estudiante, fecha)) if i == a), None)


def poner(estudiante, fecha, asignatura, inicio, total):
    """Pone la actividad en el hueco que empieza en `inicio`, durante `total` minutos."""
    with transaction.atomic():
        _bloquear(estudiante)
        if hueco_que_empieza(estudiante, fecha, inicio) is None:
            raise ErrorDeHorario("Ese hueco ya no está libre.")
        duracion = duracion_de(estudiante, fecha, inicio, total)
        return ActividadDelDia.objects.create(
            estudiante=estudiante,
            fecha=fecha,
            asignatura=asignatura,
            hora_inicio=inicio,
            hora_fin=duracion.fin,
        )


def cambiar_tiempo(actividad, total):
    """Otra duración para la actividad, desde la misma hora de empezar."""
    with transaction.atomic():
        _bloquear(actividad.estudiante)
        duracion = duracion_de(
            actividad.estudiante, actividad.fecha, actividad.hora_inicio, total, sin=actividad
        )
        actividad.hora_fin = duracion.fin
        actividad.save(update_fields=["hora_fin"])
        return actividad


def cambiar_actividad(actividad, asignatura):
    """Otra actividad a las mismas horas."""
    actividad.asignatura = asignatura
    actividad.save(update_fields=["asignatura"])
    return actividad


def quitar(actividad):
    nombre = actividad.asignatura.nombre
    actividad.delete()
    return nombre


# --- Cómo se ve el día ---


@dataclass
class Bloque:
    """Un trozo del día en «Mi horario»: una actividad suya, una tarea o un hueco libre."""

    tipo: str  # "actividad", "tarea" o "hueco"
    inicio: time
    fin: time
    actividad: ActividadDelDia | None = None
    ocurrencia: object = None  # planificacion.Ocurrencia de la tarea
    partida: bool = False  # una tarea ha partido la actividad en trozos
    momento: str = ""  # hoy: «pasada», «ahora» o «despues»

    @property
    def clave(self):
        return f"{self.tipo}-{self.inicio:%H%M}"

    @property
    def nombre(self):
        if self.actividad:
            return self.actividad.asignatura.nombre
        if self.ocurrencia:
            return self.ocurrencia.asignacion.tarea.nombre
        return "Libre"

    @property
    def imagen(self):
        if self.actividad:
            return self.actividad.asignatura.imagen
        if self.ocurrencia:
            return self.ocurrencia.asignacion.tarea.imagen
        return None

    @property
    def minutos(self):
        return minutos(self.fin) - minutos(self.inicio)

    @property
    def texto_horas(self):
        return f"De {self.inicio:%H:%M} a {self.fin:%H:%M}"


def _momento(bloque, ahora_minutos):
    if minutos(bloque.fin) <= ahora_minutos:
        return "pasada"
    if minutos(bloque.inicio) <= ahora_minutos:
        return "ahora"
    return "despues"


def bloques_del_dia(estudiante, fecha, *, con_huecos=True, hora_actual=None):
    """El día de 9:30 a 14:30 en orden: actividades (partidas si hace falta), tareas y huecos."""
    tareas = tareas_en_la_jornada(estudiante, fecha)
    bloques = [Bloque("tarea", o.hora_inicio, o.hora_fin, ocurrencia=o) for o in tareas]
    tramos_tareas = [_recortar(minutos(o.hora_inicio), minutos(o.hora_fin)) for o in tareas]
    suyas = actividades(estudiante, fecha)
    for actividad in suyas:
        trozos = [(minutos(actividad.hora_inicio), minutos(actividad.hora_fin))]
        for inicio, fin in tramos_tareas:
            trozos = _restar(trozos, inicio, fin)
        partida = len(trozos) != 1 or trozos[0] != (
            minutos(actividad.hora_inicio),
            minutos(actividad.hora_fin),
        )
        bloques += [
            Bloque("actividad", hora(a), hora(b), actividad=actividad, partida=partida)
            for a, b in trozos
        ]
    if con_huecos:
        ocupados = [(*t, None) for t in tramos_tareas] + [
            (minutos(a.hora_inicio), minutos(a.hora_fin), a) for a in suyas
        ]
        bloques += [Bloque("hueco", hora(a), hora(b)) for a, b in libres(ocupados)]
    bloques.sort(key=lambda b: (b.inicio, b.fin))
    if hora_actual is not None:
        ahora_minutos = minutos(hora_actual)
        for bloque in bloques:
            bloque.momento = _momento(bloque, ahora_minutos)
    return bloques


@dataclass(frozen=True)
class Resumen:
    """Para el tutor (seguimiento): cuántas actividades ha puesto y cuánto queda libre."""

    actividades: int
    minutos_libres: int

    @property
    def texto(self):
        if not self.actividades:
            return "Aún no ha puesto nada en su horario."
        puestas = "1 actividad" if self.actividades == 1 else f"{self.actividades} actividades"
        if not self.minutos_libres:
            return f"{puestas}. Horario completo."
        return f"{puestas}. Libre: {texto_duracion(self.minutos_libres)}."


def resumen(estudiante, fecha):
    bloques = bloques_del_dia(estudiante, fecha)
    return Resumen(
        actividades=len({b.actividad.pk for b in bloques if b.actividad}),
        minutos_libres=sum(b.minutos for b in bloques if b.tipo == "hueco"),
    )
