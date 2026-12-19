"""Clases desde la app (reunión del 10/12). Dueño: Manu. La lógica está en clases.py.

Antes «Clases» del panel del administrador llevaba a la administración de Django.
"""

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.comun.buscar import texto_buscado

from . import clases
from .forms import ClaseForm, TutorDeClaseForm
from .models import Clase
from .permisos import admin_requerido


def _plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


@admin_requerido
@require_GET
def lista(request):
    """Las clases con su curso, su tutor y cuántos estudiantes tiene, con buscador."""
    texto = texto_buscado(request)
    filas = clases.filas(texto)
    return render(
        request,
        "usuarios/clases.html",
        {"filas": filas, "texto": texto, "hay_clases": Clase.objects.exists()},
    )


def _guardar(request, form, nueva):
    with transaction.atomic():
        clase = form.save()
        movidos = clases.mover_a_la_clase(clase, form.cleaned_data["estudiantes"])
    aviso = f"Clase {clase.nombre} ({clase.curso_escolar}) {'creada' if nueva else 'guardada'}."
    if movidos:
        aviso += f" {_plural(movidos, 'estudiante ha pasado', 'estudiantes han pasado')} a ella."
    messages.success(request, aviso)
    return clase


@admin_requerido
@require_http_methods(["GET", "POST"])
def crear(request):
    form = ClaseForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        clase = _guardar(request, form, nueva=True)
        # Después, en «Editar clase», se le pone el tutor (con sus estudiantes ya dentro).
        return redirect("usuarios:editar_clase", pk=clase.pk)
    return render(request, "usuarios/clase_form.html", {"form": form, "clase": None})


@admin_requerido
@require_http_methods(["GET", "POST"])
def editar(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    form = ClaseForm(request.POST or None, request.FILES or None, instance=clase)
    if request.method == "POST" and form.is_valid():
        _guardar(request, form, nueva=False)
        return redirect("usuarios:lista_clases")
    return render(request, "usuarios/clase_form.html", _contexto_edicion(clase, form))


def _contexto_edicion(clase, form, form_tutor=None):
    actual = clases.tutor_comun(clase)
    estudiantes = clases.estudiantes_de_la_clase(clase)
    return {
        "form": form,
        "clase": clase,
        "form_tutor": form_tutor or TutorDeClaseForm(actual=actual),
        "tutores": clases.tutores_de(estudiantes),
        "n_estudiantes": len(estudiantes),
        "se_puede_eliminar": clases.se_puede_eliminar(clase),
    }


@admin_requerido
@require_POST
def tutor(request, pk):
    """Pone el tutor a todos los estudiantes de la clase. Si alguno ya tenía otro, antes se
    pregunta (HU-01-05), en una página: «Sí, cambiar» manda lo mismo con «confirmado»."""
    clase = get_object_or_404(Clase, pk=pk)
    form_tutor = TutorDeClaseForm(request.POST, actual=clases.tutor_comun(clase))
    if not form_tutor.is_valid():
        contexto = _contexto_edicion(clase, ClaseForm(instance=clase), form_tutor)
        contexto["abrir_tutor"] = True
        return render(request, "usuarios/clase_form.html", contexto)
    nuevo = form_tutor.cleaned_data["tutor"]
    cambio = clases.cambio_de_tutor(clase, nuevo)
    if cambio.pide_confirmar and not request.POST.get("confirmado"):
        return render(
            request, "usuarios/clase_cambiar_tutor.html", {"clase": clase, "cambio": cambio}
        )
    cambiados, tareas = clases.poner_tutor(clase, nuevo)
    if cambiados:
        aviso = (
            f"{nuevo.get_full_name()} es ahora tutor de "
            f"{_plural(cambiados, 'estudiante', 'estudiantes')} de {clase.nombre}."
        )
        if tareas:
            aviso += (
                f" {_plural(tareas, 'tarea ha pasado', 'tareas han pasado')} a {nuevo.first_name}."
            )
    else:
        aviso = f"Todos los estudiantes de {clase.nombre} ya tenían a {nuevo.get_full_name()}."
    messages.success(request, aviso)
    return redirect("usuarios:editar_clase", pk=clase.pk)


@admin_requerido
@require_http_methods(["GET", "POST"])
def eliminar(request, pk):
    """Solo sin estudiantes. Con JavaScript es una ventana en «Editar clase»; esta página es
    la misma pregunta sin él."""
    clase = get_object_or_404(Clase, pk=pk)
    se_puede = clases.se_puede_eliminar(clase)
    if request.method == "POST" and se_puede:
        nombre = f"{clase.nombre} ({clase.curso_escolar})"
        clase.delete()
        messages.success(request, f"Clase {nombre} eliminada.")
        return redirect("usuarios:lista_clases")
    return render(
        request,
        "usuarios/clase_eliminar.html",
        {
            "clase": clase,
            "se_puede": se_puede,
            "casillas": clases.casillas_de_horario(clase),
            "volver": reverse("usuarios:editar_clase", args=[clase.pk]),
        },
    )
