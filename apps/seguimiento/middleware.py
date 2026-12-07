"""HU-06-01 · «¿Cómo ha ido el día?» al volver a las pantallas de hoy (Manu, decisión 0010).

Si el estudiante no llegó a terminar la última tarea (se le pasó la hora, no la pudo hacer…),
nadie le ha preguntado por el día. Cuando ya no le queda nada por hacer hoy, al abrir su
inicio o «Tareas de hoy» sale antes «¿Cómo ha ido el día?», hasta que conteste o pulse «No
responder». Así no hay que tocar esas vistas (de Javi y de Tomás).
"""

from django.shortcuts import redirect
from django.urls import reverse

from apps.agenda import servicios as agenda

from . import emociones

# Las pantallas de hoy del estudiante y a dónde vuelve después de contestar.
PANTALLAS_DE_HOY = {"horario:inicio": "", "agenda:dia": "tareas"}


class PreguntarComoHaIdoElDia:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, vista, args, kwargs):
        if request.method != "GET" or getattr(request, "htmx", False):
            return None
        coincidencia = request.resolver_match
        nombre = coincidencia.view_name if coincidencia else ""
        if nombre not in PANTALLAS_DE_HOY or not request.user.is_authenticated:
            return None
        estudiante = getattr(request.user, "estudiante", None)
        if estudiante is None:
            return None
        if not emociones.hay_que_preguntar_el_dia(estudiante, agenda.ahora(), request.session):
            return None
        volver = PANTALLAS_DE_HOY[nombre]
        return redirect(
            reverse("seguimiento:emocion_dia") + (f"?volver={volver}" if volver else "")
        )
