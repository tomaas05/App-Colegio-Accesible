"""Formulario del perfil del estudiante (HU-04-01, HU-04-02, HU-07-01)."""

from django import forms

from .models import (
    CATEGORIAS_PERFIL,
    POSICIONES_OFRECIDAS,
    AlcanceAgenda,
    ContenidoBotones,
    HorarioDelDia,
    MaxTarjetas,
    MuestraHora,
    Perfil,
    PosicionBotones,
    TipoAvisoTiempo,
    TipoTemporizador,
    alcances_disponibles,
)


class PerfilVisualForm(forms.ModelForm):
    # Visita al colegio (decisión 0008, HU-04-05): qué categorías puede cambiar el propio
    # estudiante. Una casilla en cada categoría; «Permitir todo» y «No permitir nada»
    # (name="permisos", value="todos" o "ninguno") las marcan o desmarcan todas.
    puede_cambiar = forms.MultipleChoiceField(
        label="Qué puede cambiar el estudiante",
        choices=[(clave, nombre) for clave, (nombre, _) in CATEGORIAS_PERFIL.items()],
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = Perfil
        fields = [
            "tema",
            "paleta",
            "tipo_letra",
            "tamano_letra",
            "tamano_botones",
            "contenido_botones",
            "posicion_botones",
            "alcance_agenda",
            "max_tarjetas",
            "muestra_hora",
            "horario_del_dia",
            "tipo_temporizador",
            "tipo_aviso",
            "temporizador_visible",
            "puede_ocultar_temporizador",
            "aviso_5_min",
            "aviso_1_min",
            "aviso_antes_de_empezar",
            "sonidos_activos",
            "baja_sobrecarga_sensorial",
            "usa_lector_pantalla",
            "puede_cambiar",
        ]
        widgets = {
            "tema": forms.RadioSelect,
            "paleta": forms.RadioSelect,
            "tipo_letra": forms.RadioSelect,
            "tamano_letra": forms.RadioSelect,
            "tamano_botones": forms.RadioSelect,
            "contenido_botones": forms.RadioSelect,
            "posicion_botones": forms.RadioSelect,
            "alcance_agenda": forms.RadioSelect,
            "max_tarjetas": forms.RadioSelect,
            "muestra_hora": forms.RadioSelect,
            "horario_del_dia": forms.RadioSelect,
            "tipo_temporizador": forms.RadioSelect,
            "tipo_aviso": forms.RadioSelect,
        }

    def clean_puede_cambiar(self):
        permisos = self.data.get("permisos")
        if permisos == "todos":
            return list(CATEGORIAS_PERFIL)
        if permisos == "ninguno":
            return []
        elegidas = set(self.cleaned_data.get("puede_cambiar") or [])
        return [clave for clave in CATEGORIAS_PERFIL if clave in elegidas]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in (
            "contenido_botones",
            "posicion_botones",
            "alcance_agenda",
            "max_tarjetas",
            "muestra_hora",
            "horario_del_dia",
            "tipo_temporizador",
            "tipo_aviso",
        ):
            self.fields[campo].required = False
        # HU-04-06: solo arriba o abajo; quien tenía izquierda o derecha ve la que le toca.
        self.fields["posicion_botones"].choices = POSICIONES_OFRECIDAS
        if self.instance and self.instance.pk:
            self.initial["posicion_botones"] = self.instance.posicion_efectiva
        # «La semana completa» solo si «Mi semana» está activa; si no, quien la tenía ve
        # elegido «Todo el día», que es lo que ve (revisión del 01/12).
        self.fields["alcance_agenda"].choices = alcances_disponibles()
        if self.instance and self.instance.pk:
            self.initial["alcance_agenda"] = self.instance.alcance_efectivo

    def clean_posicion_botones(self):
        valor = self.cleaned_data.get("posicion_botones")
        if valor:
            return valor
        if self.instance and self.instance.pk and self.instance.posicion_botones:
            return self.instance.posicion_botones
        return PosicionBotones.ABAJO

    def clean_contenido_botones(self):
        valor = self.cleaned_data.get("contenido_botones")
        if valor:
            return valor
        if self.instance and self.instance.pk and self.instance.contenido_botones:
            return self.instance.contenido_botones
        return ContenidoBotones.AMBOS

    def clean_alcance_agenda(self):
        valor = self.cleaned_data.get("alcance_agenda")
        if valor:
            return valor
        if self.instance and self.instance.pk and self.instance.alcance_agenda:
            return self.instance.alcance_agenda
        return AlcanceAgenda.SEMANA

    def clean_max_tarjetas(self):
        valor = self.cleaned_data.get("max_tarjetas")
        if valor:
            return valor
        if self.instance and self.instance.pk and self.instance.max_tarjetas:
            return self.instance.max_tarjetas
        return MaxTarjetas.TRES

    def clean_muestra_hora(self):
        valor = self.cleaned_data.get("muestra_hora")
        if valor:
            return valor
        if self.instance and self.instance.pk and self.instance.muestra_hora:
            return self.instance.muestra_hora
        return MuestraHora.RELOJ

    def clean_horario_del_dia(self):
        valor = self.cleaned_data.get("horario_del_dia")
        if valor:
            return valor
        if self.instance and self.instance.pk and self.instance.horario_del_dia:
            return self.instance.horario_del_dia
        return HorarioDelDia.ALUMNO

    def clean_tipo_temporizador(self):
        valor = self.cleaned_data.get("tipo_temporizador")
        if valor:
            return valor
        if self.instance and self.instance.pk and self.instance.tipo_temporizador:
            return self.instance.tipo_temporizador
        return TipoTemporizador.LINEAL

    def clean_tipo_aviso(self):
        valor = self.cleaned_data.get("tipo_aviso")
        if valor:
            return valor
        if self.instance and self.instance.pk and self.instance.tipo_aviso:
            return self.instance.tipo_aviso
        return TipoAvisoTiempo.VISUAL_SONIDO

    def clean_temporizador_visible(self):
        if (
            self.data
            and "tipo_temporizador" not in self.data
            and "temporizador_visible" not in self.data
        ):
            if self.instance and self.instance.pk:
                return self.instance.temporizador_visible
            return True
        return bool(self.cleaned_data.get("temporizador_visible"))

    def _limpiar_booleano_por_defecto_true(self, nombre_campo):
        if self.data and "tipo_temporizador" not in self.data and nombre_campo not in self.data:
            if self.instance and self.instance.pk:
                return getattr(self.instance, nombre_campo)
            return True
        return bool(self.cleaned_data.get(nombre_campo))

    def clean_aviso_5_min(self):
        return self._limpiar_booleano_por_defecto_true("aviso_5_min")

    def clean_aviso_1_min(self):
        return self._limpiar_booleano_por_defecto_true("aviso_1_min")

    def clean_aviso_antes_de_empezar(self):
        return self._limpiar_booleano_por_defecto_true("aviso_antes_de_empezar")

    def clean_sonidos_activos(self):
        return self._limpiar_booleano_por_defecto_true("sonidos_activos")
