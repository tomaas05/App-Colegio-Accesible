"""HU-06-01 · Expresar cómo me siento (Manu). Decisión 0010.

Cuándo se pregunta, qué se guarda y cómo se cuenta a los adultos.

- Al terminar una tarea, «¿Cómo te has sentido?» (B09) y después el «¡Bravo!» de siempre.
- Cuando ya no le queda nada por hacer hoy, «¿Cómo ha ido el día?» (B09 con la fecha), una
  vez: tras la última tarea o, si no llegó a terminarla, al volver a sus pantallas de hoy.
- «No responder» no guarda nada ni avisa a nadie (PA4 y PA5). Del día se recuerda en la
  sesión, solo para no volver a preguntarle hoy.

Los adultos lo ven en el seguimiento de hoy (tutor y profesional) y en el día del familiar,
siempre de sus estudiantes (`estudiantes_de`, en sus vistas).
"""

from dataclasses import dataclass, field

from apps.agenda import servicios as agenda
from apps.agenda.models import Ejecucion, EstadoEjecucion

from .models import Emocion, EmocionDia, EmocionTarea

# Pictogramas de ARASAAC de la interfaz (static/img/pictogramas/listado.csv): «estoy bien»,
# «estoy regular» y «estoy mal».
PICTOGRAMAS = {
    Emocion.BIEN: "img/pictogramas/bien.png",
    Emocion.REGULAR: "img/pictogramas/regular.png",
    Emocion.MAL: "img/pictogramas/mal.png",
}
# Lo que manda el botón «No responder»: no se guarda.
NO_RESPONDER = "ninguna"
# Día en que ha pulsado «No responder» a «¿Cómo ha ido el día?» (AAAA-MM-DD) y tareas
# (ejecuciones) a las que no ha querido responder: no se le vuelve a preguntar.
SESION_DIA_SIN_RESPONDER = "emocion_dia_sin_responder"
SESION_TAREAS_SIN_RESPONDER = "emocion_tareas_sin_responder"
MAX_TAREAS_RECORDADAS = 50

POR_HACER = (EstadoEjecucion.PENDIENTE, EstadoEjecucion.EN_CURSO, EstadoEjecucion.TIEMPO_AGOTADO)


@dataclass(frozen=True)
class Opcion:
    valor: str
    texto: str
    pictograma: str  # ruta dentro de static


def opciones():
    """Las tres caras, en el orden del boceto: Bien, Regular y Mal."""
    return [Opcion(valor, texto, PICTOGRAMAS[valor]) for valor, texto in Emocion.choices]


# ------------------------------------------------------------------ cuándo se pregunta
def es_lectivo(fecha):
    return fecha.weekday() < 5


def dia_acabado(estudiante, ahora_, tareas=None):
    """Hoy ya no le queda nada por hacer: tenía tareas y todas están hechas, vencidas, sin
    poder hacer (sin plan B que elegir) o canceladas. Los fines de semana y los días sin
    tareas no se pregunta."""
    if not es_lectivo(ahora_.date()):
        return False
    if tareas is None:
        tareas = agenda.tareas_del_dia(estudiante, ahora_.date(), ahora_)
    vivas = [t for t in tareas if t.estado != EstadoEjecucion.CANCELADA]
    if not vivas:
        return False
    return not any(t.estado in POR_HACER or t.debe_elegir_plan_b for t in vivas)


def dia_contestado(estudiante, fecha):
    return EmocionDia.objects.filter(estudiante=estudiante, fecha=fecha).exists()


def dia_sin_responder(sesion, fecha):
    """Ha pulsado «No responder» hoy: no se le vuelve a preguntar."""
    return sesion.get(SESION_DIA_SIN_RESPONDER) == fecha.isoformat()


def hay_que_preguntar_el_dia(estudiante, ahora_, sesion):
    fecha = ahora_.date()
    if not es_lectivo(fecha) or dia_sin_responder(sesion, fecha):
        return False
    if dia_contestado(estudiante, fecha):
        return False
    return dia_acabado(estudiante, ahora_)


def tarea_ya_preguntada(ejecucion, sesion):
    """Ya ha contestado o ha pulsado «No responder»: no se le vuelve a preguntar."""
    if ejecucion.pk in sesion.get(SESION_TAREAS_SIN_RESPONDER, []):
        return True
    return EmocionTarea.objects.filter(ejecucion=ejecucion).exists()


# ------------------------------------------------------------------ guardar
def guardar_de_la_tarea(ejecucion, valor, ahora_, sesion=None):
    """PA1 y PA3. Solo una vez por tarea: si ya contestó, no se cambia. Devuelve si la ha
    guardado. Con «No responder» (o cualquier otra cosa) no guarda nada (PA4): solo se
    recuerda en la sesión, para no volver a preguntar."""
    if valor not in Emocion.values:
        if sesion is not None:
            vistas = sesion.get(SESION_TAREAS_SIN_RESPONDER, [])
            sesion[SESION_TAREAS_SIN_RESPONDER] = (vistas + [ejecucion.pk])[-MAX_TAREAS_RECORDADAS:]
        return False
    _, creada = EmocionTarea.objects.get_or_create(
        ejecucion=ejecucion, defaults={"emocion": valor, "registrada_el": ahora_}
    )
    return creada


def guardar_del_dia(estudiante, valor, ahora_, sesion):
    """PA2 y PA3. Una por día. «No responder» solo se recuerda en la sesión (PA4)."""
    fecha = ahora_.date()
    if valor not in Emocion.values:
        sesion[SESION_DIA_SIN_RESPONDER] = fecha.isoformat()
        return False
    _, creada = EmocionDia.objects.get_or_create(
        estudiante=estudiante, fecha=fecha, defaults={"emocion": valor, "registrada_el": ahora_}
    )
    return creada


# ------------------------------------------------------------------ para los adultos
@dataclass(frozen=True)
class Respuesta:
    """Una línea de «Cómo se ha sentido»: el día o una tarea hecha, con su cara o sin
    contestar (en neutro: no responder no es nada malo, PA5)."""

    que: str  # «El día» o el nombre de la actividad
    emocion: str = ""  # valor de Emocion; vacío si no ha contestado

    @property
    def texto(self):
        return Emocion(self.emocion).label if self.emocion else "Sin contestar"

    @property
    def pictograma(self):
        return PICTOGRAMAS[self.emocion] if self.emocion else ""


@dataclass
class ComoSeHaSentido:
    dia: Respuesta | None = None  # None: ese día no se le ha preguntado (aún)
    tareas: list = field(default_factory=list)

    @property
    def hay_algo(self):
        return bool(self.dia or self.tareas)

    @property
    def contestadas(self):
        return [r for r in ([self.dia] if self.dia else []) + self.tareas if r.emocion]


def _emocion_de(ejecucion):
    try:
        return ejecucion.emocion.emocion
    except EmocionTarea.DoesNotExist:
        return ""


def de_un_dia(estudiante, fecha, hoy, tareas_de_hoy=None, ahora_=None):
    """Cómo se ha sentido un día: la del día y la de cada tarea hecha, por orden.

    El día sale «sin contestar» si ya se le podía preguntar: un día lectivo pasado en el que
    hizo algo o, hoy, cuando ya no le queda nada por hacer.
    """
    hechas = list(
        Ejecucion.objects.filter(
            asignacion__estudiante=estudiante, fecha=fecha, estado=EstadoEjecucion.HECHA
        )
        .select_related("asignacion__tarea", "plan_b", "emocion")
        .order_by("fin_real", "asignacion__hora_inicio")
    )
    resultado = ComoSeHaSentido(
        tareas=[Respuesta((e.plan_b or e.asignacion.tarea).nombre, _emocion_de(e)) for e in hechas]
    )
    del_dia = EmocionDia.objects.filter(estudiante=estudiante, fecha=fecha).first()
    if del_dia:
        resultado.dia = Respuesta("El día", del_dia.emocion)
    elif fecha == hoy:
        if dia_acabado(estudiante, ahora_ or agenda.ahora(), tareas_de_hoy):
            resultado.dia = Respuesta("El día")
    elif fecha < hoy and es_lectivo(fecha) and hechas:
        resultado.dia = Respuesta("El día")
    return resultado


def texto_sin_respuestas(fecha, hoy):
    """Lo que ve el familiar un día en el que no hay nada que contar."""
    if not es_lectivo(fecha):
        return "Los sábados y los domingos no se le pregunta."
    if fecha > hoy:
        return "Este día todavía no ha llegado."
    if fecha == hoy:
        return "Todavía no ha dicho cómo se siente hoy."
    return "Ese día no dijo cómo se sentía."
