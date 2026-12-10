"""Formularios de usuarios y acceso (Manu).

HU-01-07: entrada de tutor, profesional, familiar y administrador (boceto B12).
HU-01-06: entrada del estudiante con 2 imágenes o con contraseña.
HU-01-01: crear una cuenta (B21) y cargar una lista de estudiantes.
HU-01-04: vínculos de un estudiante con su tutor y su familiar (B25).
HU-01-02: editar una cuenta (B23) y cambiar la contraseña temporal (B15).
Reunión del 10/12: crear y cambiar clases desde la app.
"""

import re

from django import forms
from django.contrib.auth.forms import AuthenticationForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.db.models import Q

from apps.perfil.models import MetodoAcceso, Perfil

from . import avatares
from .acceso import (
    IMAGENES_POR_CONTRASENA,
    comprobar_contrasena_imagenes,
    establecer_contrasena_imagenes,
)
from .altas import PREFIJO_ESTUDIANTE, crear_adulto, crear_estudiante
from .edicion import motivo_para_no_desactivar
from .models import Clase, Estudiante, ImagenAcceso, Rol, Usuario
from .vinculos import guardar_vinculos

# Lo que ve el estudiante si se equivoca. No dice qué imagen o qué letra ha fallado.
NO_ES_CORRECTO = "No es correcto. Vuelve a intentarlo."


class EntrarAdultoForm(AuthenticationForm):
    """Usuario y contraseña de un adulto.

    Es el formulario de Django con los textos del boceto B12. El mensaje de error
    no dice si ha fallado el usuario o la contraseña, para no dar pistas (RF1.3.4).
    Una cuenta desactivada da el mismo mensaje: el backend de Django ni la encuentra.
    """

    username = forms.CharField(
        label="Usuario",
        max_length=150,
        error_messages={"required": "Escribe tu usuario."},
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "autocomplete": "username",
                "autocapitalize": "none",
                "spellcheck": "false",
            }
        ),
    )
    password = forms.CharField(
        label="Contraseña",
        strip=False,
        error_messages={"required": "Escribe tu contraseña."},
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    error_messages = {
        "invalid_login": (
            "Los datos no coinciden con una cuenta existente. Revisa tu usuario y tu contraseña."
        ),
        "inactive": "Esta cuenta está desactivada. Habla con el administrador del centro.",
        "estudiante": "Esta entrada es para adultos. Los estudiantes entran desde «Estudiante».",
    }

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        # El estudiante entra con su avatar (HU-01-06), no por aquí.
        if user.rol == Rol.ESTUDIANTE:
            raise forms.ValidationError(self.error_messages["estudiante"], code="estudiante")


class EntrarConImagenesForm(forms.Form):
    """HU-01-06. El estudiante elige sus 2 imágenes de la rejilla común, en cualquier orden."""

    imagenes = forms.ModelMultipleChoiceField(
        queryset=ImagenAcceso.objects.filter(activa=True),
        widget=forms.CheckboxSelectMultiple,
        error_messages={
            "required": f"Elige {IMAGENES_POR_CONTRASENA} imágenes.",
            "invalid_choice": NO_ES_CORRECTO,
            "invalid_pk_value": NO_ES_CORRECTO,
        },
    )

    def __init__(self, *args, usuario, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

    def clean_imagenes(self):
        imagenes = self.cleaned_data["imagenes"]
        if len(imagenes) != IMAGENES_POR_CONTRASENA:
            raise forms.ValidationError(
                f"Elige {IMAGENES_POR_CONTRASENA} imágenes.", code="cuantas"
            )
        return imagenes

    def clean(self):
        datos = super().clean()
        imagenes = datos.get("imagenes")
        if imagenes is not None and not comprobar_contrasena_imagenes(
            self.usuario, [i.pk for i in imagenes]
        ):
            raise forms.ValidationError(NO_ES_CORRECTO, code="no_coincide")
        return datos


class EntrarConContrasenaForm(forms.Form):
    """HU-01-06. El estudiante escribe su contraseña de texto."""

    password = forms.CharField(
        label="Contraseña",
        strip=False,
        error_messages={"required": "Escribe tu contraseña."},
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password", "autofocus": True}),
    )

    def __init__(self, *args, usuario, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

    def clean(self):
        datos = super().clean()
        contrasena = datos.get("password")
        if contrasena and not self.usuario.check_password(contrasena):
            raise forms.ValidationError(NO_ES_CORRECTO, code="no_coincide")
        return datos


# --- HU-01-01 · Crear un usuario (solo el administrador) ---------------------

ROLES_ADULTO = [Rol.TUTOR, Rol.PROFESIONAL, Rol.FAMILIAR, Rol.ADMINISTRADOR]
TAMANO_MAXIMO_AVATAR = 2 * 1024 * 1024  # 2 MB


class CrearCuentaForm(forms.Form):
    """B21 · Crear cuenta. Los campos obligatorios dependen del rol.

    Un estudiante necesita clase y forma de entrar (2 imágenes o contraseña);
    un adulto, usuario y contraseña inicial. Todo se comprueba aquí, en el
    servidor, aunque el navegador esconda las secciones que no tocan.
    """

    rol = forms.ChoiceField(
        label="Rol",
        choices=[("", "Elige un rol"), *Rol.choices],
        error_messages={"required": "Elige el rol."},
    )
    nombre = forms.CharField(
        label="Nombre", max_length=150, error_messages={"required": "Escribe el nombre."}
    )
    apellidos = forms.CharField(label="Apellidos", max_length=150, required=False)

    # Estudiante
    clase = forms.ModelChoiceField(
        label="Clase",
        queryset=Clase.objects.all(),
        required=False,
        empty_label="Elige una clase",
    )
    avatar_galeria = forms.ChoiceField(
        label="Elige su avatar",
        required=False,
        choices=avatares.opciones,
        widget=forms.RadioSelect,
        help_text="Si no eliges ninguno, se le pone uno de la galería.",
    )
    avatar = forms.ImageField(
        label="O sube un dibujo (opcional)",
        required=False,
        help_text="Un dibujo, nunca una foto. Si lo subes, se usa este.",
    )
    metodo_acceso = forms.ChoiceField(
        label="Cómo entra",
        choices=MetodoAcceso.choices,
        initial=MetodoAcceso.IMAGENES,
        required=False,
        widget=forms.RadioSelect,
    )
    imagenes = forms.ModelMultipleChoiceField(
        label="Sus 2 imágenes",
        queryset=ImagenAcceso.objects.filter(activa=True),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    contrasena_estudiante = forms.CharField(
        label="Su contraseña",
        required=False,
        strip=False,
        min_length=4,
        widget=forms.TextInput(attrs={"autocomplete": "off", "spellcheck": "false"}),
        error_messages={"min_length": "La contraseña debe tener al menos 4 caracteres."},
    )
    usa_lector_pantalla = forms.BooleanField(
        label="Usa lector de pantalla (VoiceOver, TalkBack…)", required=False
    )

    # Adulto
    usuario = forms.CharField(
        label="Usuario",
        max_length=150,
        required=False,
        validators=[Usuario.username_validator],
        help_text="Con el que entrará. Letras, números y . @ + - _",
        widget=forms.TextInput(
            attrs={"autocomplete": "off", "autocapitalize": "none", "spellcheck": "false"}
        ),
    )
    contrasena = forms.CharField(
        label="Contraseña inicial",
        required=False,
        strip=False,
        help_text="Mínimo 8 caracteres. Que no sea solo números ni se parezca al usuario.",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}, render_value=True),
    )
    correo = forms.EmailField(label="Correo electrónico (opcional)", required=False)

    # Obligatorios (algunos solo para un rol): la etiqueta lleva « *», como en el boceto B21.
    OBLIGATORIOS = ("rol", "nombre", "clase", "contrasena_estudiante", "usuario", "contrasena")

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        for nombre in self.OBLIGATORIOS:
            self.fields[nombre].label_suffix = " *"

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and avatar.size > TAMANO_MAXIMO_AVATAR:
            raise forms.ValidationError("La imagen no puede pasar de 2 MB.")
        return avatar

    def clean_usuario(self):
        usuario = self.cleaned_data.get("usuario", "").strip()
        # «est-a07» es el usuario interno del estudiante A07 (altas.crear_estudiante):
        # si un adulto lo cogiera, el alta de ese estudiante fallaría más adelante.
        if usuario.lower().startswith(PREFIJO_ESTUDIANTE):
            raise forms.ValidationError(
                f"Los usuarios que empiezan por «{PREFIJO_ESTUDIANTE}» son de los estudiantes. "
                "Elige otro."
            )
        if usuario and Usuario.objects.filter(username__iexact=usuario).exists():
            raise forms.ValidationError("Ese usuario ya existe. Elige otro.")
        return usuario

    def clean(self):
        datos = super().clean()
        rol = datos.get("rol")
        if rol == Rol.ESTUDIANTE:
            self._clean_estudiante(datos)
        elif rol in ROLES_ADULTO:
            self._clean_adulto(datos)
        return datos

    def _clean_estudiante(self, datos):
        if not datos.get("clase"):
            self.add_error("clase", "Elige la clase.")
        metodo = datos.get("metodo_acceso") or MetodoAcceso.IMAGENES
        datos["metodo_acceso"] = metodo
        if metodo == MetodoAcceso.IMAGENES:
            if len(datos.get("imagenes") or []) != IMAGENES_POR_CONTRASENA:
                self.add_error("imagenes", f"Elige {IMAGENES_POR_CONTRASENA} imágenes.")
        elif not datos.get("contrasena_estudiante") and "contrasena_estudiante" not in self.errors:
            self.add_error("contrasena_estudiante", "Escribe su contraseña.")

    def _clean_adulto(self, datos):
        if not datos.get("usuario") and "usuario" not in self.errors:
            self.add_error("usuario", "Escribe el usuario.")
        contrasena = datos.get("contrasena")
        if not contrasena:
            self.add_error("contrasena", "Escribe la contraseña inicial.")
        else:
            # Con un usuario provisional, para que Django rechace también una contraseña
            # parecida al usuario, al nombre o al correo («elena2026» para «elena»).
            provisional = Usuario(
                username=datos.get("usuario") or "",
                first_name=datos.get("nombre") or "",
                last_name=datos.get("apellidos") or "",
                email=datos.get("correo") or "",
            )
            try:
                validate_password(contrasena, user=provisional)
            except forms.ValidationError as error:
                self.add_error("contrasena", error)

    def crear(self):
        """Crea la cuenta con los datos ya validados y la devuelve."""
        datos = self.cleaned_data
        if datos["rol"] == Rol.ESTUDIANTE:
            return crear_estudiante(
                nombre=datos["nombre"],
                apellidos=datos["apellidos"],
                clase=datos["clase"],
                metodo_acceso=datos["metodo_acceso"],
                imagenes=datos.get("imagenes"),
                contrasena=datos.get("contrasena_estudiante", ""),
                usa_lector_pantalla=datos.get("usa_lector_pantalla", False),
                avatar=datos.get("avatar"),
                avatar_galeria=datos.get("avatar_galeria") or None,
            ).usuario
        return crear_adulto(
            rol=datos["rol"],
            nombre=datos["nombre"],
            apellidos=datos["apellidos"],
            usuario=datos["usuario"],
            contrasena=datos["contrasena"],
            correo=datos.get("correo", ""),
        )


class EditarCuentaForm(forms.Form):
    """B23 · Editar cuenta (HU-01-02). Los campos dependen de si es estudiante o adulto.

    Estudiante: nombre, apellidos, clase y avatar. Adulto: nombre, apellidos, usuario y
    correo. Los dos: si la cuenta está activa. El rol y el código no se cambian.
    """

    ACTIVA = "activa"
    DESACTIVADA = "desactivada"

    nombre = forms.CharField(
        label="Nombre", max_length=150, error_messages={"required": "Escribe el nombre."}
    )
    apellidos = forms.CharField(label="Apellidos", max_length=150, required=False)
    estado = forms.ChoiceField(
        label="Estado de la cuenta",
        choices=[(ACTIVA, "Activa"), (DESACTIVADA, "Desactivada")],
        widget=forms.RadioSelect,
        error_messages={"required": "Elige si la cuenta está activa."},
    )

    def __init__(self, *args, cuenta, quien, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        self.cuenta = cuenta
        self.quien = quien
        self.fields["nombre"].label_suffix = " *"
        self.initial.setdefault("nombre", cuenta.first_name)
        self.initial.setdefault("apellidos", cuenta.last_name)
        self.initial.setdefault("estado", self.ACTIVA if cuenta.is_active else self.DESACTIVADA)
        if cuenta.es_estudiante:
            self.fields["clase"] = forms.ModelChoiceField(
                label="Clase",
                label_suffix=" *",
                queryset=Clase.objects.all(),
                empty_label=None,
                initial=cuenta.estudiante.clase_id,
                error_messages={"required": "Elige la clase."},
            )
            self.fields["avatar_galeria"] = forms.ChoiceField(
                label="Cambiar su avatar",
                label_suffix="",
                required=False,
                choices=avatares.opciones,
                widget=forms.RadioSelect,
                initial=avatares.clave_de(cuenta.estudiante),
                help_text="Si no eliges otro, se queda el que tiene.",
            )
            # Cómo entra y sus imágenes o su contraseña nuevas (revisión del 01/12). Antes solo se
            # podía al crear la cuenta: a quien olvidaba su contraseña no se le podía poner otra,
            # ni cambiar de imágenes a contraseña. Vacías, se quedan las que tiene. Las de 3
            # imágenes dejaron de valer en la visita al colegio (decisión 0008).
            perfil = getattr(cuenta.estudiante, "perfil", None)
            self.metodo_actual = perfil.metodo_acceso if perfil else MetodoAcceso.IMAGENES
            self.fields["metodo_acceso"] = forms.ChoiceField(
                label="Cómo entra",
                label_suffix="",
                choices=MetodoAcceso.choices,
                initial=self.metodo_actual,
                widget=forms.RadioSelect,
                required=False,
            )
            self.fields["imagenes"] = forms.ModelMultipleChoiceField(
                label="Sus 2 imágenes nuevas",
                queryset=ImagenAcceso.objects.filter(activa=True),
                widget=forms.CheckboxSelectMultiple,
                required=False,
            )
            self.fields["contrasena_estudiante"] = forms.CharField(
                label="Su contraseña nueva",
                label_suffix="",
                required=False,
                strip=False,
                min_length=4,
                widget=forms.TextInput(attrs={"autocomplete": "off", "spellcheck": "false"}),
                help_text="Si la dejas vacía y ya entraba con contraseña, se queda la que tiene.",
                error_messages={"min_length": "La contraseña debe tener al menos 4 caracteres."},
            )
            # Reunión del 10/12: su tutor y su familiar también se cambian aquí, con los
            # mismos desplegables y la misma forma de guardar que en «Vínculos».
            estudiante = cuenta.estudiante
            self.fields["tutor"] = campo_tutor(estudiante)
            self.fields["familiar"] = campo_familiar(estudiante)
            self.initial.setdefault("tutor", estudiante.tutor_id)
            self.initial.setdefault("familiar", estudiante.familiar_id)
            self.fields["avatar"] = forms.ImageField(
                label="O sube un dibujo (opcional)",
                label_suffix="",
                required=False,
                help_text="Un dibujo, nunca una foto. Si lo subes, se usa este.",
            )
        else:
            self.fields["usuario"] = forms.CharField(
                label="Usuario",
                label_suffix=" *",
                max_length=150,
                initial=cuenta.username,
                validators=[Usuario.username_validator],
                help_text="Con el que entra. Letras, números y . @ + - _",
                error_messages={"required": "Escribe el usuario."},
                widget=forms.TextInput(
                    attrs={"autocomplete": "off", "autocapitalize": "none", "spellcheck": "false"}
                ),
            )
            self.fields["correo"] = forms.EmailField(
                label="Correo electrónico (opcional)",
                label_suffix="",
                required=False,
                initial=cuenta.email,
            )
        # El estado va el último, como en el boceto.
        self.order_fields([n for n in self.fields if n != "estado"] + ["estado"])

    def clean_imagenes(self):
        imagenes = self.cleaned_data.get("imagenes")
        if imagenes and len(imagenes) != IMAGENES_POR_CONTRASENA:
            raise forms.ValidationError(f"Elige {IMAGENES_POR_CONTRASENA} imágenes.")
        return imagenes

    def clean(self):
        datos = super().clean()
        if not self.cuenta.es_estudiante:
            return datos
        # Si cambia cómo entra, hace falta lo nuevo: si no, no podría entrar.
        metodo = datos.get("metodo_acceso") or self.metodo_actual
        datos["metodo_acceso"] = metodo
        cambia = metodo != self.metodo_actual
        if metodo == MetodoAcceso.IMAGENES:
            if cambia and not datos.get("imagenes") and "imagenes" not in self.errors:
                self.add_error("imagenes", f"Elige {IMAGENES_POR_CONTRASENA} imágenes.")
        elif (
            cambia
            and not datos.get("contrasena_estudiante")
            and "contrasena_estudiante" not in self.errors
        ):
            self.add_error("contrasena_estudiante", "Escribe su contraseña.")
        return datos

    def clean_nombre(self):
        # Solo espacios no es un nombre (PA4).
        nombre = self.cleaned_data["nombre"].strip()
        if not nombre:
            raise forms.ValidationError("Escribe el nombre.")
        return nombre

    def clean_apellidos(self):
        return self.cleaned_data.get("apellidos", "").strip()

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and avatar.size > TAMANO_MAXIMO_AVATAR:
            raise forms.ValidationError("La imagen no puede pasar de 2 MB.")
        return avatar

    def clean_usuario(self):
        usuario = self.cleaned_data["usuario"].strip()
        if usuario.lower().startswith(PREFIJO_ESTUDIANTE):
            raise forms.ValidationError(
                f"Los usuarios que empiezan por «{PREFIJO_ESTUDIANTE}» son de los estudiantes. "
                "Elige otro."
            )
        repetido = Usuario.objects.filter(username__iexact=usuario).exclude(pk=self.cuenta.pk)
        if repetido.exists():
            raise forms.ValidationError("Ese usuario ya existe. Elige otro.")
        return usuario

    def clean_estado(self):
        estado = self.cleaned_data["estado"]
        if estado == self.DESACTIVADA and self.cuenta.is_active:
            motivo = motivo_para_no_desactivar(self.cuenta, self.quien)
            if motivo:
                raise forms.ValidationError(motivo)
        return estado

    @transaction.atomic
    def vinculos_elegidos(self):
        """(tutor, familiar) tras validar. Si el envío no los trae, se quedan los que tiene:
        un campo que no llega no quita a nadie."""
        estudiante = self.cuenta.estudiante
        datos = self.cleaned_data
        tutor = datos.get("tutor") if "tutor" in self.data else estudiante.tutor
        familiar = datos.get("familiar") if "familiar" in self.data else estudiante.familiar
        return tutor, familiar

    def guardar(self):
        """Guarda los cambios ya validados. Devuelve qué ha cambiado, para el mensaje."""
        datos = self.cleaned_data
        cuenta = self.cuenta
        cambios = []
        if (cuenta.first_name, cuenta.last_name) != (datos["nombre"], datos["apellidos"]):
            cambios.append("nombre")
        cuenta.first_name = datos["nombre"]
        cuenta.last_name = datos["apellidos"]
        activa = datos["estado"] == self.ACTIVA
        if cuenta.is_active != activa:
            cambios.append("estado")
        cuenta.is_active = activa
        if cuenta.es_estudiante:
            estudiante = cuenta.estudiante
            if estudiante.clase_id != datos["clase"].pk:
                cambios.append("clase")
                estudiante.clase = datos["clase"]
            codigo = estudiante.codigo_estudiante.lower()
            galeria = datos.get("avatar_galeria")
            if datos.get("avatar"):
                cambios.append("avatar")
                estudiante.avatar.save(
                    f"{codigo}-{datos['avatar'].name}", datos["avatar"], save=False
                )
            elif galeria and galeria != avatares.clave_de(estudiante):
                cambios.append("avatar")
                archivo = avatares.archivo(galeria, codigo)
                estudiante.avatar.save(archivo.name, archivo, save=False)
            metodo = datos.get("metodo_acceso") or self.metodo_actual
            perfil, _ = Perfil.objects.get_or_create(estudiante=estudiante)
            if perfil.metodo_acceso != metodo:
                cambios.append("metodo_acceso")
                perfil.metodo_acceso = metodo
                perfil.save(update_fields=["metodo_acceso"])
            # Solo lo de su forma de entrar: lo de la otra no se guarda.
            if metodo == MetodoAcceso.IMAGENES and datos.get("imagenes"):
                cambios.append("imagenes")
                establecer_contrasena_imagenes(
                    cuenta, [i.pk for i in datos["imagenes"]], guardar=False
                )
            elif metodo == MetodoAcceso.CONTRASENA and datos.get("contrasena_estudiante"):
                cambios.append("contrasena")
                cuenta.set_password(datos["contrasena_estudiante"])
            estudiante.save()
            tutor, familiar = self.vinculos_elegidos()
            if estudiante.familiar_id != (familiar.pk if familiar else None):
                cambios.append("familiar")
            self.cambio_vinculos = guardar_vinculos(estudiante, tutor=tutor, familiar=familiar)
            if self.cambio_vinculos.cambia_tutor:
                cambios.append("tutor")
        else:
            if cuenta.username != datos["usuario"]:
                cambios.append("usuario")
            if cuenta.email != datos.get("correo", ""):
                cambios.append("correo")
            cuenta.username = datos["usuario"]
            cuenta.email = datos.get("correo", "")
        cuenta.save()
        return cambios


class CambiarContrasenaForm(SetPasswordForm):
    """B15 · Cambiar la contraseña temporal por una propia (HU-01-02)."""

    error_messages = {"password_mismatch": "Las dos contraseñas no son iguales."}

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        nueva, repetida = self.fields["new_password1"], self.fields["new_password2"]
        nueva.label = "Contraseña nueva"
        nueva.help_text = "Mínimo 8 caracteres. Que no sea solo números ni se parezca a tu usuario."
        nueva.error_messages["required"] = "Escribe la contraseña nueva."
        repetida.label = "Repite la contraseña"
        repetida.help_text = ""
        repetida.error_messages["required"] = "Escribe otra vez la contraseña."

    def clean_new_password1(self):
        nueva = self.cleaned_data.get("new_password1")
        if nueva and self.user.check_password(nueva):
            raise forms.ValidationError("Elige una contraseña distinta de la temporal.")
        return nueva

    def save(self, commit=True):
        self.user.debe_cambiar_contrasena = False
        return super().save(commit)


class CargarListaForm(forms.Form):
    """Cargar una lista de estudiantes en una clase desde un CSV (HU-01-01, PA4)."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.label_suffix = " *"  # los dos son obligatorios

    clase = forms.ModelChoiceField(
        label="Clase",
        queryset=Clase.objects.all(),
        empty_label="Elige una clase",
        error_messages={"required": "Elige la clase."},
    )
    archivo = forms.FileField(
        label="Archivo CSV",
        help_text="Columnas: nombre; apellidos; imagenes; contrasena. Máximo 500 filas.",
        error_messages={"required": "Elige el archivo."},
    )

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        if archivo.size > 1024 * 1024:
            raise forms.ValidationError("El archivo no puede pasar de 1 MB.")
        if not archivo.name.lower().endswith((".csv", ".txt")):
            raise forms.ValidationError("Tiene que ser un archivo .csv.")
        return archivo


# --- HU-01-04 · Vínculos del estudiante con su tutor y su familiar (B25) ------


def solo_un_familiar(estudiante, familiar):
    """Mensaje de PA2: el estudiante ya tiene un familiar y no puede tener otro."""
    return (
        f"{estudiante.usuario.get_full_name()} ya tiene un familiar vinculado "
        f"({familiar.get_full_name()}). Solo puede tener uno: quita el vínculo actual "
        "para añadir otro."
    )


class OpcionPersona(forms.ModelChoiceField):
    """Opción con el nombre completo y «(actual)» si es el vínculo guardado."""

    def __init__(self, *args, actual_id=None, **kwargs):
        self.actual_id = actual_id
        super().__init__(*args, **kwargs)

    def label_from_instance(self, usuario):
        nombre = usuario.get_full_name() or usuario.username
        return f"{nombre} (actual)" if usuario.pk == self.actual_id else nombre


def personas_para_vinculo(rol, actual_id):
    """Los activos con el rol, más el vínculo actual aunque se haya desactivado: si no,
    guardar sin tocar nada le quitaría el tutor (o el familiar) sin avisar."""
    return Usuario.objects.filter(Q(rol=rol, is_active=True) | Q(pk=actual_id, rol=rol)).order_by(
        "first_name", "last_name"
    )


def campo_tutor(estudiante):
    """El desplegable «Su tutor», el mismo en «Vínculos» y en «Editar cuenta»."""
    return OpcionPersona(
        label="Su tutor",
        queryset=personas_para_vinculo(Rol.TUTOR, estudiante.tutor_id),
        required=False,
        empty_label="Sin tutor",
        actual_id=estudiante.tutor_id,
        error_messages={"invalid_choice": "Elige un tutor de la lista."},
    )


def campo_familiar(estudiante):
    """El desplegable «Su familiar» de «Editar cuenta» (como mucho uno, como en el modelo)."""
    return OpcionPersona(
        label="Su familiar",
        queryset=personas_para_vinculo(Rol.FAMILIAR, estudiante.familiar_id),
        required=False,
        empty_label="Sin familiar",
        actual_id=estudiante.familiar_id,
        help_text="Cada estudiante tiene como mucho un familiar.",
        error_messages={"invalid_choice": "Elige un familiar de la lista."},
    )


class VinculosForm(forms.Form):
    """B25 · Vínculos de un estudiante.

    El familiar elegido viaja en un campo oculto mientras no se guarda: «Quitar» y
    «Añadir» cambian solo ese valor y «Guardar vínculos» lo guarda todo junto, como
    en el boceto. Así funciona también sin JavaScript.
    """

    ACCIONES = ("guardar", "anadir", "quitar")

    def __init__(self, *args, estudiante, **kwargs):
        kwargs.setdefault("label_suffix", "")
        kwargs.setdefault(
            "initial", {"tutor": estudiante.tutor_id, "familiar": estudiante.familiar_id}
        )
        super().__init__(*args, **kwargs)
        self.estudiante = estudiante
        familiares = personas_para_vinculo(Rol.FAMILIAR, estudiante.familiar_id)
        self.fields["tutor"] = campo_tutor(estudiante)
        self.fields["familiar"] = forms.ModelChoiceField(
            queryset=familiares,
            required=False,
            widget=forms.HiddenInput,
            error_messages={"invalid_choice": "Elige un familiar de la lista."},
        )
        self.fields["nuevo_familiar"] = OpcionPersona(
            label="Añadir familiar",
            queryset=familiares.filter(is_active=True),
            required=False,
            empty_label="Elige un familiar",
            actual_id=estudiante.familiar_id,
            error_messages={"invalid_choice": "Elige un familiar de la lista."},
        )

    def datos_tras(self, accion):
        """Los datos del formulario después de «Quitar» o «Añadir» el familiar.

        Devuelve None si no se puede, con el motivo puesto como error del campo.
        """
        if not self.is_valid():
            return None
        datos = self.data.copy()
        if accion == "quitar":
            datos["familiar"] = ""
        elif accion == "anadir":
            pendiente = self.cleaned_data["familiar"]
            nuevo = self.cleaned_data["nuevo_familiar"]
            if pendiente:  # PA2: un segundo familiar se rechaza con un mensaje
                self.add_error("nuevo_familiar", solo_un_familiar(self.estudiante, pendiente))
                return None
            if not nuevo:
                self.add_error("nuevo_familiar", "Elige el familiar que quieres añadir.")
                return None
            datos["familiar"] = str(nuevo.pk)
        datos["nuevo_familiar"] = ""
        return datos

    @property
    def tutor_elegido(self):
        if self.is_bound and self.is_valid():
            return self.cleaned_data["tutor"]
        return self.estudiante.tutor

    @property
    def familiar_elegido(self):
        if self.is_bound and self.is_valid():
            return self.cleaned_data["familiar"]
        return self.estudiante.familiar

    @property
    def sin_guardar(self):
        """Hay cambios hechos con «Añadir», «Quitar» o el tutor que aún no se han guardado."""
        if not self.is_bound or not self.is_valid():
            return False
        tutor, familiar = self.tutor_elegido, self.familiar_elegido
        return (tutor.pk if tutor else None) != self.estudiante.tutor_id or (
            familiar.pk if familiar else None
        ) != self.estudiante.familiar_id


# --- Reunión del 10/12 · Clases desde la app (Manu) ---------------------------------------

FORMATO_CURSO = re.compile(r"^(\d{4})-(\d{4})$")


class EstudianteDeClase(forms.ModelMultipleChoiceField):
    """Casilla con el nombre del estudiante y la clase en la que está ahora."""

    def label_from_instance(self, estudiante):
        return f"{estudiante.usuario.get_full_name()} · {estudiante.clase.nombre}"


class ClaseForm(forms.ModelForm):
    """Crear o cambiar una clase: nombre, curso, imagen y qué estudiantes tiene.

    Marcar a un estudiante de otra clase lo pasa a esta. A uno que ya está no se le puede
    desmarcar: se quedaría sin clase (para cambiarlo, se le añade a la otra).
    """

    class Meta:
        model = Clase
        fields = ["nombre", "curso_escolar", "imagen", "descripcion_imagen"]
        labels = {"nombre": "Nombre", "curso_escolar": "Curso escolar"}
        help_texts = {
            "curso_escolar": "Por ejemplo, 2026-2027.",
            "descripcion_imagen": "Qué se ve en la imagen, para el lector de pantalla.",
        }

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        self.fields["nombre"].label_suffix = " *"
        self.fields["curso_escolar"].label_suffix = " *"
        # Sin el enlace «Actualmente: clases/…png» del ClearableFileInput (un objetivo de 30 px
        # que no dice nada): la imagen actual ya se ve encima, y una nueva la sustituye.
        self.fields["imagen"].widget = forms.FileInput(attrs={"accept": "image/*"})
        if self.instance.imagen:
            self.fields["imagen"].help_text = "Si no subes otra, se queda la que tiene."
        actuales = (
            list(self.instance.estudiantes.values_list("pk", flat=True)) if self.instance.pk else []
        )
        self.actuales = set(actuales)
        self.fields["estudiantes"] = EstudianteDeClase(
            label="Estudiantes de la clase",
            queryset=Estudiante.objects.filter(Q(usuario__is_active=True) | Q(pk__in=actuales))
            .select_related("usuario", "clase")
            .order_by("clase__nombre", "usuario__first_name", "usuario__last_name"),
            required=False,
            widget=forms.CheckboxSelectMultiple,
            initial=actuales,
        )

    def clean_curso_escolar(self):
        curso = self.cleaned_data["curso_escolar"].strip()
        encaja = FORMATO_CURSO.match(curso)
        if not encaja or int(encaja[2]) != int(encaja[1]) + 1:
            raise forms.ValidationError("Escribe el curso así: 2026-2027.")
        return curso

    def clean_estudiantes(self):
        elegidos = self.cleaned_data["estudiantes"]
        quitados = self.actuales - {e.pk for e in elegidos}
        if quitados:
            nombres = Estudiante.objects.filter(pk__in=quitados).select_related("usuario")
            lista = ", ".join(sorted(e.usuario.get_full_name() for e in nombres))
            raise forms.ValidationError(
                f"Cada estudiante tiene que estar en una clase. Para sacar a {lista}, "
                "añádelo desde su nueva clase."
            )
        return elegidos

    def clean(self):
        datos = super().clean()
        if datos.get("imagen") and not (datos.get("descripcion_imagen") or "").strip():
            self.add_error("descripcion_imagen", "Con imagen, di qué se ve en ella.")
        return datos

    def bloques_de_estudiantes(self):
        """Las casillas por la clase en la que está ahora cada uno, de 6 en 6 (sin
        desplazamiento: cada bloque es una parte del formulario)."""
        bloques = []
        for opcion in self["estudiantes"]:
            grupo = opcion.data["value"].instance.clase.nombre
            if bloques and bloques[-1][0] == grupo and len(bloques[-1][2]) < 6:
                bloques[-1][2].append(opcion)
            else:
                bloques.append((grupo, bool(bloques) and bloques[-1][0] == grupo, [opcion]))
        return bloques


class TutorDeClaseForm(forms.Form):
    """El tutor de todos los estudiantes de la clase (HU-01-04, con la lógica de Vínculos)."""

    tutor = forms.ModelChoiceField(
        label="Tutor de la clase",
        queryset=Usuario.objects.filter(rol=Rol.TUTOR, is_active=True).order_by(
            "first_name", "last_name"
        ),
        empty_label="Elige un tutor",
        error_messages={
            "required": "Elige el tutor de la clase.",
            "invalid_choice": "Elige un tutor de la lista.",
        },
    )

    def __init__(self, *args, actual=None, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        self.fields["tutor"].label_from_instance = lambda u: (
            f"{u.get_full_name()} (actual)" if actual and u.pk == actual.pk else u.get_full_name()
        )
        # El desplegable está dentro del formulario de la clase, pero lo manda el suyo.
        self.fields["tutor"].widget.attrs["form"] = "form-tutor"
        if actual and not self.is_bound:
            self.initial["tutor"] = actual.pk
