"""Pantallas de configuración del perfil visual del estudiante (Jorge): HU-04-01.

Boceto: docs/iteracion-1/bocetos/despega_mockup_v3.html, pantalla B52 (Tutor · Perfil visual).
Revisión con la profesora (decisión 0005): el tutor entra por «Alumnos», elige uno y configura
su perfil por categorías, en tarjetas y sin desplazarse; nada se guarda hasta pulsar «Guardar».
"""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import models
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods

from apps.agenda.acceso import estudiante_requerido
from apps.comun.buscar import filtrar
from apps.usuarios.models import Estudiante, Rol

from .forms import PerfilVisualForm
from .models import (
    AJUSTES_DEL_TUTOR,
    CATEGORIAS_PERFIL,
    POSICIONES_OFRECIDAS,
    Perfil,
    alcances_disponibles,
)

# Lo que pregunta «Mi pantalla» al estudiante en cada campo de una categoría con varios
# («Mostrar u ocultar el temporizador»). En las de un solo campo, la pregunta es el nombre de
# la categoría. Los avisos y la baja sobrecarga no están: solo los cambia el tutor (HU-04-05).
PREGUNTAS = {
    "temporizador_visible": "Ver el tiempo al abrir una tarea",
    "puede_ocultar_temporizador": "Poder esconder el tiempo",
}

# HU-04-05: los avisos del temporizador, que solo cambia el tutor (AJUSTES_DEL_TUTOR).
AVISOS = AJUSTES_DEL_TUTOR["avisos"][1]


def _avisos_activos(perfil):
    """Lo que dice la tarjeta «Avisos» del tutor (perfil.js lo cambia al marcar)."""
    activos = sum(bool(getattr(perfil, campo)) for campo in AVISOS)
    return f"{activos} de {len(AVISOS)} activados" if activos else "Ninguno"


def tutor_requerido(vista):
    """Solo un usuario con rol de tutor puede configurar perfiles (HU-04-01)."""

    @wraps(vista)
    @login_required
    def envoltura(request, *args, **kwargs):
        if request.user.rol != Rol.TUTOR:
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura


def _mis_estudiantes(tutor):
    return (
        Estudiante.objects.filter(tutor=tutor, usuario__is_active=True)
        .select_related("usuario", "clase", "perfil")
        .order_by("usuario__first_name", "usuario__last_name")
    )


@tutor_requerido
@require_GET
def elegir_estudiante(request):
    """«Alumnos»: los estudiantes del tutor; al pulsar uno se abre su perfil visual.

    Retrospectiva del 19/11: buscador por nombre, apellidos o código (se aplica al pulsar
    «Buscar», WCAG 3.2.2).
    """
    texto = (request.GET.get("q") or "").strip()[:80]
    estudiantes = _mis_estudiantes(request.user)
    total = estudiantes.count()
    estudiantes = filtrar(
        estudiantes, texto, ["usuario__first_name", "usuario__last_name", "codigo_estudiante"]
    )
    return render(
        request,
        "perfil/estudiantes.html",
        {"estudiantes": estudiantes, "texto": texto, "total": total},
    )


@tutor_requerido
@require_http_methods(["GET", "POST"])
def editar_perfil(request, codigo):
    """B52 · Tutor · Perfil visual de un estudiante (HU-04-01)."""
    estudiante = get_object_or_404(
        _mis_estudiantes(request.user),
        codigo_estudiante=codigo.upper(),
    )
    perfil, _ = Perfil.objects.get_or_create(estudiante=estudiante)

    if request.method == "POST":
        form = PerfilVisualForm(request.POST, instance=perfil)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                f"Perfil visual de {estudiante.usuario.first_name} guardado correctamente.",
            )
            # «Guardar y salir» del aviso de cambios sin guardar: sigue a donde iba el tutor,
            # solo si es una dirección de esta misma web.
            siguiente = request.POST.get("siguiente", "")
            if siguiente and url_has_allowed_host_and_scheme(
                siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(siguiente)
            return redirect("perfil:editar", codigo=estudiante.codigo_estudiante)
    else:
        form = PerfilVisualForm(instance=perfil)

    return render(
        request,
        "perfil/editar.html",
        {
            "estudiante": estudiante,
            "perfil": perfil,
            "form": form,
            "permitidas": form["puede_cambiar"].value() or [],
            "avisos": " ".join(AVISOS),
            "avisos_activos": _avisos_activos(perfil),
            "estudiantes": _mis_estudiantes(request.user),
        },
    )


# --- Visita al colegio (decisión 0008, HU-04-05): el estudiante cambia su propia pantalla ---


def _elecciones(campo):
    """Las opciones que se ofrecen de un campo: «La semana completa», solo con «Mi semana»."""
    if campo == "alcance_agenda":
        return alcances_disponibles()
    if campo == "posicion_botones":
        return POSICIONES_OFRECIDAS  # HU-04-06: solo arriba o abajo
    return Perfil._meta.get_field(campo).choices


def _opciones(perfil, campo):
    """[(valor, texto, elegida)] de un campo del perfil: sus opciones o Sí / No."""
    modelo = Perfil._meta.get_field(campo)
    actual = {
        "alcance_agenda": perfil.alcance_efectivo,
        "posicion_botones": perfil.posicion_efectiva,
    }.get(campo, getattr(perfil, campo, None))
    if isinstance(modelo, models.BooleanField):
        return [("1", "Sí", actual is True), ("0", "No", actual is False)]
    return [(str(valor), texto, valor == actual) for valor, texto in _elecciones(campo)]


def _valor(campo, texto):
    """El valor del campo a partir de lo enviado; ValueError si no es una de sus opciones."""
    modelo = Perfil._meta.get_field(campo)
    if isinstance(modelo, models.BooleanField):
        if texto not in ("1", "0"):
            raise ValueError(texto)
        return texto == "1"
    for valor, _ in _elecciones(campo):
        if str(valor) == texto:
            return valor
    raise ValueError(texto)


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def mi_pantalla(request):
    """El estudiante cambia cómo ve la pantalla, solo en lo que su tutor le permite.

    Primero las categorías permitidas y, al tocar una, sus opciones, cada una pintada como
    quedaría. Tocar una opción la guarda al momento (sin «Guardar»): la pantalla se vuelve a
    pintar ya con el cambio. En el servidor se comprueba que la categoría está permitida y que
    el valor es una de sus opciones; si no, no se cambia nada.
    """
    perfil, _ = Perfil.objects.get_or_create(estudiante=request.estudiante)
    permitidas = perfil.categorias_permitidas()
    if not permitidas:
        raise PermissionDenied("Tu tutor no te ha dejado cambiar tu pantalla.")
    clave = request.POST.get("categoria") or request.GET.get("categoria") or ""
    if clave and clave not in permitidas:
        raise PermissionDenied("Esto lo cambia tu tutor.")

    if request.method == "POST":
        campo = request.POST.get("campo", "")
        if not clave or campo not in CATEGORIAS_PERFIL[clave][1]:
            raise PermissionDenied("Esto lo cambia tu tutor.")
        try:
            valor = _valor(campo, request.POST.get("valor", ""))
        except ValueError:
            return HttpResponseBadRequest("Esa opción no existe.")
        setattr(perfil, campo, valor)
        perfil.save(update_fields=[campo])
        elegida = next((texto for _, texto, si in _opciones(perfil, campo) if si), "")
        messages.success(request, f"Hecho: {elegida}.")
        # Vuelve a la misma categoría y, si las opciones no caben en una pantalla, a la página
        # de la que acaba de elegir: que vea su ✓ sin tener que buscarla.
        return redirect(f"{reverse('perfil:mi_pantalla')}?categoria={clave}&campo={campo}")

    if clave:
        nombre, campos = CATEGORIAS_PERFIL[clave]
        recien = request.GET.get("campo", "")
        grupos = [
            {
                "campo": campo,
                "recien": campo == recien,
                "pregunta": PREGUNTAS.get(campo, nombre) if len(campos) > 1 else nombre,
                "opciones": _opciones(perfil, campo),
            }
            for campo in campos
        ]
        contexto = {"clave": clave, "nombre": nombre, "grupos": grupos}
    else:
        contexto = {
            "categorias": [
                {
                    "clave": c,
                    "nombre": CATEGORIAS_PERFIL[c][0],
                    "actual": next(
                        (
                            texto
                            for _, texto, elegida in _opciones(perfil, CATEGORIAS_PERFIL[c][1][0])
                            if elegida
                        ),
                        "",
                    ),
                }
                for c in permitidas
            ]
        }
    contexto["perfil"] = perfil
    return render(request, "perfil/mi_pantalla.html", contexto)
