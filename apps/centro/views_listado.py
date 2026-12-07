"""HU-05-05 · Listado del comedor en PDF (AGENDA-282, boceto B68). Solo el administrador.

En un archivo aparte de views.py (que es de Javi) para no pisarnos: aquí solo la pantalla con
la vista previa y la descarga. El listado sale de listado.py.
"""

import re
from datetime import date

from django import forms
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.usuarios.permisos import admin_requerido

from . import listado, servicios

DIA = re.compile(r"\d{4}-\d{2}-\d{2}")


class FormDia(forms.Form):
    """El día del listado. Se envía con «Ver» (GET): no cambia nada al elegirlo (WCAG 3.2.2)."""

    dia = forms.DateField(
        label="Día",
        input_formats=["%Y-%m-%d", "%d/%m/%Y"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        error_messages={"required": "Elige el día.", "invalid": "Esa fecha no es válida."},
    )


@admin_requerido
@require_GET
def comedor_listado(request):
    """B68: elegir el día, la vista previa por clase y «Descargar PDF». Sin ?dia, hoy."""
    if "dia" in request.GET:
        form = FormDia(request.GET)
        fecha = form.cleaned_data["dia"] if form.is_valid() else servicios.hoy()
    else:
        fecha = servicios.hoy()
        form = FormDia(initial={"dia": fecha})
    return render(
        request,
        "centro/comedor_listado.html",
        {"form": form, "listado": listado.del_dia(fecha)},
    )


@admin_requerido
@require_GET
def comedor_listado_pdf(request):
    """El PDF de ?dia=AAAA-MM-DD, como adjunto `comedor-AAAA-MM-DD.pdf`."""
    valor = request.GET.get("dia", "")
    try:
        fecha = date.fromisoformat(valor) if DIA.fullmatch(valor) else None
    except ValueError:  # 2026-02-30
        fecha = None
    if fecha is None:
        return HttpResponseBadRequest(
            "Falta el día o no es válido: /centro/comedor/listado/pdf/?dia=AAAA-MM-DD",
            content_type="text/plain; charset=utf-8",
        )
    datos = listado.del_dia(fecha)
    respuesta = HttpResponse(listado.pdf(datos), content_type="application/pdf")
    respuesta["Content-Disposition"] = f'attachment; filename="{datos.nombre_archivo}"'
    return respuesta
