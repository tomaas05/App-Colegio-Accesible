"""Vínculos de cada estudiante con su tutor y su familiar (HU-01-04, Manu).

`estudiantes_de(usuario)` es la regla de quién ve a qué estudiante para toda la
aplicación: un tutor solo ve a los suyos (PA3), un familiar solo a los suyos (PA4)
y un profesional a los que atiende (tabla Atencion, HU-01-08). Cualquier pantalla
que enseñe estudiantes a un adulto debe sacar la lista de aquí.

HU-01-05 (AGENDA-140): al cambiar el tutor, las tareas que el anterior le había puesto y
siguen vigentes pasan al nuevo (`tareas_que_pasan`), en la misma transacción.
"""

from dataclasses import dataclass

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Estudiante, Rol

# Qué estudiantes ve cada rol. El administrador los ve todos.
FILTRO_POR_ROL = {
    Rol.ADMINISTRADOR: lambda usuario: Q(),
    Rol.TUTOR: lambda usuario: Q(tutor=usuario),
    Rol.FAMILIAR: lambda usuario: Q(familiar=usuario),
    Rol.PROFESIONAL: lambda usuario: Q(atenciones__profesional=usuario),
    Rol.ESTUDIANTE: lambda usuario: Q(usuario=usuario),
}


def estudiantes_de(usuario):
    """Los estudiantes activos que puede ver `usuario`, con su usuario y su clase."""
    activos = Estudiante.objects.filter(usuario__is_active=True).select_related("usuario", "clase")
    filtro = FILTRO_POR_ROL.get(getattr(usuario, "rol", None))
    if not getattr(usuario, "is_authenticated", False) or filtro is None:
        return activos.none()
    return activos.filter(filtro(usuario))


def tareas_que_pasan(estudiante, hoy=None):
    """HU-01-05, PA1 · Las tareas de la agenda del estudiante que pasarían a otro tutor: las
    que le puso su tutor de ahora y siguen vigentes (sin cancelar y sin fecha de fin, o con
    ella de hoy en adelante).

    No entran las que le pusieron su familiar o un profesional (siguen siendo suyas) ni las
    que ya terminaron. Los trabajos de reprografía del tutor (HU-05-01) son tareas de su
    agenda como las demás: también pasan. Lo ya hecho (Ejecucion) y quién creó cada tarea del
    catálogo (Tarea.creador, que es compartido) no cambian.
    """
    from apps.agenda import servicios as agenda  # agenda usa estudiantes_de: sin ciclos
    from apps.tareas.models import Asignacion

    if estudiante.tutor_id is None:
        return Asignacion.objects.none()
    hoy = hoy or agenda.ahora().date()
    return Asignacion.objects.filter(
        estudiante=estudiante, asignado_por_id=estudiante.tutor_id, cancelada=False
    ).filter(Q(vigencia_hasta__isnull=True) | Q(vigencia_hasta__gte=hoy))


@dataclass(frozen=True)
class Cambio:
    """Lo que ha cambiado al guardar los vínculos de un estudiante."""

    cambia_tutor: bool = False
    tareas_pasadas: int = 0  # HU-01-05: cuántas han pasado del tutor anterior al nuevo


def pide_confirmar(estudiante, tutor):
    """HU-01-05: se pregunta antes de guardar solo si se cambia un tutor que ya tenía. Si
    no tenía (se le pone el primero) o solo cambia el familiar, no."""
    return estudiante.tutor_id is not None and estudiante.tutor_id != (tutor.pk if tutor else None)


@transaction.atomic
def guardar_vinculos(estudiante, *, tutor, familiar):
    """Pone el tutor y el familiar del estudiante y devuelve qué ha cambiado (`Cambio`).

    La fecha de alta de cada vínculo es la de hoy si el vínculo cambia, y se borra si
    se quita (las restricciones del modelo piden fecha cuando hay tutor o familiar).
    Como mucho un familiar: el modelo solo tiene un campo para él.

    HU-01-05, PA1: si cambia el tutor y hay uno nuevo, las tareas vigentes que le puso el
    anterior pasan al nuevo (en la misma transacción: o cambia todo o nada). Sin tutor nuevo
    se quedan como están: `asignado_por` no puede quedar vacío.
    """
    hoy = timezone.localdate()
    cambia_tutor = estudiante.tutor_id != (tutor.pk if tutor else None)
    pasan = tareas_que_pasan(estudiante) if cambia_tutor and tutor else None
    if cambia_tutor:
        estudiante.tutor = tutor
        estudiante.fecha_alta_tutor = hoy if tutor else None
    if estudiante.familiar_id != (familiar.pk if familiar else None):
        estudiante.familiar = familiar
        estudiante.fecha_alta_familiar = hoy if familiar else None
    estudiante.clean()  # comprueba que el tutor es tutor y el familiar es familiar
    estudiante.save(update_fields=["tutor", "fecha_alta_tutor", "familiar", "fecha_alta_familiar"])
    pasadas = pasan.update(asignado_por=tutor) if pasan is not None else 0
    return Cambio(cambia_tutor=cambia_tutor, tareas_pasadas=pasadas)
