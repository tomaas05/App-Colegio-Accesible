"""Clases desde la app (reunión del 10/12). Dueño: Manu.

Antes «Clases» llevaba a la administración de Django. Ahora el administrador las ve, las crea,
las cambia y las elimina aquí, como las cuentas de «Usuarios».

- Una clase no tiene tutor propio: el tutor es de cada estudiante (HU-01-04). El tutor de la
  clase es el de sus estudiantes, y «poner tutor a la clase» cambia el de cada uno con la
  misma lógica que «Vínculos» (`vinculos.guardar_vinculos`): sus tareas pasan al tutor nuevo
  y, si ya tenían otro, antes se pregunta (HU-01-05).
- Cada estudiante está siempre en una clase (`Estudiante.clase` no puede quedar vacía): para
  sacarlo de una, se le añade a otra.
- Solo se elimina una clase sin estudiantes. Con ella se borra su horario escolar.
"""

from dataclasses import dataclass, field

from django.db import transaction
from django.db.models import Prefetch

from apps.comun.buscar import filtrar

from .models import Clase, Estudiante
from .vinculos import guardar_vinculos, pide_confirmar, tareas_que_pasan


def _activos():
    return (
        Estudiante.objects.filter(usuario__is_active=True)
        .select_related("usuario", "tutor", "familiar")
        .order_by("usuario__first_name", "usuario__last_name")
    )


def tutores_de(estudiantes):
    """Los tutores distintos de esos estudiantes, por nombre."""
    tutores = {e.tutor_id: e.tutor for e in estudiantes if e.tutor_id}
    return sorted(tutores.values(), key=lambda u: (u.first_name, u.last_name))


@dataclass
class Fila:
    """Una clase en la lista: sus estudiantes activos y sus tutores."""

    clase: Clase
    estudiantes: list = field(default_factory=list)

    @property
    def tutores(self):
        return tutores_de(self.estudiantes)

    @property
    def sin_tutor(self):
        return sum(1 for e in self.estudiantes if not e.tutor_id)


def filas(texto=""):
    """Las clases (por curso y nombre) con sus estudiantes activos. `texto` busca en el
    nombre y en el curso, sin tildes ni mayúsculas (apps/comun/buscar.py)."""
    clases = Clase.objects.prefetch_related(
        Prefetch("estudiantes", queryset=_activos(), to_attr="activos")
    )
    if texto:
        clases = filtrar(clases, texto, ["nombre", "curso_escolar"])
    return [Fila(clase, clase.activos) for clase in clases]


def estudiantes_de_la_clase(clase):
    return list(_activos().filter(clase=clase)) if clase.pk else []


def tutor_comun(clase):
    """El tutor de la clase si todos sus estudiantes tienen el mismo; si no, None."""
    estudiantes = estudiantes_de_la_clase(clase)
    tutores = {e.tutor_id for e in estudiantes}
    if len(tutores) == 1 and None not in tutores:
        return estudiantes[0].tutor
    return None


@transaction.atomic
def mover_a_la_clase(clase, estudiantes):
    """Pone en esta clase a los estudiantes elegidos que estaban en otra. Devuelve cuántos."""
    pks = [e.pk for e in estudiantes]
    return Estudiante.objects.filter(pk__in=pks).exclude(clase=clase).update(clase=clase)


# --- El tutor de toda la clase (HU-01-04 y HU-01-05, con la lógica de Vínculos) ---------


@dataclass(frozen=True)
class CambioDeTutor:
    """Lo que pasaría al poner `tutor` a toda la clase, para preguntar antes."""

    tutor: object
    cambian: list  # los estudiantes cuyo tutor cambia
    con_otro: list  # de ellos, los que ya tenían otro tutor (HU-01-05: se pregunta)
    tareas: int  # cuántas tareas pasarían al tutor nuevo

    @property
    def pide_confirmar(self):
        return bool(self.con_otro)

    @property
    def anteriores(self):
        return tutores_de(self.con_otro)


def cambio_de_tutor(clase, tutor):
    cambian = [e for e in estudiantes_de_la_clase(clase) if e.tutor_id != tutor.pk]
    con_otro = [e for e in cambian if pide_confirmar(e, tutor)]
    tareas = sum(tareas_que_pasan(e).count() for e in con_otro)
    return CambioDeTutor(tutor=tutor, cambian=cambian, con_otro=con_otro, tareas=tareas)


@transaction.atomic
def poner_tutor(clase, tutor):
    """El tutor de cada estudiante de la clase pasa a ser `tutor`, como en «Vínculos»: sus
    tareas vigentes pasan al nuevo. El familiar no cambia. Devuelve (estudiantes, tareas)."""
    cambiados = tareas = 0
    for estudiante in cambio_de_tutor(clase, tutor).cambian:
        cambio = guardar_vinculos(estudiante, tutor=tutor, familiar=estudiante.familiar)
        cambiados += 1
        tareas += cambio.tareas_pasadas
    return cambiados, tareas


# --- Eliminar ------------------------------------------------------------------------


def se_puede_eliminar(clase):
    """Solo sin estudiantes, tampoco desactivados (el modelo los protege)."""
    return not clase.estudiantes.exists()


def casillas_de_horario(clase):
    return clase.horario.count()
