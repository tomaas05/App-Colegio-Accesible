"""Pantallas del horario escolar (HU-03-11, Javi).

B37 · Horario escolar (administrador): elegir clase, ver su horario en una tabla y
poner o quitar asignaturas por día y franja.
Mi horario (estudiante): el horario de su clase día a día, con imagen y nombre.
Boceto: docs/iteracion-1/bocetos/despega_mockup_v3.html.
"""

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from apps.agenda.acceso import estudiante_requerido
from apps.comun.models import pendientes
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
def inicio(request):
    """Pantalla de inicio del estudiante (visita al colegio, decisión 0008).

    Los días de lunes a viernes de esta semana, solo con su forma y su color (los conocen sin
    leer), uno al lado de otro y hoy bien distinto. Al tocar uno se abre «Mi horario» de ese
    día. En fin de semana, la semana que viene. Si le han cambiado una tarea, primero el aviso
    (lo enseña la agenda, como siempre).
    """
    if pendientes(request.user).exists():
        return redirect("agenda:dia")
    hoy = servicios.ahora().date()
    lunes = hoy - timedelta(days=hoy.weekday())
    if hoy.weekday() >= 5:
        lunes += timedelta(days=7)
    dias = [
        {
            "numero": numero,
            "nombre": nombre,
            "fecha": lunes + timedelta(days=numero - 1),
            "es_hoy": lunes + timedelta(days=numero - 1) == hoy,
        }
        for numero, nombre in servicios.dias()
    ]
    perfil = getattr(request.estudiante, "perfil", None)
    return render(
        request,
        "horario/inicio.html",
        {
            "dias": dias,
            "fin_de_semana": hoy.weekday() >= 5,
            "puede_personalizar": bool(getattr(perfil, "puede_cambiar", None)),
        },
    )


@estudiante_requerido
@require_GET
def mi_horario(request):
    """El estudiante ve el horario de su clase (PA1 y PA4), un día cada vez.

    Por defecto, hoy (o el lunes si es fin de semana); ?dia=1…5 para otro día.
    """
    ahora = servicios.ahora()
    hoy = ahora.isoweekday()
    dia = servicios.dia_por_defecto(_numero(request.GET.get("dia")), hoy)
    clase = request.estudiante.clase
    es_hoy = dia == hoy
    casillas = list(servicios.del_dia(clase, dia))
    # Retrospectiva del 19/11: que se sepa por dónde vamos. Hoy, cada clase dice si ya ha
    # pasado, si es ahora o si viene después (y la flecha «Ahora» avanza); otro día, una frase.
    if es_hoy:
        filas = servicios.momentos(casillas, ahora.time())
    else:
        filas = [(c, "") for c in casillas]
    inicio = next((c for c, m in filas if m in ("ahora", "despues")), None)
    # Con el día ya acabado, se abre por la última clase, la más cercana a ahora (de la rama
    # de Tomás, sesión con el colegio).
    if es_hoy and inicio is None and filas and all(m == "pasada" for _, m in filas):
        inicio = filas[-1][0]
    # Decisión 0008: solo la siguiente dice «Después» (no todas las que faltan): menos texto.
    siguiente = next((c for c, m in filas if m == "despues"), None)
    # Como en «Tareas de hoy», no más clases a la vez que el máximo de su perfil (por defecto,
    # 3: «muchas menos cosas por defecto», sesión con el colegio).
    perfil = getattr(request.estudiante, "perfil", None)
    return render(
        request,
        "horario/mi_horario.html",
        {
            "clase": clase,
            "dia": DiaLectivo(dia),
            "es_hoy": es_hoy,
            "hoy": hoy,
            "dias": servicios.dias(),
            "casillas": casillas,
            "filas": filas,
            "inicio": inicio,
            "siguiente": siguiente,
            "maximo": perfil.max_tarjetas if perfil else 3,
            "donde_estamos": "" if es_hoy else servicios.donde_estamos(dia, hoy),
            "donde_corto": "" if es_hoy else servicios.donde_estamos_corto(dia, hoy),
            "ahora": ahora,
        },
    )
