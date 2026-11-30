"""Pantallas del horario escolar (HU-03-11, Javi).

B37 · Horario escolar (administrador): elegir clase, ver su horario en una tabla y
poner o quitar asignaturas por día y franja.
Mi horario (estudiante): el horario de su clase día a día, con imagen y nombre.
Boceto: docs/iteracion-1/bocetos/despega_mockup_v3.html.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from apps.agenda.acceso import estudiante_requerido
from apps.usuarios.models import Clase, Rol

from . import servicios
from .models import Asignatura, DiaLectivo, Franja


def _numero(valor):
    return int(valor) if valor and str(valor).isdigit() else None


@login_required
@require_http_methods(["GET", "POST"])
def cargar_horario(request):
    """B37 · Horario escolar de una clase (PA1, PA2, PA3 y PA4). Solo el administrador.

    Un día cada vez (?dia=1…5; por defecto hoy o el lunes), con todas sus franjas: se elige
    el día con L, M, X, J y V, como en «Mi horario» (acta del 19/11).
    """
    if request.user.rol != Rol.ADMINISTRADOR:
        raise PermissionDenied("Solo el administrador carga el horario escolar.")

    clases = Clase.objects.order_by("nombre")
    datos = request.POST if request.method == "POST" else request.GET
    clase = clases.filter(pk=_numero(datos.get("clase"))).first() or clases.first()
    hoy = timezone.localdate().isoweekday()
    dia_visto = servicios.dia_por_defecto(_numero(datos.get("dia")), hoy)
    error = None
    elegido = {}

    if request.method == "POST" and clase:
        dia = _numero(request.POST.get("dia"))
        franja = Franja.objects.filter(pk=_numero(request.POST.get("franja"))).first()
        if dia in DiaLectivo.values:
            dia_visto = dia  # después de poner o quitar se ve el día en el que se ha hecho
        volver = f"{reverse('horario:cargar')}?clase={clase.pk}&dia={dia_visto}"
        if dia not in DiaLectivo.values or franja is None:
            error = "Elige un día de lunes a viernes y una franja."
        elif "quitar" in request.POST:
            asignatura = servicios.quitar(clase, dia, franja)
            if asignatura:
                messages.success(request, f"Quitada «{asignatura.nombre}».")
            return redirect(volver)
        else:
            asignatura = Asignatura.objects.filter(
                pk=_numero(request.POST.get("asignatura"))
            ).first()
            elegido = {"dia": dia, "franja": franja.pk, "asignatura": asignatura and asignatura.pk}
            if asignatura is None:
                error = "Elige una asignatura o un taller."
            else:
                try:
                    casilla = servicios.poner(clase, dia, franja, asignatura)
                except servicios.ErrorDeHorario as e:
                    error = str(e)
                else:
                    messages.success(request, f"Guardado: {servicios.texto_de(casilla)}.")
                    return redirect(volver)

    return render(
        request,
        "horario/cargar.html",
        {
            "clases": clases,
            "clase": clase,
            "dia": DiaLectivo(dia_visto),
            "hoy": hoy,
            "franjas_del_dia": servicios.franjas_del_dia(clase, dia_visto) if clase else [],
            "dias": servicios.dias(),
            "franjas": Franja.objects.order_by("orden"),
            "asignaturas": Asignatura.objects.order_by("nombre"),
            "error": error,
            "elegido": elegido,
        },
        status=400 if error else 200,
    )


@estudiante_requerido
@require_GET
def mi_horario(request):
    """El estudiante ve el horario de su clase (PA1 y PA4), en dos pantallas (sesión con el
    colegio): sin ?dia, los días de lunes a viernes, solo con su forma (es donde entra al
    iniciar sesión); con ?dia=1…5, el horario de ese día.
    """
    ahora = servicios.ahora()
    hoy = ahora.isoweekday()
    dia = _numero(request.GET.get("dia"))
    if dia not in DiaLectivo.values:
        return render(
            request,
            "horario/mi_horario_dias.html",
            {"dias": servicios.dias(), "hoy": hoy},
        )
    clase = request.estudiante.clase
    es_hoy = dia == hoy
    casillas = list(servicios.del_dia(clase, dia))
    # Hoy, cada clase sabe si ya ha pasado, si es ahora o si viene después; se destaca la de
    # ahora o, si no hay, la siguiente, y la línea se abre por ella (o por la última si el
    # día ya ha acabado). Otro día, una frase dice por dónde vamos.
    if es_hoy:
        filas = servicios.momentos(casillas, ahora.time())
    else:
        filas = [(c, "") for c in casillas]
    destacada, como = servicios.destacada(filas) if es_hoy else (None, "")
    perfil = getattr(request.estudiante, "perfil", None)
    return render(
        request,
        "horario/mi_horario.html",
        {
            "clase": clase,
            "dia": DiaLectivo(dia),
            "es_hoy": es_hoy,
            "hoy": hoy,
            "casillas": casillas,
            "filas": filas,
            "destacada": destacada,
            "como_destacada": como,
            "inicio": servicios.inicio_de_pagina(filas) if es_hoy else None,
            "maximo": perfil.max_tarjetas if perfil else 3,
            "donde_estamos": "" if es_hoy else servicios.donde_estamos(dia, hoy),
            "ahora": ahora,
        },
    )
