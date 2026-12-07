"""HU-05-06. Anotar las entregas del menú mensual (AGENDA-287). Dueño: Javi.

El estudiante que reparte el menú este mes (HU-05-03) recorre las clases, como el encargado
del comedor (HU-05-04, comedor.py), y anota a quién le ha dado el menú:

- PA1: ve la lista de estudiantes de cada clase (RF5.3.2 y RF5.3.3; bocetos B62 y B63).
- PA2: marca que le ha entregado el menú a un compañero (RF5.3.4).
- PA3: no puede marcar dos veces la entrega al mismo compañero (RF5.3.5): una vez entregado
  ya no hay botón, el servidor lo rechaza con «Ya le has dado el menú a …» y la base de
  datos no deja guardar dos (EntregaMenu, una por estudiante y mes).

Además, cuántos ha entregado en cada clase y en todo el centro, y cuántos le faltan (RF5.3.6).
No hay «deshacer»: la HU no lo pide (el boceto B63 lo tenía, pero choca con PA3).

**Cuándo entra.** Se entra desde la tarea «Reparto del menú» ya empezada (el enlace solo sale
entonces), pero el servidor le deja entrar cualquier día del mes mientras sea el encargado y
su asignación esté vigente, no solo los días de la semana de su horario: el menú se reparte
una vez al mes y, si un día no le da tiempo o se le olvida pulsar «Empezar», lo termina otro
día (como el comedor, que deja entrar todo el día). Lo que importa es que el reparto de este
mes es suyo.

**Si el administrador cambia al encargado a mitad de mes** (HU-05-03, PA4), las entregas son
del mes (del RepartoMenu), no de quien las anotó: el nuevo ve lo que ya ha entregado el
anterior y no lo vuelve a dar. El anterior ya no entra.

Las clases, sus estudiantes activos y sus nombres salen de comedor.py, igual que en el
comedor: la misma lista en las dos tareas.
"""

from dataclasses import dataclass, field

from django.db import IntegrityError, transaction
from django.db.models import Q

from apps.usuarios.models import Clase, Estudiante

from . import comedor, servicios
from .models import EntregaMenu, RepartoMenu
from .servicios import ErrorDeCentro


def encargo_del_mes(estudiante):
    """El RepartoMenu del mes de hoy si lo reparte este estudiante y su asignación está
    vigente hoy; si no, None."""
    hoy = servicios.hoy()
    return (
        RepartoMenu.objects.select_related("asignacion")
        .filter(
            mes=servicios.primer_dia(hoy),
            asignacion__estudiante=estudiante,
            asignacion__vigencia_desde__lte=hoy,
        )
        .filter(Q(asignacion__vigencia_hasta__isnull=True) | Q(asignacion__vigencia_hasta__gte=hoy))
        .first()
    )


@dataclass
class Companero:
    estudiante: Estudiante
    entrega: EntregaMenu | None
    nombre: str = ""  # el nombre de pila y, si se repite en la clase, la inicial del apellido

    @property
    def entregado(self):
        return self.entrega is not None


@dataclass
class ClaseDelMes:
    clase: Clase
    companeros: list = field(default_factory=list)
    tutor: str = ""  # «A. Martín», como en el comedor

    @property
    def total(self):
        return len(self.companeros)

    @property
    def entregados(self):
        return sum(1 for c in self.companeros if c.entregado)

    @property
    def faltan(self):
        return self.total - self.entregados

    @property
    def terminada(self):
        """«✓ Terminada»: todos los de la clase tienen el menú (B62)."""
        return self.total > 0 and not self.faltan


def _entregas(reparto, estudiantes):
    return {
        e.estudiante_id: e
        for e in EntregaMenu.objects.filter(reparto=reparto, estudiante__in=estudiantes)
    }


def clase_del_mes(reparto, clase):
    """PA1: una clase con cada compañero activo y si ya tiene el menú del mes (B63)."""
    companeros = comedor.companeros_de(clase)
    entregas = _entregas(reparto, companeros)
    return ClaseDelMes(
        clase,
        [Companero(e, entregas.get(e.pk), nombre) for e, nombre in comedor.con_nombres(companeros)],
    )


def _texto_companeros(n):
    return "1 compañero" if n == 1 else f"{n} compañeros"


@dataclass
class Resumen:
    clases: list  # ClaseDelMes de cada clase del centro

    @property
    def total(self):
        return sum(c.total for c in self.clases)

    @property
    def entregados(self):
        """RF5.3.6: a cuántos se lo ha dado en todo el centro."""
        return sum(c.entregados for c in self.clases)

    @property
    def faltan(self):
        return self.total - self.entregados

    @property
    def texto_faltan(self):
        """«Te faltan 7 compañeros.» o «Has entregado todos los menús.»"""
        if not self.faltan:
            return "Has entregado todos los menús."
        if self.faltan == 1:
            return "Te falta 1 compañero."
        return f"Te faltan {self.faltan} compañeros."


def resumen(reparto):
    """Todas las clases del centro con lo entregado este mes (pantalla B62)."""
    clases = comedor.clases_del_centro()
    entregas = set(
        EntregaMenu.objects.filter(
            reparto=reparto, estudiante__clase__in=clases, estudiante__usuario__is_active=True
        ).values_list("estudiante_id", flat=True)
    )
    return Resumen(
        [
            ClaseDelMes(
                clase,
                # Para contar basta con saber si lo tiene: no hace falta traer cada entrega.
                [Companero(e, True if e.pk in entregas else None) for e in estudiantes],
                tutor,
            )
            for clase, estudiantes, tutor in comedor.por_clase(clases)
        ]
    )


def _ya_lo_tiene(encargado, entrega):
    nombre = entrega.estudiante.usuario.first_name
    if entrega.entregada_por_id in (None, encargado.usuario_id):
        return f"Ya le has dado el menú a {nombre}."
    # Lo entregó el encargado anterior (sustituido a mitad de mes).
    return f"{nombre} ya tiene el menú de este mes."


def entregar(encargado, companero):
    """PA2: el que reparte el menú este mes anota que se lo ha dado a un compañero.

    PA3: si ya lo tenía, ErrorDeCentro con un mensaje claro y no se guarda nada. Dos toques
    a la vez (doble pulsación, dos pestañas) chocan con la restricción de la base de datos
    y dan el mismo mensaje.
    """
    reparto = encargo_del_mes(encargado)
    if reparto is None:
        raise ErrorDeCentro("Este mes no te toca repartir el menú.")
    if not companero.usuario.is_active:
        raise ErrorDeCentro("Ese compañero ya no está en el centro.")
    ya = _entrega_de(reparto, companero)
    if ya:
        raise ErrorDeCentro(_ya_lo_tiene(encargado, ya))
    try:
        with transaction.atomic():
            return EntregaMenu.objects.create(
                reparto=reparto, estudiante=companero, entregada_por=encargado.usuario
            )
    except IntegrityError:
        # Otro toque lo ha guardado entre la comprobación y este: ya lo tiene.
        ya = _entrega_de(reparto, companero)
        if ya is None:
            raise
        raise ErrorDeCentro(_ya_lo_tiene(encargado, ya)) from None


def _entrega_de(reparto, companero):
    """La entrega del menú de ese mes a ese compañero, o None."""
    return (
        EntregaMenu.objects.select_related("estudiante__usuario")
        .filter(reparto=reparto, estudiante=companero)
        .first()
    )
