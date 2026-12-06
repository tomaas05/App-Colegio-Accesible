"""HU-05-07. Crear una visita guiada con sus aulas y embajadores (AGENDA-291). Dueño: Javi.

El administrador crea las aulas que se enseñan en las visitas, con su nombre y su
descripción (RF5.4.3 y RF5.4.4), y cada visita con su fecha, sus horas, sus aulas y uno o
más estudiantes embajadores (RF5.4.1 y RF5.4.2).

- PA1: se crea una visita con fecha y hora de inicio (y de fin: ver VisitaGuiada).
- PA2: se crea un aula con nombre y descripción, y se modifica (crear_aula, cambiar_aula).
- PA3: una visita sin aulas no se guarda.
- PA4: cada embajador tiene la tarea «Visita guiada» en su agenda ese día, a esas horas (es
  una Asignacion normal, de un día, como la reprografía).
- PA5: una visita sin embajador se guarda y sale como «pendiente de asignar».

Como al asignar cualquier tarea (HU-03-03), no se guarda si un embajador ya tiene otra
tarea a esa hora ese día (planificacion.choque_en_fecha, de Úrsula). Al cambiar la visita,
lo que un embajador ya ha empezado no se pierde: no se le puede quitar ni cambiar la fecha
o las horas (como en la reprografía, RF5.1.5).

API para la pantalla del embajador (HU-05-08, Tomás)
----------------------------------------------------
- `visita_de(asignacion)`: la VisitaGuiada de esa asignación (o de su id), o None si la
  asignación no es la de un embajador. Para saber, desde la tarea de la agenda, qué visita
  le toca guiar.
- `aulas_de(visita)`: las aulas de la visita en el orden del recorrido (AulaVisita.orden y,
  a igualdad, el nombre). Cada una con `nombre` y `descripcion`.

La tarea del catálogo es `servicios.tarea_de(TipoTareaCentro.VISITA, ...)`: «Visita guiada»,
sin pasos fijos (las aulas de cada visita hacen de pasos).
"""

from dataclasses import dataclass
from datetime import date, time

from django.db import IntegrityError, transaction
from django.db.models import F, Max, Prefetch

from apps.agenda import servicios as agenda
from apps.agenda.models import Ejecucion
from apps.tareas import planificacion
from apps.tareas.models import Asignacion, ExcepcionAsignacion
from apps.usuarios.vinculos import estudiantes_de

from . import servicios
from .models import AulaVisita, EmbajadorVisita, TipoTareaCentro, VisitaGuiada
from .reprografia import _sin_tocar, como_queda
from .servicios import (
    DIAS_LECTIVOS,
    OTRO_A_LA_VEZ,
    ErrorDeCentro,
    _bloquear,
    _comprobar_horas,
    _nombre,
    tarea_de,
    texto_fecha,
)

# --- Aulas de visita (PA2) --------------------------------------------------------------


def _orden_al_final():
    ultimo = AulaVisita.objects.aggregate(m=Max("orden"))["m"]
    return (ultimo or 0) + 1


def _hacer_sitio(orden, aula=None):
    """Si otra aula ya tiene ese puesto, ella y las de después bajan un puesto: la nueva (o
    la modificada) se mete ahí en el recorrido."""
    otras = AulaVisita.objects.filter(orden__gte=orden)
    if aula is not None:
        otras = otras.exclude(pk=aula.pk)
    if otras.filter(orden=orden).exists():
        otras.update(orden=F("orden") + 1)


def _repetida(nombre):
    return ErrorDeCentro(f"No se ha guardado: ya hay un aula que se llama «{nombre}».")


def _datos_del_aula(nombre, descripcion, aula=None):
    nombre, descripcion = (nombre or "").strip(), (descripcion or "").strip()
    if not nombre:
        raise ErrorDeCentro("No se ha guardado: escribe el nombre del aula.")
    if not descripcion:
        raise ErrorDeCentro("No se ha guardado: escribe la descripción del aula.")
    otras = AulaVisita.objects.filter(nombre__iexact=nombre)
    if aula is not None:
        otras = otras.exclude(pk=aula.pk)
    if otras.exists():
        raise _repetida(nombre)
    return nombre, descripcion


def crear_aula(nombre, descripcion, orden=None):
    """PA2: crea un aula de visita. Sin orden, va la última del recorrido; con él, se mete
    en ese puesto."""
    nombre, descripcion = _datos_del_aula(nombre, descripcion)
    try:
        with transaction.atomic():
            if orden is not None:
                _hacer_sitio(orden)
            return AulaVisita.objects.create(
                nombre=nombre,
                descripcion=descripcion,
                orden=orden if orden is not None else _orden_al_final(),
            )
    except IntegrityError as error:  # otra con el mismo nombre, creada a la vez
        raise _repetida(nombre) from error


def cambiar_aula(aula, nombre, descripcion, orden=None):
    """PA2: modifica el nombre, la descripción o el orden de un aula. Sin orden, se queda
    donde estaba; con él, se mete en ese puesto. Las visitas que la tienen la enseñan ya
    cambiada."""
    nombre, descripcion = _datos_del_aula(nombre, descripcion, aula)
    aula.nombre, aula.descripcion = nombre, descripcion
    if orden is not None:
        aula.orden = orden
    try:
        with transaction.atomic():
            if orden is not None:
                _hacer_sitio(orden, aula)
            aula.save(update_fields=["nombre", "descripcion", "orden"])
    except IntegrityError as error:
        raise _repetida(nombre) from error
    return aula


# --- Visitas (PA1, PA3, PA4 y PA5) ------------------------------------------------------


@dataclass(frozen=True)
class Datos:
    """Lo que se elige en el formulario de la visita."""

    fecha: date
    hora_inicio: time
    hora_fin: time
    aulas: list  # de AulaVisita: al menos una (PA3)
    embajadores: list  # de Estudiante: ninguno = pendiente de asignar (PA5)


def _sin_repetir(estudiantes):
    vistos, lista = set(), []
    for e in estudiantes or []:
        if e.pk not in vistos:
            vistos.add(e.pk)
            lista.append(e)
    return lista


def _comprobar(datos):
    if datos.fecha.isoweekday() not in DIAS_LECTIVOS:
        raise ErrorDeCentro("No se ha guardado: las visitas son de lunes a viernes.")
    if datos.fecha < servicios.hoy():
        raise ErrorDeCentro("No se ha guardado: ese día ya ha pasado.")
    _comprobar_horas(datos.hora_inicio, datos.hora_fin)
    if datos.fecha == servicios.hoy() and datos.hora_fin <= agenda.ahora().time():
        raise ErrorDeCentro("No se ha guardado: hoy esa hora ya ha pasado.")
    if not datos.aulas:  # PA3
        raise ErrorDeCentro("No se ha guardado: elige al menos un aula para la visita.")
    for estudiante in datos.embajadores or []:
        if not estudiante.usuario.is_active:
            raise ErrorDeCentro(
                f"No se ha guardado: {_nombre(estudiante)} ya no está activo. Elige otro embajador."
            )


def _comprobar_que_no_choca(estudiante, datos, excluir=None):
    choque = planificacion.choque_en_fecha(
        estudiante, datos.fecha, datos.hora_inicio, datos.hora_fin, excluir=excluir
    )
    if choque:
        raise ErrorDeCentro(
            f"No se ha guardado: {estudiante.usuario.first_name} ya tiene {choque.texto}. "
            "Elige otra hora u otro embajador."
        )


def _bloquear_estudiantes(estudiantes):
    """Como en la reprografía, para que la comprobación de choques vea las asignaciones que
    se crean a la vez. Siempre en el mismo orden, para no bloquearse entre dos."""
    for estudiante in sorted(estudiantes, key=lambda e: e.pk):
        _bloquear(estudiante)


def _poner_embajador(visita, estudiante, tarea, por):
    """PA4: la tarea «Visita guiada» en su agenda ese día y a esas horas."""
    asignacion = Asignacion.objects.create(
        tarea=tarea,
        estudiante=estudiante,
        asignado_por=por,
        hora_inicio=visita.hora_inicio,
        hora_fin=visita.hora_fin,
        dias_semana=[visita.fecha.isoweekday()],
        vigencia_desde=visita.fecha,
        vigencia_hasta=visita.fecha,
    )
    return EmbajadorVisita.objects.create(visita=visita, asignacion=asignacion)


def crear_visita(datos, por):
    """PA1, PA3, PA4 y PA5: crea la visita con sus aulas y pone la tarea «Visita guiada» en
    la agenda de cada embajador. Sin embajadores, queda pendiente de asignar."""
    _comprobar(datos)
    embajadores = _sin_repetir(datos.embajadores)
    try:
        with transaction.atomic():
            _bloquear_estudiantes(embajadores)
            for estudiante in embajadores:
                _comprobar_que_no_choca(estudiante, datos)
            visita = VisitaGuiada.objects.create(
                fecha=datos.fecha,
                hora_inicio=datos.hora_inicio,
                hora_fin=datos.hora_fin,
                creada_por=por,
            )
            visita.aulas.set(datos.aulas)
            if embajadores:
                tarea = tarea_de(TipoTareaCentro.VISITA, por)
                for estudiante in embajadores:
                    _poner_embajador(visita, estudiante, tarea, por)
    except IntegrityError as error:
        raise ErrorDeCentro(OTRO_A_LA_VEZ) from error
    return visita


def _tocada(asignacion):
    """El embajador ya ha empezado la visita, la ha hecho o ha dicho que no puede: tiene una
    ejecución que no está sin tocar (ver reprografia._sin_tocar)."""
    return any(not _sin_tocar(e) for e in asignacion.ejecuciones.all())


def pasada(visita):
    """La visita ya ha pasado (o hoy ya ha terminado su hora): solo se consulta."""
    hoy = servicios.hoy()
    return visita.fecha < hoy or (visita.fecha == hoy and agenda.ahora().time() >= visita.hora_fin)


def _bloquear_visita(visita):
    """Vuelve a leer la visita bloqueándola, con las asignaciones de sus embajadores y sus
    ejecuciones, hasta el final de la transacción. Mientras, ningún embajador puede empezarla
    (como reprografia._bloquear_trabajo)."""
    visita = VisitaGuiada.objects.select_for_update().filter(pk=visita.pk).first()
    if visita is None:
        raise ErrorDeCentro(OTRO_A_LA_VEZ)
    ids = list(visita.embajadores.values_list("asignacion_id", flat=True))
    list(Asignacion.objects.select_for_update().filter(pk__in=ids).values_list("pk", flat=True))
    list(Ejecucion.objects.select_for_update().filter(asignacion_id__in=ids).values_list("pk"))
    return visita


def _embajadores_de(visita):
    return list(
        visita.embajadores.select_related("asignacion__estudiante__usuario").prefetch_related(
            "asignacion__ejecuciones"
        )
    )


def _ya_empezada(estudiante, que):
    return ErrorDeCentro(
        f"No se ha guardado: {_nombre(estudiante)} ya ha empezado esta visita, así que {que}."
    )


def _mover(asignacion, datos):
    """Lleva la tarea de un embajador que no la ha tocado al nuevo día y a las nuevas horas.
    Los cambios «solo ese día» de «Tareas planificadas» (Úrsula) se quitan: desde ahora
    mandan los de la visita, como al cambiar una reprografía."""
    for ejecucion in asignacion.ejecuciones.all():
        if _sin_tocar(ejecucion):
            ejecucion.delete()
    ExcepcionAsignacion.objects.filter(asignacion=asignacion).delete()
    asignacion.hora_inicio, asignacion.hora_fin = datos.hora_inicio, datos.hora_fin
    asignacion.dias_semana = [datos.fecha.isoweekday()]
    asignacion.vigencia_desde = asignacion.vigencia_hasta = datos.fecha
    asignacion.save(
        update_fields=["hora_inicio", "hora_fin", "dias_semana", "vigencia_desde", "vigencia_hasta"]
    )


def cambiar_visita(visita, datos, por):
    """Cambia la fecha, las horas, las aulas o los embajadores de una visita que no ha pasado.

    - A un embajador que se quita, se le quita la tarea de su agenda, salvo que ya la haya
      empezado: entonces no se guarda nada (lo que ha hecho no se pierde).
    - A los que siguen, se les cambian el día y las horas, salvo que ya la hayan empezado.
    - A los nuevos, se les pone la tarea (PA4), si no tienen otra a esa hora.
    """
    _comprobar(datos)
    nuevos = _sin_repetir(datos.embajadores)
    try:
        with transaction.atomic():
            visita = _bloquear_visita(visita)
            if pasada(visita):
                raise ErrorDeCentro("No se ha guardado: esta visita ya ha pasado.")
            actuales = {e.asignacion.estudiante_id: e for e in _embajadores_de(visita)}
            _bloquear_estudiantes(nuevos + [e.asignacion.estudiante for e in actuales.values()])
            quedan = {e.pk for e in nuevos}
            mismo_horario = (visita.fecha, visita.hora_inicio, visita.hora_fin) == (
                datos.fecha,
                datos.hora_inicio,
                datos.hora_fin,
            )
            for pk, embajador in actuales.items():
                a = embajador.asignacion
                if pk not in quedan:
                    if _tocada(a):
                        raise _ya_empezada(a.estudiante, "no se le puede quitar")
                    a.delete()  # con ella, el embajador (CASCADE)
                elif not mismo_horario:
                    if _tocada(a):
                        raise _ya_empezada(
                            a.estudiante, "la fecha y las horas no se pueden cambiar"
                        )
                    _comprobar_que_no_choca(a.estudiante, datos, excluir=a)
                    _mover(a, datos)
            visita.fecha, visita.hora_inicio, visita.hora_fin = (
                datos.fecha,
                datos.hora_inicio,
                datos.hora_fin,
            )
            visita.save(update_fields=["fecha", "hora_inicio", "hora_fin"])
            visita.aulas.set(datos.aulas)
            nuevos = [e for e in nuevos if e.pk not in actuales]
            if nuevos:
                tarea = tarea_de(TipoTareaCentro.VISITA, por)
                for estudiante in nuevos:
                    _comprobar_que_no_choca(estudiante, datos)
                    _poner_embajador(visita, estudiante, tarea, por)
    except IntegrityError as error:
        raise ErrorDeCentro(OTRO_A_LA_VEZ) from error
    return visita


def quitar_visita(visita):
    """Borra la visita y quita la tarea de la agenda de sus embajadores, si ninguno la ha
    empezado y no ha pasado."""
    with transaction.atomic():
        visita = _bloquear_visita(visita)
        if pasada(visita):
            raise ErrorDeCentro("No se ha quitado: esta visita ya ha pasado.")
        embajadores = _embajadores_de(visita)
        for embajador in embajadores:
            if _tocada(embajador.asignacion):
                raise ErrorDeCentro(
                    f"No se ha quitado: {_nombre(embajador.estudiante)} ya ha empezado esta visita."
                )
        Asignacion.objects.filter(pk__in=[e.asignacion_id for e in embajadores]).delete()
        visita.delete()


# --- API para la pantalla del embajador (HU-05-08, Tomás) --------------------------------


def visita_de(asignacion):
    """La VisitaGuiada que guía el estudiante con esa asignación (o id), o None."""
    pk = getattr(asignacion, "pk", asignacion)
    embajador = EmbajadorVisita.objects.select_related("visita").filter(asignacion_id=pk).first()
    return embajador.visita if embajador else None


def aulas_de(visita):
    """Las aulas de la visita en el orden del recorrido."""
    return list(visita.aulas.order_by("orden", "nombre"))


# --- Lo que se ve en la lista -----------------------------------------------------------

TEXTO_ESTADO = {
    "pendiente": "Sin empezar",
    "empezada": "Empezada",
    "hecha": "Hecha",
    "sin_hacer": "Sin hacer",
    "cancelada": "Cancelada",
}


@dataclass
class FilaEmbajador:
    """Un embajador con cómo va su tarea ese día (ver reprografia.como_queda)."""

    embajador: EmbajadorVisita
    estado: str

    @property
    def estudiante(self):
        return self.embajador.asignacion.estudiante

    @property
    def texto_estado(self):
        return TEXTO_ESTADO[self.estado]


@dataclass
class Fila:
    """Una visita con sus aulas en orden y sus embajadores."""

    visita: VisitaGuiada
    aulas: list
    embajadores: list  # de FilaEmbajador

    @property
    def pendiente(self):
        """PA5: sin embajador, pendiente de asignar."""
        return not self.embajadores

    @property
    def texto_fecha(self):
        return texto_fecha(self.visita.fecha)

    @property
    def es_hoy(self):
        return self.visita.fecha == servicios.hoy()

    @property
    def pasada(self):
        return pasada(self.visita)

    @property
    def se_puede_cambiar(self):
        return not self.pasada

    @property
    def texto_aulas(self):
        return ", ".join(a.nombre for a in self.aulas)


def _fila(visita):
    aulas = sorted(visita.aulas.all(), key=lambda a: (a.orden, a.nombre))
    embajadores = [FilaEmbajador(e, como_queda(e)[3]) for e in visita.embajadores.all()]
    return Fila(visita, aulas, embajadores)


def _con_todo(qs):
    return qs.select_related("creada_por").prefetch_related(
        "aulas",
        Prefetch(
            "embajadores",
            queryset=EmbajadorVisita.objects.select_related(
                "asignacion__estudiante__usuario", "asignacion__estudiante__clase"
            )
            .prefetch_related("asignacion__excepciones", "asignacion__ejecuciones")
            .order_by(
                "asignacion__estudiante__usuario__first_name",
                "asignacion__estudiante__usuario__last_name",
            ),
        ),
    )


def fila_de(visita_pk):
    """La fila de una visita (para «Cambiar» o «Ver»), o None si no existe."""
    visita = _con_todo(VisitaGuiada.objects.filter(pk=visita_pk)).first()
    return _fila(visita) if visita else None


def lista():
    """Las visitas de hoy en adelante, por día y hora, con sus aulas y sus embajadores."""
    visitas = _con_todo(VisitaGuiada.objects.filter(fecha__gte=servicios.hoy()))
    return [_fila(v) for v in visitas.order_by("fecha", "hora_inicio", "pk")]


def embajadores_posibles(usuario):
    """Los estudiantes que se pueden elegir como embajadores: los activos que ve (el
    administrador, todos), por clase y nombre."""
    return estudiantes_de(usuario).order_by(
        "clase__nombre", "usuario__first_name", "usuario__last_name"
    )
