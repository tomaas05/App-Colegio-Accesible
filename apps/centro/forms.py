"""Formularios de HU-05-03 (Javi): comedor de un día, reparto del menú y menú del mes.
Y de HU-05-01: la tarea de reprografía. Y de HU-05-07: las aulas de visita y las visitas
guiadas.

Solo comprueban que llegan los datos. Lo demás (días que ya han pasado, choques con otras
tareas, sustituir al estudiante) está en servicios.py.
"""

from datetime import date

from django import forms
from django.core.validators import FileExtensionValidator

from apps.usuarios.vinculos import estudiantes_de

from . import servicios, visitas
from .models import (
    AULA_MAXIMO,
    AULA_VISITA_DESCRIPCION_MAXIMO,
    AULA_VISITA_NOMBRE_MAXIMO,
    COPIAS_MAXIMO,
    EXTENSIONES_MENU,
    AulaVisita,
)
from .reprografia import Datos

MENU_MAXIMO_MB = 5


class _Horas(forms.Form):
    hora_inicio = forms.TimeField(
        label="Hora de inicio",
        widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        error_messages={"required": "Pon la hora de inicio.", "invalid": "Escribe una hora."},
    )
    hora_fin = forms.TimeField(
        label="Hora de fin",
        widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        error_messages={"required": "Pon la hora de fin.", "invalid": "Escribe una hora."},
    )

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        if "estudiante" not in self.fields:
            return
        # Un estudiante, de entre los que ve el administrador (todos los activos).
        self.fields["estudiante"].queryset = estudiantes_de(usuario).order_by(
            "clase__nombre", "usuario__first_name", "usuario__last_name"
        )
        self.fields["estudiante"].label_from_instance = lambda e: (
            f"{e.usuario.get_full_name()} ({e.clase.nombre})"
        )

    def clean(self):
        datos = super().clean()
        inicio, fin = datos.get("hora_inicio"), datos.get("hora_fin")
        if inicio and fin and fin <= inicio:
            self.add_error("hora_fin", "La hora de fin tiene que ser después de la de inicio.")
        return datos


class FormComedor(_Horas):
    """PA1 y PA3: el comedor de un día, con su estudiante y su horario."""

    prefix = "comedor"
    field_order = ["dia", "estudiante", "hora_inicio", "hora_fin"]

    dia = forms.TypedChoiceField(
        label="Día",
        coerce=date.fromisoformat,
        error_messages={
            "required": "Elige un día.",
            "invalid_choice": "Elige un día de la lista.",
        },
    )
    estudiante = forms.ModelChoiceField(
        label="Estudiante",
        queryset=None,
        empty_label="Elige un estudiante",
        error_messages={
            "required": "Elige un estudiante.",
            "invalid_choice": "Elige uno de la lista.",
        },
    )

    def __init__(self, *args, mes, **kwargs):
        super().__init__(*args, **kwargs)
        hoy = servicios.hoy()
        self.fields["dia"].choices = [("", "Elige un día")] + [
            (d.isoformat(), servicios.texto_fecha(d).capitalize())
            for d in servicios.dias_lectivos(mes)
            if d >= hoy
        ]


class FormReparto(_Horas):
    """PA2 y PA3: el reparto del menú de un mes, con su estudiante y su horario."""

    prefix = "reparto"
    field_order = ["estudiante", "dias", "hora_inicio", "hora_fin"]

    estudiante = forms.ModelChoiceField(
        label="Estudiante",
        queryset=None,
        empty_label="Elige un estudiante",
        error_messages={
            "required": "Elige un estudiante.",
            "invalid_choice": "Elige uno de la lista.",
        },
    )
    dias = forms.TypedMultipleChoiceField(
        label="Días de la semana",
        choices=[(d, servicios.DIAS[d - 1].capitalize()) for d in servicios.DIAS_LECTIVOS],
        coerce=int,
        widget=forms.CheckboxSelectMultiple,
        initial=servicios.DIAS_LECTIVOS,
        error_messages={"required": "Elige al menos un día."},
    )


class FormMenu(forms.Form):
    """El menú del mes (PDF o imagen), para que el familiar lo vea (HU-06-03)."""

    prefix = "menu"

    archivo = forms.FileField(
        label="Menú del mes (PDF o imagen)",
        validators=[FileExtensionValidator(EXTENSIONES_MENU)],
        error_messages={"required": "Elige el archivo del menú."},
        widget=forms.FileInput(attrs={"accept": ".pdf,image/png,image/jpeg,image/webp"}),
    )

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        if archivo.size > MENU_MAXIMO_MB * 1024 * 1024:
            raise forms.ValidationError(f"El archivo pesa más de {MENU_MAXIMO_MB} MB.")
        return archivo


# --- HU-05-01: tarea de reprografía ------------------------------------------------------

TRABAJOS = [("imprimir", "Imprimir"), ("fotocopiar", "Fotocopiar"), ("plastificar", "Plastificar")]
COLORES = [("bn", "Blanco y negro"), ("color", "Color")]


class FormReprografia(_Horas):
    """PA1 y PA2: estudiante, día y horas, y los datos del trabajo (RF5.1.1 a RF5.1.3).

    Cada dato que falta sale como error en su campo. Lo demás (día pasado, choques con
    otras tareas, si ya la ha empezado) está en reprografia.py.
    """

    prefix = "reprografia"
    field_order = [
        "estudiante", "dia", "hora_inicio", "hora_fin", "copias", "trabajos", "color", "aula",
    ]  # fmt: skip

    estudiante = forms.ModelChoiceField(
        label="Estudiante",
        queryset=None,
        empty_label="Elige un estudiante",
        error_messages={
            "required": "Elige un estudiante.",
            "invalid_choice": "Elige uno de la lista.",
        },
    )
    dia = forms.DateField(
        label="Día",
        input_formats=["%Y-%m-%d", "%d/%m/%Y"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        error_messages={"required": "Elige el día.", "invalid": "Escribe una fecha."},
    )
    copias = forms.IntegerField(
        label="Número de copias (de 1 a 99)",
        min_value=1,
        max_value=COPIAS_MAXIMO,
        widget=forms.NumberInput(attrs={"inputmode": "numeric"}),
        error_messages={
            "required": "Pon el número de copias.",
            "invalid": "Escribe un número.",
            "min_value": "Tiene que ser al menos 1 copia.",
            "max_value": f"Como mucho, {COPIAS_MAXIMO} copias.",
        },
    )
    trabajos = forms.MultipleChoiceField(
        label="Tipo de trabajo (uno o varios)",
        choices=TRABAJOS,
        widget=forms.CheckboxSelectMultiple,
        error_messages={
            "required": "Elige el tipo de trabajo: imprimir, fotocopiar o plastificar.",
            "invalid_choice": "Elige de la lista.",
        },
    )
    color = forms.ChoiceField(
        label="Color (si se imprime o se fotocopia)",
        choices=COLORES,
        initial="bn",
        required=False,
        widget=forms.RadioSelect,
    )
    aula = forms.CharField(
        label="Aula de recogida y entrega",
        max_length=AULA_MAXIMO,
        error_messages={
            "required": "Escribe el aula.",
            "max_length": f"Como mucho, {AULA_MAXIMO} letras.",
        },
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["dia"].widget.attrs["min"] = servicios.hoy().isoformat()

    def clean_dia(self):
        dia = self.cleaned_data["dia"]
        if dia.isoweekday() not in servicios.DIAS_LECTIVOS:
            raise forms.ValidationError("Elige un día de lunes a viernes.")
        if dia < servicios.hoy():
            raise forms.ValidationError("Ese día ya ha pasado.")
        return dia

    def datos(self):
        d = self.cleaned_data
        return Datos(
            estudiante=d["estudiante"],
            fecha=d["dia"],
            hora_inicio=d["hora_inicio"],
            hora_fin=d["hora_fin"],
            copias=d["copias"],
            trabajos=d["trabajos"],
            color=d.get("color") == "color",
            aula=d["aula"],
        )

    @classmethod
    def de_un_trabajo(cls, fila, **kwargs):
        """El formulario de «Cambiar», con los datos que tiene ahora (las horas, las de ese día)."""
        t = fila.trabajo
        inicial = {
            "estudiante": t.asignacion.estudiante_id,
            "dia": fila.fecha,
            "hora_inicio": fila.hora_inicio,
            "hora_fin": fila.hora_fin,
            "copias": t.copias,
            "trabajos": t.trabajos,
            "color": "color" if t.color else "bn",
            "aula": t.aula,
        }
        return cls(initial=inicial, **kwargs)


# --- HU-05-07: aulas de visita y visitas guiadas ----------------------------------------

ORDEN_MAXIMO = 999


class FormAulaVisita(forms.Form):
    """PA2: nombre y descripción del aula (boceto B67), y su puesto en el recorrido."""

    prefix = "aula"

    nombre = forms.CharField(
        label=f"Nombre del aula (hasta {AULA_VISITA_NOMBRE_MAXIMO} caracteres)",
        max_length=AULA_VISITA_NOMBRE_MAXIMO,
        error_messages={
            "required": "Escribe el nombre del aula.",
            "max_length": f"El nombre puede tener como mucho {AULA_VISITA_NOMBRE_MAXIMO} "
            "caracteres (tiene %(show_value)d).",
        },
    )
    descripcion = forms.CharField(
        label=f"Descripción (hasta {AULA_VISITA_DESCRIPCION_MAXIMO} caracteres)",
        max_length=AULA_VISITA_DESCRIPCION_MAXIMO,
        widget=forms.Textarea(attrs={"rows": 4}),
        error_messages={
            "required": "Escribe la descripción del aula.",
            "max_length": f"La descripción puede tener como mucho "
            f"{AULA_VISITA_DESCRIPCION_MAXIMO} caracteres (tiene %(show_value)d).",
        },
    )
    orden = forms.IntegerField(
        label="Orden en el recorrido (opcional)",
        help_text="El número de esta aula en la visita. Si lo dejas vacío, va la última.",
        required=False,
        min_value=1,
        max_value=ORDEN_MAXIMO,
        widget=forms.NumberInput(attrs={"inputmode": "numeric"}),
        error_messages={
            "invalid": "Escribe un número.",
            "min_value": "Tiene que ser 1 o más.",
            "max_value": f"Como mucho, {ORDEN_MAXIMO}.",
        },
    )

    def __init__(self, *args, aula=None, **kwargs):
        self.aula = aula
        if aula is not None and "initial" not in kwargs and not args:
            kwargs["initial"] = {
                "nombre": aula.nombre,
                "descripcion": aula.descripcion,
                "orden": aula.orden,
            }
        super().__init__(*args, **kwargs)
        if aula is not None:
            self.fields["orden"].help_text = "El número de esta aula en la visita."

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"]
        otras = AulaVisita.objects.filter(nombre__iexact=nombre)
        if self.aula is not None:
            otras = otras.exclude(pk=self.aula.pk)
        if otras.exists():
            raise forms.ValidationError("Ya hay un aula con ese nombre.")
        return nombre


class _Aulas(forms.ModelMultipleChoiceField):
    def label_from_instance(self, aula):
        return aula.nombre


class _Embajadores(forms.ModelMultipleChoiceField):
    def label_from_instance(self, estudiante):
        # La clase ya está en el título de su grupo (FormVisita.grupos_de_embajadores).
        return estudiante.usuario.get_full_name()


# Casillas por bloque del formulario. Cada bloque es una «parte» que paginar.js reparte: en
# el móvil se ve uno por pantalla y en el ordenador varios a la vez (decisión 0005).
CASILLAS_POR_BLOQUE = 5


def _en_bloques(opciones, grupo_de=lambda opcion: ""):
    """[(grupo, sigue, [opciones])]: las opciones de cada grupo, de CASILLAS_POR_BLOQUE en
    CASILLAS_POR_BLOQUE. `sigue` es True en los bloques que continúan el grupo anterior."""
    bloques = []
    for opcion in opciones:
        grupo = grupo_de(opcion)
        if bloques and bloques[-1][0] == grupo and len(bloques[-1][2]) < CASILLAS_POR_BLOQUE:
            bloques[-1][2].append(opcion)
        else:
            sigue = bool(bloques) and bloques[-1][0] == grupo
            bloques.append((grupo, sigue, [opcion]))
    return bloques


class FormVisita(_Horas):
    """PA1, PA3, PA4 y PA5: el día, las horas, las aulas (al menos una) y los embajadores
    (ninguno, uno o varios; sin ninguno, pendiente de asignar).

    Lo demás (choques con otras tareas, si un embajador ya la ha empezado) está en
    visitas.py.
    """

    prefix = "visita"
    field_order = ["dia", "hora_inicio", "hora_fin", "aulas", "embajadores"]

    dia = forms.DateField(
        label="Día",
        input_formats=["%Y-%m-%d", "%d/%m/%Y"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        error_messages={"required": "Elige el día.", "invalid": "Escribe una fecha."},
    )
    aulas = _Aulas(
        label="Aulas de la visita",
        queryset=AulaVisita.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        error_messages={
            "required": "Elige al menos un aula.",
            "invalid_choice": "Elige de la lista.",
            "invalid_pk_value": "Elige de la lista.",
        },
    )
    embajadores = _Embajadores(
        label="Estudiantes embajadores",
        queryset=None,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        error_messages={
            "invalid_choice": "Elige de la lista.",
            "invalid_pk_value": "Elige de la lista.",
        },
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["embajadores"].queryset = visitas.embajadores_posibles(self.usuario)
        self.fields["dia"].widget.attrs["min"] = servicios.hoy().isoformat()

    def clean_dia(self):
        dia = self.cleaned_data["dia"]
        if dia.isoweekday() not in servicios.DIAS_LECTIVOS:
            raise forms.ValidationError("Elige un día de lunes a viernes.")
        if dia < servicios.hoy():
            raise forms.ValidationError("Ese día ya ha pasado.")
        return dia

    def bloques_de_aulas(self):
        return _en_bloques(self["aulas"])

    def bloques_de_embajadores(self):
        """Los embajadores posibles por clase (en el orden de la lista), en bloques."""
        return _en_bloques(
            self["embajadores"], lambda opcion: opcion.data["value"].instance.clase.nombre
        )

    def datos(self):
        d = self.cleaned_data
        return visitas.Datos(
            fecha=d["dia"],
            hora_inicio=d["hora_inicio"],
            hora_fin=d["hora_fin"],
            aulas=list(d["aulas"]),
            embajadores=list(d["embajadores"]),
        )

    @classmethod
    def de_una_visita(cls, fila, **kwargs):
        """El formulario de «Cambiar», con los datos que tiene ahora."""
        v = fila.visita
        inicial = {
            "dia": v.fecha,
            "hora_inicio": v.hora_inicio,
            "hora_fin": v.hora_fin,
            "aulas": [a.pk for a in fila.aulas],
            "embajadores": [e.estudiante.pk for e in fila.embajadores],
        }
        return cls(initial=inicial, **kwargs)
