"""HU-06-01 · Expresar cómo me siento (Manu). Pantallas del estudiante (B09).

Decisión 0010. Después de «Terminar» la agenda trae aquí (`agenda.views.terminar`, el único
cambio en la app de Tomás). Al elegir una cara o «No responder» se sigue igual: el «¡Bravo!»
de la tarea y, si era lo último del día, antes «¿Cómo ha ido el día?». Nunca hay «¿Seguro?»,
avisos ni notificaciones (PA5).
"""

from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.agenda import servicios as agenda
from apps.agenda.acceso import estudiante_requerido
from apps.agenda.models import EstadoEjecucion
from apps.tareas.models import Asignacion
from apps.usuarios.consulta import MESES

from . import emociones


def _despues_de_la_tarea(request, pk, ahora):
    if emociones.hay_que_preguntar_el_dia(request.estudiante, ahora, request.session):
        return redirect(reverse("seguimiento:emocion_dia") + f"?bravo={pk}")
    return redirect("agenda:bravo", pk=pk)


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def de_la_tarea(request, pk):
    """B09 · ¿Cómo te has sentido? Al terminar una tarea (PA1, PA3 y PA4).

    `pk` es la asignación, como en la agenda. Si no es suya o no toca hoy, 404; si no está
    hecha, vuelve a la tarea. Se pregunta una vez: tras contestar o «No responder», sigue.
    """
    ahora = agenda.ahora()
    try:
        t = agenda.tarea_del_dia(request.estudiante, pk, ahora)
    except Asignacion.DoesNotExist:
        raise Http404 from None
    if t.estado != EstadoEjecucion.HECHA:
        return redirect("agenda:detalle", pk=pk)
    ya_preguntada = emociones.tarea_ya_preguntada(t.ejecucion, request.session)
    if request.method == "POST":
        if not ya_preguntada:
            emociones.guardar_de_la_tarea(
                t.ejecucion, request.POST.get("emocion"), ahora, request.session
            )
        return _despues_de_la_tarea(request, pk, ahora)
    if ya_preguntada:
        return _despues_de_la_tarea(request, pk, ahora)
    return render(
        request,
        "seguimiento/como_me_siento.html",
        {
            "pregunta": "¿Cómo te has sentido?",
            "t": t,
            "opciones": emociones.opciones(),
            "no_responder": emociones.NO_RESPONDER,
            "estudiante": request.estudiante,
        },
    )


def _despues_del_dia(request):
    """A dónde sigue: el «¡Bravo!» de la última tarea, «Tareas de hoy» o el inicio."""
    bravo = request.GET.get("bravo", "")
    if bravo.isdigit():
        return reverse("agenda:bravo", args=[int(bravo)])
    if request.GET.get("volver") == "tareas":
        return reverse("agenda:dia")
    return reverse("horario:inicio")


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def del_dia(request):
    """B09 · ¿Cómo ha ido el día? (PA2, PA3 y PA4). Solo un día lectivo en el que ya no le
    queda nada por hacer, y una vez: si ya ha contestado o ha pulsado «No responder», sigue."""
    ahora = agenda.ahora()
    despues = _despues_del_dia(request)
    if not emociones.hay_que_preguntar_el_dia(request.estudiante, ahora, request.session):
        return redirect(despues)
    if request.method == "POST":
        emociones.guardar_del_dia(
            request.estudiante, request.POST.get("emocion"), ahora, request.session
        )
        return redirect(despues)
    return render(
        request,
        "seguimiento/como_me_siento.html",
        {
            "pregunta": "¿Cómo ha ido el día?",
            # B09: «Hoy, jueves 3 de diciembre».
            "fecha_texto": f"{agenda.titulo_de_hoy(ahora)} {ahora.day} de {MESES[ahora.month - 1]}",
            "opciones": emociones.opciones(),
            "no_responder": emociones.NO_RESPONDER,
            "estudiante": request.estudiante,
        },
    )
