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
    """Los colores de la app (HU-04-01). Reunión del 10/12: el alumno elige su color favorito.
    «estandar» es el verde azulado de siempre; los demás colores salen de apps/perfil/colores.py
    (con el contraste ajustado a WCAG AA). «Suave» y «Alto contraste» siguen como alternativa."""

    ESTANDAR = "estandar", "Verde azulado"
    AZUL = "azul", "Azul"
    MORADO = "morado", "Morado"
    ROSA = "rosa", "Rosa"
    ROJO = "rojo", "Rojo"
    NARANJA = "naranja", "Naranja"
    MARRON = "marron", "Marrón"
    GRIS = "gris", "Gris"
    SUAVE = "suave", "Suave"
    ALTO_CONTRASTE = "alto_contraste", "Alto contraste"


class TipoLetra(models.TextChoices):
    NUNITO = "nunito", "Nunito"
    OPEN_SANS = "open_sans", "Open Sans"
    ATKINSON = "atkinson", "Atkinson Hyperlegible"
    LEXEND = "lexend", "Lexend"


# Visita al colegio (30/11): los niños necesitan todo más grande. Cada tamaño sube un puesto
# (16→20, 20→24, 24→28; 48→56, 64→72, 80→88) y la letra máxima se queda en 32 para que
# las pantallas sigan cabiendo en el móvil (decisión 0008). Para añadir un tamaño: un valor
# aquí y su regla en static/css/tokens.css (lo comprueba tests/test_visita_colegio.py).
class TamanoLetra(models.IntegerChoices):
    NORMAL = 20, "Normal (20 px)"
    MEDIANA = 24, "Mediana (24 px)"
    GRANDE = 28, "Grande (28 px)"
    MUY_GRANDE = 32, "Muy grande (32 px)"


# A partir de este tamaño, algunas pantallas del estudiante se reorganizan (data-letra-grande).
LETRA_GRANDE_DESDE = TamanoLetra.GRANDE


class TamanoBotones(models.IntegerChoices):
    NORMAL = 56, "Normal (56 px)"
    GRANDE = 72, "Grande (72 px)"
    MUY_GRANDE = 88, "Muy grande (88 px)"


class PosicionBotones(models.TextChoices):
    ABAJO = "abajo", "Abajo"
    ARRIBA = "arriba", "Arriba"
    IZQUIERDA = "izquierda", "Izquierda"
    DERECHA = "derecha", "Derecha"


# HU-04-06: al estudiante y al tutor solo se les ofrece arriba o abajo, lo más sencillo para
# los alumnos: los botones siempre de todo el ancho y en el mismo sitio en el móvil y en la
# tableta. «Izquierda» y «derecha» siguen en el modelo (iteración 1); quien las tenga ve
# arriba o abajo (Perfil.posicion_efectiva), que es el mismo orden del HTML.
POSICIONES_OFRECIDAS = [
    (PosicionBotones.ABAJO.value, PosicionBotones.ABAJO.label),
    (PosicionBotones.ARRIBA.value, PosicionBotones.ARRIBA.label),
]


class ContenidoBotones(models.TextChoices):
    IMAGEN = "imagen", "Imagen"
    TEXTO = "texto", "Texto"
    AMBOS = "ambos", "Imagen y texto"


class AlcanceAgenda(models.TextChoices):
    ACTUAL = "actual", "Solo la tarea actual"
    ACTUAL_SIGUIENTE = "actual_sig", "La actual y la siguiente"
    DIA = "dia", "Todo el día"
    SEMANA = "semana", "La semana completa"


def semana_activa():
    """Si «Mi semana» está activa (agenda.views.SEMANA_ACTIVA, retirada en la decisión 0008)."""
    from apps.agenda import views

    return views.SEMANA_ACTIVA


def alcances_disponibles():
    """Las opciones de «Qué tareas ve» que hacen algo hoy (revisión del 01/12).

    «La semana completa» se diferencia de «Todo el día» solo en que deja abrir «Mi semana»:
    con «Mi semana» retirada harían lo mismo, así que no se ofrece. Si vuelve, vuelve sola.
    """
    return [
        (valor, texto)
        for valor, texto in AlcanceAgenda.choices
        if valor != AlcanceAgenda.SEMANA or semana_activa()
    ]


class MaxTarjetas(models.IntegerChoices):
    UNA = 1, "1 tarjeta"
    DOS = 2, "2 tarjetas"
    TRES = 3, "3 tarjetas"
    CUATRO = 4, "4 tarjetas"
    CINCO = 5, "5 tarjetas"
    SEIS = 6, "6 tarjetas"


class MuestraHora(models.TextChoices):
    """Cómo se ve la hora de cada clase y cada tarea (visita al colegio, decisión 0008). La
    profesora pidió el reloj de agujas (así trabajan la hora en clase); el tutor lo adapta."""

    RELOJ = "reloj", "Reloj de agujas"
    NUMERO = "numero", "Hora en números"
    AMBOS = "ambos", "Reloj y números"
    NINGUNO = "ninguno", "Sin hora"


class HorarioDelDia(models.TextChoices):
    """Qué sale en «Mi horario» de hoy (sesión con la profesora del 03/12, decisión 0009).

    Lo decide el tutor (no está en CATEGORIAS_PERFIL: el alumno no lo cambia en «Mi pantalla»).
    """

    ALUMNO = "alumno", "Lo rellena el alumno"
    CLASE = "clase", "Ve el horario de su clase"


class TipoTemporizador(models.TextChoices):
    LINEAL = "lineal", "Lineal"
    RADIAL = "radial", "Radial"
    NUMERICO = "numerico", "Numérico"


class TipoAvisoTiempo(models.TextChoices):
    VISUAL_SONIDO = "visual_sonido", "Visual y sonido"
    VISUAL = "visual", "Solo visual"
    VISUAL_VOZ = "visual_voz", "Visual y voz"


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


# Las categorías del perfil visual, como en la pantalla del tutor (perfil/editar.html): clave,
# nombre y los campos que cambia cada una. «Crear tareas» (creacion_tareas) no está: sus
# pantallas del estudiante son de la iteración 3 (HU-03-09 y HU-03-10, bocetos B31 y B32) y,
# hasta entonces, no se ofrece (era un ajuste que no hacía nada). Además es un permiso del
# tutor, nunca algo que pueda cambiar el propio estudiante en «Mi pantalla».
# Visita al colegio (decisión 0008, HU-04-05): el tutor decide, una por una, cuáles puede
# cambiar el propio estudiante (Perfil.puede_cambiar).
# HU-04-05 (AGENDA-250), como en el boceto B55: el temporizador son tres categorías (qué tipo,
# verlo o esconderlo, y los sonidos). Los avisos y la baja sobrecarga sensorial no están aquí:
# solo los cambia el tutor (AJUSTES_DEL_TUTOR). Quien tenía la antigua «temporizador» tiene
# las tres nuevas (migración 0012).
# Para que una preferencia nueva se pueda permitir (por ejemplo, la posición de los botones de
# HU-04-06): una entrada aquí, su campo en PerfilVisualForm y su panel en perfil/editar.html,
# con su tarjeta y su paginador (lo comprueba tests/test_permisos_preferencias.py).
CATEGORIAS_PERFIL = {
    "tema": ("Tema", ["tema"]),
    "paleta": ("Colores", ["paleta"]),
    "tipo_letra": ("Tipo de letra", ["tipo_letra"]),
    "tamano_letra": ("Tamaño de letra", ["tamano_letra"]),
    "tamano_botones": ("Botones", ["tamano_botones"]),
    "contenido_botones": ("Contenido de los botones", ["contenido_botones"]),
    "posicion_botones": ("Posición de los botones", ["posicion_botones"]),  # HU-04-06
    "alcance_agenda": ("Qué tareas ve", ["alcance_agenda"]),
    "max_tarjetas": ("Tarjetas a la vez", ["max_tarjetas"]),
    "hora": ("Cómo se ve la hora", ["muestra_hora"]),
    "tipo_temporizador": ("Tipo de temporizador", ["tipo_temporizador"]),
    "tipo_aviso": ("Tipo de aviso", ["tipo_aviso"]),  # HU-07-06
    "mostrar_temporizador": (
        "Mostrar u ocultar el temporizador",
        ["temporizador_visible", "puede_ocultar_temporizador"],
    ),
    "sonidos": ("Sonidos", ["sonidos_activos"]),
    "lector": ("Lector de pantalla", ["usa_lector_pantalla"]),
}

# La antigua categoría «Temporizador» y las tres en que se ha dividido (migración 0012).
TEMPORIZADOR_ANTES = "temporizador"
TEMPORIZADOR_AHORA = ["tipo_temporizador", "mostrar_temporizador", "sonidos"]

# Ajustes del perfil que solo cambia el tutor (no salen en «Mi pantalla» ni llevan casilla de
# «puede cambiarlo»): qué ve en «Mi horario» es una decisión de clase, no de gusto; los avisos
# y la baja sobrecarga sensorial (HU-04-05) los decide quien conoce al alumno.
AJUSTES_DEL_TUTOR = {
    "horario": ("Mi horario", ["horario_del_dia"]),
    "avisos": ("Avisos", ["aviso_5_min", "aviso_1_min", "aviso_antes_de_empezar"]),
    "baja_sobrecarga": ("Baja sobrecarga sensorial", ["baja_sobrecarga_sensorial"]),
}


class Perfil(models.Model):
    estudiante = models.OneToOneField(
        Estudiante, on_delete=models.CASCADE, primary_key=True, related_name="perfil"
    )
    tema = models.CharField(max_length=10, choices=Tema.choices, default=Tema.CLARO)
    paleta = models.CharField(max_length=20, choices=Paleta.choices, default=Paleta.ESTANDAR)
    tipo_letra = models.CharField(
        max_length=20, choices=TipoLetra.choices, default=TipoLetra.NUNITO
    )
    tamano_letra = models.PositiveSmallIntegerField(
        "tamaño de letra", choices=TamanoLetra.choices, default=TamanoLetra.MEDIANA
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
    # Visita al colegio (decisión 0008, de la rama de Tomás): por defecto muchas menos cosas a
    # la vez (antes 6). Los perfiles ya guardados no cambian.
    max_tarjetas = models.PositiveSmallIntegerField(
        "máximo de tarjetas",
        choices=MaxTarjetas.choices,
        default=MaxTarjetas.TRES,
        validators=[MinValueValidator(1), MaxValueValidator(6)],
    )
    muestra_hora = models.CharField(
        "cómo se ve la hora",
        max_length=10,
        choices=MuestraHora.choices,
        default=MuestraHora.RELOJ,
    )
    horario_del_dia = models.CharField(
        "qué ve en «Mi horario»",
        max_length=10,
        choices=HorarioDelDia.choices,
        default=HorarioDelDia.ALUMNO,
        help_text="Si rellena él mismo su horario de cada día o ve el de su clase.",
    )
    tipo_temporizador = models.CharField(
        max_length=10, choices=TipoTemporizador.choices, default=TipoTemporizador.LINEAL
    )
    tipo_aviso = models.CharField(
        "tipo de aviso",
        max_length=15,
        choices=TipoAvisoTiempo.choices,
        default=TipoAvisoTiempo.VISUAL_SONIDO,
    )
    temporizador_visible = models.BooleanField(default=True)
    puede_ocultar_temporizador = models.BooleanField(default=False)
    aviso_5_min = models.BooleanField("aviso cuando quedan 5 minutos", default=True)
    aviso_1_min = models.BooleanField("aviso cuando queda 1 minuto", default=True)
    # Sesión con la profesora del 03/12 (decisión 0009): «En 5 minutos: <tarea>», una vez.
    aviso_antes_de_empezar = models.BooleanField(
        "aviso 5 minutos antes de empezar una tarea", default=True
    )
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

    puede_cambiar = models.JSONField(
        "qué puede cambiar el estudiante",
        default=list,
        blank=True,
        help_text="Claves de CATEGORIAS_PERFIL que el propio estudiante puede cambiar.",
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

    def categorias_permitidas(self):
        """Las categorías que puede cambiar el estudiante, en el orden de la pantalla."""
        permitidas = set(self.puede_cambiar or [])
        return [clave for clave in CATEGORIAS_PERFIL if clave in permitidas]

    @property
    def alcance_efectivo(self):
        """Lo que ve de verdad: «La semana completa» es «Todo el día» sin «Mi semana»."""
        if self.alcance_agenda == AlcanceAgenda.SEMANA and not semana_activa():
            return AlcanceAgenda.DIA
        return self.alcance_agenda

    @property
    def alcance_texto(self):
        return AlcanceAgenda(self.alcance_efectivo).label

    @property
    def max_tarjetas_efectivo(self):
        """Tarjetas visibles a la vez: 1 con el modo de baja sobrecarga sensorial (HU-04-04)."""
        if self.baja_sobrecarga_sensorial:
            return 1
        return self.max_tarjetas

    @property
    def rellena_su_horario(self):
        return self.horario_del_dia == HorarioDelDia.ALUMNO

    @property
    def posicion_efectiva(self):
        """HU-04-06: «arriba» o «abajo», dónde van los botones de cada pantalla del alumno.

        Izquierda cuenta como arriba y derecha como abajo: en el HTML van antes o después del
        contenido, que es el orden en que se ven y se recorren con el pulsador.
        """
        if self.posicion_botones in (PosicionBotones.ARRIBA, PosicionBotones.IZQUIERDA):
            return PosicionBotones.ARRIBA.value
        return PosicionBotones.ABAJO.value

    @property
    def letra_grande(self):
        """Letra de las más grandes: las pantallas que lo necesitan se reorganizan."""
        return self.tamano_letra >= LETRA_GRANDE_DESDE
