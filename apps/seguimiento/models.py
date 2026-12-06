"""Modelos del Objetivo 6 – Seguimiento, bienestar y comunicación (Manu).

HU-06-01 · Expresar cómo me siento (decisión 0010). El estudiante dice cómo se ha sentido al
terminar una tarea (`EmocionTarea`) y al acabar el día (`EmocionDia`): requisitos de
información RI6.1.1 y RI6.2.1 (EmotionRecord y DailyEmotion en la iteración 1).

«No responder» no guarda nada. Todo cuelga del estudiante en cascada: al eliminarlo se
borran sus emociones (`apps/usuarios/bajas.py` las enumera).
"""

from django.db import models
from django.db.models import Q

from apps.agenda.models import Ejecucion
from apps.usuarios.models import Estudiante


class Emocion(models.TextChoices):
    """Las tres caras del boceto B09, cada una con su pictograma de ARASAAC."""

    BIEN = "bien", "Bien"
    REGULAR = "regular", "Regular"
    MAL = "mal", "Mal"


class EmocionTarea(models.Model):
    """Cómo se ha sentido al terminar una tarea: una vez por ejecución (PA1, PA3).

    La fecha y la actividad salen de la ejecución: la tarea planificada o, si la hizo con
    plan B, la alternativa (`Ejecucion.plan_b`).
    """

    ejecucion = models.OneToOneField(Ejecucion, on_delete=models.CASCADE, related_name="emocion")
    emocion = models.CharField(max_length=10, choices=Emocion.choices)
    registrada_el = models.DateTimeField("cuándo")

    class Meta:
        verbose_name = "emoción de una tarea"
        verbose_name_plural = "emociones de las tareas"
        ordering = ["-registrada_el"]
        constraints = [
            models.CheckConstraint(
                condition=Q(emocion__in=Emocion.values), name="emocion_tarea_valida"
            ),
        ]

    def __str__(self):
        return f"{self.ejecucion} · {self.get_emocion_display()}"

    @property
    def actividad(self):
        """La que hizo: la del plan B, si eligió una; si no, la planificada."""
        return self.ejecucion.plan_b or self.ejecucion.asignacion.tarea


class EmocionDia(models.Model):
    """Cómo ha ido el día: una por estudiante y día (PA2, PA3)."""

    estudiante = models.ForeignKey(
        Estudiante, on_delete=models.CASCADE, related_name="emociones_del_dia"
    )
    fecha = models.DateField()
    emocion = models.CharField(max_length=10, choices=Emocion.choices)
    registrada_el = models.DateTimeField("cuándo")

    class Meta:
        verbose_name = "emoción del día"
        verbose_name_plural = "emociones del día"
        ordering = ["-fecha"]
        constraints = [
            models.UniqueConstraint(fields=["estudiante", "fecha"], name="emocion_una_por_dia"),
            models.CheckConstraint(
                condition=Q(emocion__in=Emocion.values), name="emocion_dia_valida"
            ),
        ]

    def __str__(self):
        return f"{self.estudiante} · {self.fecha} · {self.get_emocion_display()}"
