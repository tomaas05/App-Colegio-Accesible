from datetime import date, timedelta

from django import forms
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory
from django.utils import timezone

from apps.comun import pictogramas
from apps.usuarios.vinculos import estudiantes_de

from .models import Asignacion, DiaSemana, EstadoAprobacion, Estudiante, Paso, Tarea

FALTA_IMAGEN = "Sube una imagen o elige un pictograma de ARASAAC."


def _id_de_pictograma(valor):
    """ "" si no se ha elegido pictograma, o su número. Cualquier otra cosa es un error."""
    if not valor:
        return ""
    try:
        return pictogramas.id_valido(valor)
    except pictogramas.IdentificadorNoValido:
        raise ValidationError("Ese pictograma no existe. Elige otro.") from None


class ConPictograma:
    """Para volver a enseñar el pictograma elegido si el formulario vuelve con errores."""

    campo_pictograma = ""

    @property
    def pictograma_elegido(self):
        """El número elegido, solo si es válido (nunca se pinta lo que no sea un número)."""
        try:
            return pictogramas.id_valido(self[self.campo_pictograma].value() or "")
        except pictogramas.IdentificadorNoValido:
            return ""


class TareaForm(ConPictograma, forms.ModelForm):
    campo_pictograma = "arasaac_id_tarea"
    arasaac_id_tarea = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = Tarea
        # El plan B se define en su propia pantalla, con su orden (HU-03-06, boceto B42).
        fields = ["nombre", "descripcion", "imagen", "descripcion_imagen", "ambito"]
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "descripcion": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "descripcion_imagen": forms.TextInput(attrs={"class": "form-control"}),
            "ambito": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["descripcion_imagen"].required = True
        # La imagen puede ser un archivo o un pictograma de ARASAAC: lo comprueba clean().
        self.fields["imagen"].required = False

    def clean_arasaac_id_tarea(self):
        return _id_de_pictograma(self.cleaned_data.get("arasaac_id_tarea"))

    def clean(self):
        datos = super().clean()
        sin_error_previo = "imagen" not in self.errors and "arasaac_id_tarea" not in self.errors
        if sin_error_previo and not datos.get("imagen") and not datos.get("arasaac_id_tarea"):
            self.add_error("imagen", FALTA_IMAGEN)
        return datos


class PasoForm(ConPictograma, forms.ModelForm):
    campo_pictograma = "arasaac_id_paso"
    arasaac_id_paso = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = Paso
        fields = ["orden", "imagen", "descripcion", "descripcion_imagen", "arasaac_id_paso"]
        widgets = {
            "orden": forms.NumberInput(attrs={"class": "form-control"}),
            "descripcion": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "descripcion_imagen": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["imagen"].required = False  # archivo o pictograma: lo comprueba clean()
        self.fields["descripcion_imagen"].required = True

    def clean_arasaac_id_paso(self):
        return _id_de_pictograma(self.cleaned_data.get("arasaac_id_paso"))

    def clean(self):
        datos = super().clean()
        sin_error_previo = "imagen" not in self.errors and "arasaac_id_paso" not in self.errors
        if (
            sin_error_previo
            and not datos.get("DELETE")
            and not datos.get("imagen")
            and not datos.get("arasaac_id_paso")
        ):
            self.add_error("imagen", FALTA_IMAGEN)
        return datos


PasoFormSet = inlineformset_factory(
    Tarea,
    Paso,
    form=PasoForm,
    extra=1,
    can_delete=True,
)

# --- Asignar una tarea (HU-03-03) ---


class AsignacionForm(forms.ModelForm):
    estudiantes = forms.ModelMultipleChoiceField(
        queryset=Estudiante.objects.none(),  # se pone en __init__: solo los de quien asigna
        widget=forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
        required=True,
        label="Estudiantes",
    )

    dias_semana = forms.MultipleChoiceField(
        choices=DiaSemana.choices,
        widget=forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
        required=True,
        label="Días de la semana",
        help_text="1 = lunes … 7 = domingo",
    )

    class Meta:
        model = Asignacion
        fields = [
            "tarea",
            "estudiantes",
            "hora_inicio",
            "hora_fin",
            "dias_semana",
            "vigencia_desde",
            "vigencia_hasta",
        ]
        widgets = {
            "tarea": forms.Select(attrs={"class": "form-select"}),
            "hora_inicio": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
            "hora_fin": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
            # format ISO: <input type="date"> no entiende «21/11/2026».
            "vigencia_desde": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}, format="%Y-%m-%d"
            ),
            "vigencia_hasta": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}, format="%Y-%m-%d"
            ),
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Única regla de visibilidad (docs/contribuir.md): cada adulto, solo sus estudiantes.
        self.fields["estudiantes"].queryset = estudiantes_de(usuario)
        self.fields["estudiantes"].label_from_instance = lambda e: (
            f"{e.usuario.get_full_name()} ({e.clase.nombre})"
        )
        self.fields["dias_semana"].help_text = ""

    def clean_dias_semana(self):
        datos = self.cleaned_data.get("dias_semana")
        if datos:
            return [int(d) for d in datos]
        return []

    def clean(self):
        cleaned_data = super().clean()
        hora_inicio = cleaned_data.get("hora_inicio")
        hora_fin = cleaned_data.get("hora_fin")
        estudiantes = cleaned_data.get("estudiantes")
        dias_semana = cleaned_data.get("dias_semana")
        vigencia_desde = cleaned_data.get("vigencia_desde")
        vigencia_hasta = cleaned_data.get("vigencia_hasta")

        if hora_inicio and hora_fin and hora_fin <= hora_inicio:
            raise ValidationError(
                "La hora de fin no puede ser anterior o igual a la hora de inicio."
            )

        if estudiantes and hora_inicio and hora_fin and dias_semana:
            for estudiante in estudiantes:
                solapes = Asignacion.objects.filter(
                    estudiante=estudiante,
                    cancelada=False,
                    estado_aprobacion__in=(
                        EstadoAprobacion.NO_NECESARIA,
                        EstadoAprobacion.APROBADA,
                    ),
                    hora_inicio__lt=hora_fin,
                    hora_fin__gt=hora_inicio,
                )

                if self.instance.pk:
                    solapes = solapes.exclude(pk=self.instance.pk)

                conflicto_encontrado = False
                for asignacion_existente in solapes:
                    dias_en_comun = set(dias_semana) & set(asignacion_existente.dias_semana)
                    if dias_en_comun:
                        v_desde = vigencia_desde or date.min
                        v_hasta = vigencia_hasta or date.max
                        ae_desde = asignacion_existente.vigencia_desde or date.min
                        ae_hasta = asignacion_existente.vigencia_hasta or date.max

                        if v_desde <= ae_hasta and v_hasta >= ae_desde:
                            conflicto_encontrado = True
                            tarea_choca = asignacion_existente.tarea.nombre
                            break

                if conflicto_encontrado:
                    raise ValidationError(
                        f"El estudiante {estudiante} ya tiene una tarea asignada "
                        f"en ese horario y día ({tarea_choca})."
                    )

        return cleaned_data


# --- Tareas planificadas: filtrar, modificar y cancelar (HU-03-04 y HU-03-05) ---

DIAS_A_LA_VISTA = 14  # «Día»: hoy y los 13 siguientes (boceto B44)
FIN_ANTES_QUE_INICIO = "La hora de fin tiene que ser después de la hora de inicio."


class FiltroPlanificadasForm(forms.Form):
    """Filtros de «Tareas planificadas»: qué estudiante y qué día (B44).

    El día es una fecha, no un día de la semana: «Solo este día» cambia esa fecha y nada
    más (RF3.5.2). Sin día se ven las series y solo se puede cambiar la serie entera.
    """

    # Visita al colegio (decisión 0008): un buscador en todas las listas de los adultos.
    q = forms.CharField(
        label="Buscar",
        required=False,
        widget=forms.TextInput(
            attrs={
                "type": "search",
                "maxlength": 80,
                "autocomplete": "off",
                "placeholder": "Tarea o estudiante",
            }
        ),
    )
    estudiante = forms.ModelChoiceField(
        queryset=Estudiante.objects.none(), required=False, empty_label="Todos los estudiantes"
    )
    fecha = forms.TypedChoiceField(
        label="Día", required=False, coerce=date.fromisoformat, empty_value=None
    )

    def __init__(self, *args, usuario=None, hoy=None, **kwargs):
        super().__init__(*args, **kwargs)
        from .planificacion import fecha_en_texto

        self.fields["estudiante"].queryset = estudiantes_de(usuario).order_by(
            "usuario__first_name", "usuario__last_name"
        )
        self.fields["estudiante"].label_from_instance = lambda e: e.usuario.get_full_name()
        hoy = hoy or timezone.localdate()
        opciones = [("", "Todos los días")]
        for n in range(DIAS_A_LA_VISTA):
            dia = hoy + timedelta(days=n)
            texto = fecha_en_texto(dia)
            opciones.append(
                (dia.isoformat(), ("Hoy, " if n == 0 else "Mañana, " if n == 1 else "") + texto)
            )
        self.fields["fecha"].choices = opciones


class HorasForm(forms.Form):
    """«Solo este día»: las horas de ese día (HU-03-04)."""

    hora_inicio = forms.TimeField(
        label="Hora de inicio", widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"})
    )
    hora_fin = forms.TimeField(
        label="Hora de fin", widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"})
    )

    def clean(self):
        datos = super().clean()
        inicio, fin = datos.get("hora_inicio"), datos.get("hora_fin")
        if inicio and fin and fin <= inicio:
            self.add_error("hora_fin", FIN_ANTES_QUE_INICIO)
        return datos


class EditarAsignacionForm(forms.ModelForm):
    """«Toda la serie»: horas, días de la semana y fechas de la asignación (HU-03-04).

    El aula no se cambia aquí: va con la clase del estudiante, no con la tarea (Úrsula,
    17/11; se quita de la HU).
    """

    dias_semana = forms.MultipleChoiceField(
        choices=DiaSemana.choices,
        widget=forms.CheckboxSelectMultiple,
        label="Días de la semana",
        error_messages={"required": "Elige al menos un día."},
    )

    class Meta:
        model = Asignacion
        fields = ["hora_inicio", "hora_fin", "dias_semana", "vigencia_desde", "vigencia_hasta"]
        labels = {
            "hora_inicio": "Hora de inicio",
            "hora_fin": "Hora de fin",
            "vigencia_desde": "Primer día",
            "vigencia_hasta": "Último día",
        }
        widgets = {
            "hora_inicio": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
            "hora_fin": forms.TimeInput(format="%H:%M", attrs={"type": "time"}),
            "vigencia_desde": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "vigencia_hasta": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }

    def clean_dias_semana(self):
        return sorted({int(dia) for dia in self.cleaned_data.get("dias_semana", [])})

    def clean(self):
        datos = super().clean()
        inicio, fin = datos.get("hora_inicio"), datos.get("hora_fin")
        if inicio and fin and fin <= inicio:
            self.add_error("hora_fin", FIN_ANTES_QUE_INICIO)
        desde, hasta = datos.get("vigencia_desde"), datos.get("vigencia_hasta")
        if desde and hasta and hasta < desde:
            self.add_error("vigencia_hasta", "El último día no puede ser antes del primero.")
        return datos

    def validate_constraints(self, exclude=None):
        # Las reglas de horas y fechas ya dan su propio mensaje en clean().
        if self.errors:
            return
        super().validate_constraints(exclude)


# --- Plan B de una tarea (HU-03-06, boceto B42) ---


class AnadirPlanBForm(forms.Form):
    """Añadir al plan B una tarea del catálogo."""

    alternativa = forms.ModelChoiceField(
        queryset=Tarea.objects.none(),
        label="Tarea del catálogo",
        empty_label="Elige una",
        error_messages={"required": "Elige una tarea del catálogo."},
    )

    def __init__(self, *args, tarea=None, **kwargs):
        super().__init__(*args, **kwargs)
        ya = tarea.planes_b.values_list("alternativa_id", flat=True)
        self.fields["alternativa"].queryset = (
            Tarea.objects.exclude(pk=tarea.pk).exclude(pk__in=ya).order_by("nombre")
        )


class CrearAlternativaForm(ConPictograma, forms.Form):
    """Crear una actividad nueva, solo con nombre y pictograma, y añadirla al plan B."""

    campo_pictograma = "arasaac_id_alternativa"
    nombre = forms.CharField(
        label="Nombre de la actividad",
        max_length=80,
        error_messages={"required": "Escribe el nombre de la actividad."},
    )
    arasaac_id_alternativa = forms.CharField(required=False, widget=forms.HiddenInput())

    def clean_arasaac_id_alternativa(self):
        valor = _id_de_pictograma(self.cleaned_data.get("arasaac_id_alternativa"))
        if not valor:
            raise ValidationError("Busca y elige un pictograma para la actividad.")
        return valor


# --- HU-07-04 · Un adulto marca que hoy no se puede hacer (RF2.15.1) ---


class NoSePuedeForm(forms.Form):
    """El adulto dice por qué (RF2.15.1: «si lo marca un adulto, indica el motivo»).
    El estudiante lo lee en su aviso: una frase corta."""

    motivo = forms.CharField(
        label="Por qué no se puede",
        max_length=120,
        help_text="Una frase corta. Por ejemplo: llueve y el huerto está cerrado.",
        error_messages={"required": "Escribe por qué no se puede."},
    )


# --- HU-03-09 · Crear o modificar una tarea de ocio por el estudiante ---


class TareaOcioForm(ConPictograma, forms.Form):
    """HU-03-09 · Crear o modificar una tarea de ocio por el estudiante."""

    campo_pictograma = "arasaac_id_ocio"

    nombre = forms.CharField(
        label="Nombre de la actividad",
        max_length=80,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    arasaac_id_ocio = forms.CharField(required=False, widget=forms.HiddenInput())
    descripcion_imagen = forms.CharField(required=False, max_length=150, widget=forms.HiddenInput())
    # Reunión del 10/12: el día se elige en una fila de botones (los 7 días desde hoy, con la
    # letra, la forma y el color de cada día), no en el calendario del navegador, que en el
    # móvil no cabía y era difícil de manejar. Llega igual: AAAA-MM-DD.
    fecha = forms.DateField(label="Día", widget=forms.RadioSelect)
    hora_inicio = forms.TimeField(
        label="Hora de inicio",
        widget=forms.TimeInput(format="%H:%M", attrs={"class": "form-control", "type": "time"}),
    )
    hora_fin = forms.TimeField(
        label="Hora de fin",
        widget=forms.TimeInput(format="%H:%M", attrs={"class": "form-control", "type": "time"}),
    )

    DIAS_PARA_ELEGIR = 7

    def __init__(self, *args, tiene_imagen=False, hoy=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tiene_imagen = tiene_imagen
        self.hoy = hoy = hoy or timezone.localdate()
        dias = [hoy + timedelta(days=n) for n in range(self.DIAS_PARA_ELEGIR)]
        # Al cambiar una tarea de otro día, ese día también se puede dejar.
        actual = self.initial.get("fecha")
        if isinstance(actual, date) and actual not in dias:
            dias = sorted([*dias, actual])
        self.dias = dias
        self.fields["fecha"].widget.choices = [(d.isoformat(), d.isoformat()) for d in dias]

    def dias_para_elegir(self):
        """[(casilla, fecha)] para pintar cada día con su forma (crear_tarea_ocio.html)."""
        return list(zip(self["fecha"], self.dias, strict=True))

    def clean_arasaac_id_ocio(self):
        return _id_de_pictograma(self.cleaned_data.get("arasaac_id_ocio"))

    def clean(self):
        datos = super().clean()
        picto = datos.get("arasaac_id_ocio")
        nombre = (datos.get("nombre") or "").strip()
        desc_img = (datos.get("descripcion_imagen") or "").strip()

        if not picto and not self.tiene_imagen:
            self.add_error("arasaac_id_ocio", "Elige un pictograma para tu tarea de ocio.")

        # Si el estudiante solo elige pictograma, el nombre se toma de su descripción.
        if not nombre:
            datos["nombre"] = desc_img or "Tarea de ocio"
        else:
            datos["nombre"] = nombre

        if not desc_img:
            datos["descripcion_imagen"] = datos["nombre"]

        inicio, fin = datos.get("hora_inicio"), datos.get("hora_fin")
        if inicio and fin and fin <= inicio:
            self.add_error("hora_fin", FIN_ANTES_QUE_INICIO)

        return datos
