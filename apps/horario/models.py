"""Horario escolar: franjas, asignaturas y talleres, y horario de cada clase (RI3.4).

Diseño: docs/iteracion-1/base-datos/relacional.md. Dueño: Javi.

- Franja: rejilla de horas común a todo el centro, igual de lunes a viernes.
- Asignatura: catálogo de asignaturas y talleres.
- HorarioClase: qué asignatura o taller tiene cada clase, cada día, en cada franja.
  La clave única (clase, día, franja) impide los solapes.
- ActividadDelDia: lo que el propio alumno pone en su horario de un día (sesión con la
  profesora del 03/12, decisión 0009). Solo dentro de la jornada (JORNADA_INICIO a
  JORNADA_FIN); los solapes los impide apps/horario/del_alumno.py.
"""

from datetime import time

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.usuarios.models import Clase, Estudiante

# La jornada del colegio (sesión con la profesora del 03/12): de 9:30 a 14:30.
JORNADA_INICIO = time(9, 30)
JORNADA_FIN = time(14, 30)


class DiaLectivo(models.IntegerChoices):
    LUNES = 1, "Lunes"
    MARTES = 2, "Martes"
    MIERCOLES = 3, "Miércoles"
    JUEVES = 4, "Jueves"
    VIERNES = 5, "Viernes"


class Franja(models.Model):
    orden = models.PositiveSmallIntegerField(unique=True)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()

    class Meta:
        verbose_name = "franja horaria"
        verbose_name_plural = "franjas horarias"
        ordering = ["orden"]
        constraints = [
            models.CheckConstraint(
                condition=Q(hora_fin__gt=F("hora_inicio")),
                name="franja_fin_posterior_inicio",
            ),
            models.CheckConstraint(condition=Q(orden__gt=0), name="franja_orden_positivo"),
        ]

    def __str__(self):
        return f"{self.orden}.ª ({self.hora_inicio:%H:%M}–{self.hora_fin:%H:%M})"

    def clean(self):
        if self.hora_inicio and self.hora_fin:
            solapadas = Franja.objects.filter(
                hora_inicio__lt=self.hora_fin, hora_fin__gt=self.hora_inicio
            ).exclude(pk=self.pk)
            if solapadas.exists():
                raise ValidationError(f"Se solapa con la franja {solapadas.first()}.")


class TipoAsignatura(models.TextChoices):
    ASIGNATURA = "asignatura", "Asignatura"
    TALLER = "taller", "Taller"
    # Lo que no es clase ni taller pero se hace en el colegio: recreo, logopedia, asamblea…
    # (decisión 0009). Solo lo elige el alumno al rellenar su horario.
    ACTIVIDAD = "actividad", "Actividad del colegio"


class Asignatura(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    tipo = models.CharField(
        max_length=15, choices=TipoAsignatura.choices, default=TipoAsignatura.ASIGNATURA
    )
    imagen = models.ImageField(upload_to="asignaturas/")
    descripcion_imagen = models.CharField("descripción de la imagen", max_length=150)

    class Meta:
        verbose_name = "asignatura o taller"
        verbose_name_plural = "asignaturas y talleres"
        ordering = ["nombre"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(descripcion_imagen=""), name="asignatura_imagen_con_descripcion"
            ),
        ]

    def __str__(self):
        return self.nombre


class HorarioClase(models.Model):
    clase = models.ForeignKey(Clase, on_delete=models.CASCADE, related_name="horario")
    dia_semana = models.PositiveSmallIntegerField("día", choices=DiaLectivo.choices)
    franja = models.ForeignKey(Franja, on_delete=models.PROTECT, related_name="sesiones")
    asignatura = models.ForeignKey(Asignatura, on_delete=models.PROTECT, related_name="sesiones")

    class Meta:
        verbose_name = "casilla del horario"
        verbose_name_plural = "horario de las clases"
        ordering = ["clase", "dia_semana", "franja__orden"]
        constraints = [
            models.UniqueConstraint(
                fields=["clase", "dia_semana", "franja"], name="horario_una_cosa_por_franja"
            ),
            models.CheckConstraint(
                condition=Q(dia_semana__gte=1) & Q(dia_semana__lte=5),
                name="horario_dia_lectivo",
            ),
        ]

    def __str__(self):
        return f"{self.clase} · {self.get_dia_semana_display()} · {self.franja}: {self.asignatura}"


class ActividadDelDia(models.Model):
    """Una actividad que el alumno pone en su horario de un día (decisión 0009).

    Sale del catálogo de asignaturas, talleres y actividades del colegio. Se guarda por fecha:
    cada día se rellena de nuevo. No puede solaparse con otra suya ni con una tarea que le haya
    puesto un adulto (lo comprueba del_alumno.poner); las horas, siempre dentro de la jornada.
    """

    estudiante = models.ForeignKey(Estudiante, on_delete=models.CASCADE, related_name="actividades")
    fecha = models.DateField()
    asignatura = models.ForeignKey(
        Asignatura,
        on_delete=models.PROTECT,
        related_name="actividades",
        verbose_name="actividad",
    )
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    creada_el = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "actividad del horario del alumno"
        verbose_name_plural = "actividades del horario de los alumnos"
        ordering = ["estudiante", "fecha", "hora_inicio"]
        indexes = [models.Index(fields=["estudiante", "fecha"], name="actividad_estudiante_fecha")]
        constraints = [
            models.CheckConstraint(
                condition=Q(hora_fin__gt=F("hora_inicio")),
                name="actividad_fin_posterior_inicio",
            ),
            models.CheckConstraint(
                condition=Q(hora_inicio__gte=JORNADA_INICIO) & Q(hora_fin__lte=JORNADA_FIN),
                name="actividad_dentro_de_la_jornada",
            ),
            models.UniqueConstraint(
                fields=["estudiante", "fecha", "hora_inicio"], name="actividad_una_por_hora"
            ),
        ]

    def __str__(self):
        return (
            f"{self.estudiante} · {self.fecha:%d/%m} · {self.hora_inicio:%H:%M}–"
            f"{self.hora_fin:%H:%M}: {self.asignatura}"
        )
