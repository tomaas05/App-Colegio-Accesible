"""Perfil visual del estudiante (RI4.1.1).

Diseño: docs/iteracion-1/base-datos/diccionario.md. Dueño: Jorge.
Se crea solo, con los valores por defecto, al crear un estudiante (signals.py).
"""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.usuarios.models import Estudiante


class Tema(models.TextChoices):
    CLARO = "claro", "Claro"
    OSCURO = "oscuro", "Oscuro"


class Paleta(models.TextChoices):
    SUAVE = "suave", "Suave"
    ESTANDAR = "estandar", "Estándar"
    ALTO_CONTRASTE = "alto_contraste", "Alto contraste"


class TipoLetra(models.TextChoices):
    NUNITO = "nunito", "Nunito"
    OPEN_SANS = "open_sans", "Open Sans"
    ATKINSON = "atkinson", "Atkinson Hyperlegible"
    LEXEND = "lexend", "Lexend"


class TamanoLetra(models.IntegerChoices):
    NORMAL = 16, "16 px"
    MEDIANA = 20, "20 px"
    GRANDE = 24, "24 px"
    MUY_GRANDE = 32, "32 px"


class TamanoBotones(models.IntegerChoices):
    NORMAL = 48, "Normal (48 px)"
    GRANDE = 64, "Grande (64 px)"
    MUY_GRANDE = 80, "Muy grande (80 px)"


class PosicionBotones(models.TextChoices):
    ABAJO = "abajo", "Abajo"
    ARRIBA = "arriba", "Arriba"
    IZQUIERDA = "izquierda", "Izquierda"
    DERECHA = "derecha", "Derecha"


class ContenidoBotones(models.TextChoices):
    IMAGEN = "imagen", "Imagen"
    TEXTO = "texto", "Texto"
    AMBOS = "ambos", "Imagen y texto"


class AlcanceAgenda(models.TextChoices):
    ACTUAL = "actual", "Solo la tarea actual"
    ACTUAL_SIGUIENTE = "actual_sig", "La actual y la siguiente"
    DIA = "dia", "Todo el día"
    SEMANA = "semana", "La semana completa"


class MaxTarjetas(models.IntegerChoices):
    UNA = 1, "1 tarjeta"
    DOS = 2, "2 tarjetas"
    TRES = 3, "3 tarjetas"
    CUATRO = 4, "4 tarjetas"
    CINCO = 5, "5 tarjetas"
    SEIS = 6, "6 tarjetas"


class TipoTemporizador(models.TextChoices):
    LINEAL = "lineal", "Lineal"
    RADIAL = "radial", "Radial"
    NUMERICO = "numerico", "Numérico"


class CreacionTareas(models.TextChoices):
    """Cómo crea tareas el estudiante (RF3.3.3, revisión con la profesora, decisión 0005).

    Las pantallas del estudiante son de la iteración 3 (HU-03-09): «asistente» es el paso a
    paso con imágenes del boceto B31 y «completa», el mismo formulario que los adultos (B32).
    """

    NINGUNA = "ninguna", "No crea tareas"
    ASISTENTE = "asistente", "Paso a paso, con imágenes"
    COMPLETA = "completa", "Igual que los adultos"


class MetodoAcceso(models.TextChoices):
    IMAGENES = "imagenes", "Dos imágenes"
    CONTRASENA = "contrasena", "Contraseña de texto"


class Perfil(models.Model):
    estudiante = models.OneToOneField(
        Estudiante, on_delete=models.CASCADE, primary_key=True, related_name="perfil"
    )
    tema = models.CharField(max_length=10, choices=Tema.choices, default=Tema.CLARO)
    paleta = models.CharField(max_length=20, choices=Paleta.choices, default=Paleta.ESTANDAR)
    tipo_letra = models.CharField(
        max_length=20, choices=TipoLetra.choices, default=TipoLetra.NUNITO
    )
    # Sesión con el colegio: los tamaños por defecto, más grandes (letra 24 en lugar de 20).
    tamano_letra = models.PositiveSmallIntegerField(
        "tamaño de letra", choices=TamanoLetra.choices, default=TamanoLetra.GRANDE
    )
    tamano_botones = models.PositiveSmallIntegerField(
        "tamaño de los botones", choices=TamanoBotones.choices, default=TamanoBotones.NORMAL
    )
    posicion_botones = models.CharField(
        "posición de los botones",
        max_length=10,
        choices=PosicionBotones.choices,
        default=PosicionBotones.ABAJO,
    )
    contenido_botones = models.CharField(
        "contenido de los botones",
        max_length=10,
        choices=ContenidoBotones.choices,
        default=ContenidoBotones.AMBOS,
    )
    alcance_agenda = models.CharField(
        "qué tareas ve",
        max_length=15,
        choices=AlcanceAgenda.choices,
        default=AlcanceAgenda.SEMANA,
    )
    max_tarjetas = models.PositiveSmallIntegerField(
        "máximo de tarjetas",
        choices=MaxTarjetas.choices,
        # Sesión con el colegio: por defecto muchas menos cosas en pantalla (antes 6).
        default=MaxTarjetas.TRES,
        validators=[MinValueValidator(1), MaxValueValidator(6)],
    )
    tipo_temporizador = models.CharField(
        max_length=10, choices=TipoTemporizador.choices, default=TipoTemporizador.LINEAL
    )
    temporizador_visible = models.BooleanField(default=True)
    puede_ocultar_temporizador = models.BooleanField(default=False)
    aviso_5_min = models.BooleanField("aviso cuando quedan 5 minutos", default=True)
    aviso_1_min = models.BooleanField("aviso cuando queda 1 minuto", default=True)
    sonidos_activos = models.BooleanField("activar sonidos suaves de aviso", default=True)
    baja_sobrecarga_sensorial = models.BooleanField(
        "modo de baja sobrecarga sensorial", default=False
    )
    metodo_acceso = models.CharField(
        "método de acceso",
        max_length=10,
        choices=MetodoAcceso.choices,
        default=MetodoAcceso.IMAGENES,
        help_text="Qué se le pide al estudiante después de pulsar su avatar.",
    )
    creacion_tareas = models.CharField(
        "creación de tareas",
        max_length=10,
        choices=CreacionTareas.choices,
        default=CreacionTareas.NINGUNA,
        help_text="Si el estudiante puede crear sus tareas de ocio y con qué pantallas.",
    )
    usa_lector_pantalla = models.BooleanField(
        "usa lector de pantalla",
        default=False,
        help_text=(
            "El navegador no permite saber si VoiceOver o TalkBack están activos. "
            "Si se marca, la aplicación no reproduce su propia voz para no pisar al lector."
        ),
    )

    class Meta:
        verbose_name = "perfil"
        verbose_name_plural = "perfiles"
        constraints = [
            models.CheckConstraint(
                condition=Q(max_tarjetas__gte=1) & Q(max_tarjetas__lte=6),
                name="perfil_max_tarjetas_1_a_6",
            ),
            models.CheckConstraint(
                condition=Q(tamano_letra__in=TamanoLetra.values),
                name="perfil_tamano_letra_valido",
            ),
            models.CheckConstraint(
                condition=Q(tamano_botones__in=TamanoBotones.values),
                name="perfil_tamano_botones_valido",
            ),
            models.CheckConstraint(
                condition=Q(metodo_acceso__in=MetodoAcceso.values),
                name="perfil_metodo_acceso_valido",
            ),
            models.CheckConstraint(
                condition=Q(alcance_agenda__in=AlcanceAgenda.values),
                name="perfil_alcance_agenda_valido",
            ),
        ]

    def __str__(self):
        return f"Perfil de {self.estudiante}"
