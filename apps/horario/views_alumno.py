"""«Mi horario» que rellena el alumno (sesión con la profesora del 03/12, decisión 0009).

Pantallas del alumno (solo su horario de hoy y solo si su tutor lo tiene así en el perfil):
1. «Mi horario» de hoy, con sus actividades, las tareas y los huecos (views.mi_horario).
2. Al tocar un hueco: elegir la actividad (catálogo con pictogramas y buscador).
3. Elegir cuánto dura, con botones grandes (solo las duraciones que caben).
4. Vuelve a «Mi horario» con la actividad puesta, con su reloj.
Al tocar una actividad suya: cambiarla por otra, cambiar el tiempo o quitarla (con una
ventana que pregunta con botones que dicen lo que hacen, nunca «Sí / No»).

Y la del tutor: el horario que ha rellenado cada alumno hoy, solo para mirar (seguimiento).
"""

from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from apps.agenda.acceso import estudiante_requerido
from apps.comun.buscar import filtrar, texto_buscado
from apps.usuarios.consulta import fecha_en_texto
from apps.usuarios.models import Rol
from apps.usuarios.vinculos import estudiantes_de

from . import del_alumno, servicios
from .models import JORNADA_FIN, JORNADA_INICIO, ActividadDelDia, Asignatura


def _hoy_lectivo():
    """La fecha de hoy si es de lunes a viernes; si no, 404 (no hay horario que rellenar)."""
    hoy = servicios.ahora().date()
    if hoy.weekday() >= 5:
        raise Http404("Hoy no hay clase.")
    return hoy


def _rellena(estudiante):
    """Solo si el tutor tiene puesto que el alumno rellena su horario (decisión 0009)."""
    perfil = getattr(estudiante, "perfil", None)
    if perfil is None or not perfil.rellena_su_horario:
        raise PermissionDenied("Tu horario lo pone tu tutor.")


def _hora(texto):
    """«09:30» → time; None si no es una hora de la jornada."""
    try:
        valor = datetime.strptime(texto or "", "%H:%M").time()
    except ValueError:
        return None
    return valor if JORNADA_INICIO <= valor < JORNADA_FIN else None


def _numero(texto):
    return int(texto) if texto and str(texto).isdigit() else None


def _actividad_de_hoy(request, pk):
    """Una actividad suya de hoy: la de otro alumno o la de otro día no se toca (404)."""
    _rellena(request.estudiante)
    return get_object_or_404(
        ActividadDelDia.objects.select_related("asignatura"),
        pk=pk,
        estudiante=request.estudiante,
        fecha=_hoy_lectivo(),
    )


def _catalogo(request):
    texto = texto_buscado(request)
    todas = Asignatura.objects.order_by("nombre")
    return texto, filtrar(todas, texto, ["nombre"]), todas.exists()


def _a_mi_horario(actividad=None):
    url = reverse("horario:mi_horario")
    return f"{url}?puesta={actividad.pk}" if actividad else url


# --- Poner algo en un hueco ---


@estudiante_requerido
@require_GET
def poner(request):
    """Paso 1: qué actividad va en el hueco que empieza a `inicio`."""
    _rellena(request.estudiante)
    hoy = _hoy_lectivo()
    inicio = _hora(request.GET.get("inicio"))
    hueco = inicio and del_alumno.hueco_que_empieza(request.estudiante, hoy, inicio)
    if not hueco:
        messages.info(request, "Ese hueco ya no está libre.")
        return redirect("horario:mi_horario")
    texto, actividades, hay_catalogo = _catalogo(request)
    return render(
        request,
        "horario/elegir_actividad.html",
        {
            "inicio": inicio,
            "fin": del_alumno.hora(hueco[1]),
            "actividades": actividades,
            "texto": texto,
            "hay_catalogo": hay_catalogo,
            "conserva": QueryDict(f"inicio={inicio:%H:%M}"),
            "sin_buscar": f"{reverse('horario:poner')}?inicio={inicio:%H:%M}",
        },
    )


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def poner_tiempo(request):
    """Paso 2: cuánto dura. Al elegir, se guarda y vuelve a «Mi horario» con ella puesta."""
    _rellena(request.estudiante)
    hoy = _hoy_lectivo()
    datos = request.POST if request.method == "POST" else request.GET
    inicio = _hora(datos.get("inicio"))
    asignatura = Asignatura.objects.filter(pk=_numero(datos.get("actividad"))).first()
    if inicio is None or asignatura is None:
        return redirect("horario:mi_horario")
    error = None
    if request.method == "POST":
        try:
            actividad = del_alumno.poner(
                request.estudiante, hoy, asignatura, inicio, _numero(datos.get("minutos")) or 0
            )
        except servicios.ErrorDeHorario as e:
            error = str(e)
        else:
            messages.success(
                request,
                f"Puesta: {asignatura.nombre}, de {actividad.hora_inicio:%H:%M} "
                f"a {actividad.hora_fin:%H:%M}.",
            )
            return redirect(_a_mi_horario(actividad))
    opciones = del_alumno.duraciones(request.estudiante, hoy, inicio)
    if not opciones:
        messages.info(request, "Ese hueco ya no está libre.")
        return redirect("horario:mi_horario")
    return render(
        request,
        "horario/elegir_tiempo.html",
        {
            "asignatura": asignatura,
            "inicio": inicio,
            "opciones": opciones,
            "error": error,
            "accion": reverse("horario:poner_tiempo"),
            "atras": f"{reverse('horario:poner')}?inicio={inicio:%H:%M}",
            "atras_texto": "Otra actividad",
        },
        status=400 if error else 200,
    )


# --- Una actividad suya: cambiarla o quitarla ---


@estudiante_requerido
@require_GET
def actividad(request, pk):
    """Su actividad, con su reloj, y qué puede hacer con ella."""
    actividad = _actividad_de_hoy(request, pk)
    return render(request, "horario/actividad.html", {"actividad": actividad})


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def cambiar_actividad(request, pk):
    """Otra actividad a las mismas horas: el mismo catálogo; tocar una la cambia."""
    actividad = _actividad_de_hoy(request, pk)
    if request.method == "POST":
        nueva = get_object_or_404(Asignatura, pk=_numero(request.POST.get("actividad")))
        del_alumno.cambiar_actividad(actividad, nueva)
        messages.success(
            request,
            f"Cambiada: {nueva.nombre}, de {actividad.hora_inicio:%H:%M} "
            f"a {actividad.hora_fin:%H:%M}.",
        )
        return redirect(_a_mi_horario(actividad))
    texto, actividades, hay_catalogo = _catalogo(request)
    return render(
        request,
        "horario/elegir_actividad.html",
        {
            "cambiar": actividad,
            "inicio": actividad.hora_inicio,
            "fin": actividad.hora_fin,
            "actividades": actividades.exclude(pk=actividad.asignatura_id),
            "sin_buscar": reverse("horario:cambiar_actividad", args=[actividad.pk]),
            "texto": texto,
            "hay_catalogo": hay_catalogo,
        },
    )


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def cambiar_tiempo(request, pk):
    """Otra duración desde la misma hora: solo las que caben."""
    actividad = _actividad_de_hoy(request, pk)
    error = None
    if request.method == "POST":
        try:
            del_alumno.cambiar_tiempo(actividad, _numero(request.POST.get("minutos")) or 0)
        except servicios.ErrorDeHorario as e:
            error = str(e)
        else:
            messages.success(
                request,
                f"{actividad.asignatura.nombre}: ahora de {actividad.hora_inicio:%H:%M} "
                f"a {actividad.hora_fin:%H:%M}.",
            )
            return redirect(_a_mi_horario(actividad))
    return render(
        request,
        "horario/elegir_tiempo.html",
        {
            "asignatura": actividad.asignatura,
            "actividad": actividad,
            "inicio": actividad.hora_inicio,
            "opciones": del_alumno.duraciones(
                request.estudiante, actividad.fecha, actividad.hora_inicio, sin=actividad
            ),
            "error": error,
            "accion": reverse("horario:cambiar_tiempo", args=[actividad.pk]),
            "atras": reverse("horario:actividad", args=[actividad.pk]),
            "atras_texto": actividad.asignatura.nombre,
        },
        status=400 if error else 200,
    )


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def quitar(request, pk):
    """Quitar una actividad. Con JavaScript se pregunta en una ventana (actividad.html); sin
    él, en esta página. Los botones dicen lo que hacen: «Quitar Música» y «Dejarla»."""
    actividad = _actividad_de_hoy(request, pk)
    if request.method == "POST":
        nombre = del_alumno.quitar(actividad)
        messages.success(request, f"Quitada: {nombre}.")
        return redirect("horario:mi_horario")
    return render(request, "horario/quitar.html", {"actividad": actividad})


# --- El tutor lo ve (seguimiento) ---

ROLES_QUE_LO_VEN = (Rol.TUTOR, Rol.PROFESIONAL)


@login_required
@require_GET
def del_alumno_hoy(request, codigo):
    """El horario que ha rellenado hoy un alumno, solo para mirar (decisión 0009).

    Lo ven su tutor y el profesional que le atiende (los mismos del seguimiento); de los
    demás alumnos, 404 (no se dice que existen).
    """
    if request.user.rol not in ROLES_QUE_LO_VEN:
        raise PermissionDenied("Solo el tutor y el profesional ven el seguimiento.")
    estudiante = get_object_or_404(
        estudiantes_de(request.user).select_related("usuario", "clase", "perfil"),
        codigo_estudiante=codigo.upper(),
    )
    ahora = servicios.ahora()
    hoy = ahora.date()
    bloques = del_alumno.bloques_del_dia(estudiante, hoy, hora_actual=ahora.time())
    perfil = getattr(estudiante, "perfil", None)
    return render(
        request,
        "horario/del_alumno.html",
        {
            "estudiante": estudiante,
            "bloques": bloques,
            "resumen": del_alumno.resumen(estudiante, hoy),
            "rellena": bool(perfil and perfil.rellena_su_horario),
            "lectivo": hoy.weekday() < 5,
            "fecha_texto": fecha_en_texto(hoy),
            "jornada": (JORNADA_INICIO, JORNADA_FIN),
        },
    )
