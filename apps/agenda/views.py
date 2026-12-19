"""Pantallas de la agenda del estudiante (Tomás): HU-02-01 a HU-02-04, HU-02-06, HU-02-07
y HU-07-04. HU-02-05: Javi.

Bocetos: docs/iteracion-1/bocetos/despega_mockup_v3.html, pantallas B06 (Tareas de hoy),
B07 (Tarea, también los pasos), B08 (¿Has terminado? / ¿No puedes hacerla?), B11 (plan B)
y B30 (semana).
"""

from datetime import date

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.centro import visitas
from apps.centro.models import ComedorDelDia
from apps.comun.models import Notificacion, TipoAviso, avisar, pendientes
from apps.perfil.models import Paleta, TipoAvisoTiempo
from apps.perfil.templatetags.temporizador import SONIDO_AVISO_WAV
from apps.tareas import planificacion
from apps.tareas.models import Asignacion, Paso, Tarea
from apps.tareas.permisos import tiene_permiso_ocio

from . import servicios
from .acceso import estudiante_requerido


def _usa_lector(estudiante):
    perfil = getattr(estudiante, "perfil", None)
    return bool(perfil and perfil.usa_lector_pantalla)


# Visita al colegio (decisión 0008): «Mi semana» tenía demasiada información para los niños y
# se retira de momento. El código y sus pruebas se quedan: para volver a ponerla, True (y el
# botón en agenda/dia.html). Mientras, sus direcciones llevan al inicio del estudiante.
SEMANA_ACTIVA = False


def _puede_ver_semana(estudiante):
    perfil = getattr(estudiante, "perfil", None)
    alcance = getattr(perfil, "alcance_agenda", "semana") if perfil else "semana"
    return alcance == "semana"


@estudiante_requerido
@require_GET
def dia(request):
    """HU-02-01. Ver mi agenda del día (B06).

    Si le han cambiado o cancelado una tarea (HU-03-04 y HU-03-05), antes ve el aviso: uno
    por pantalla, con el pictograma de la tarea y «Entendido» (ver `aviso_visto`).
    """
    ahora = servicios.ahora()
    aviso_pendiente = pendientes(request.user).first()
    if aviso_pendiente:
        return render(
            request,
            "agenda/aviso_cambio.html",
            {
                "aviso": aviso_pendiente,
                "quedan": pendientes(request.user).count() - 1,
                "estudiante": request.estudiante,
            },
        )
    return render(
        request,
        "agenda/dia.html",
        {
            "estudiante": request.estudiante,
            "agenda": servicios.agenda_del_dia(request.estudiante, ahora),
            "ahora": ahora,
            "titulo": servicios.titulo_de_hoy(ahora),
            "puede_crear_ocio": tiene_permiso_ocio(request.estudiante),
        },
    )


@estudiante_requerido
@require_POST
def aviso_visto(request, pk):
    """«Entendido» en un aviso de cambio: queda registrado que lo ha visto (HU-07-05, PA4) y
    vuelve a la agenda, que enseña el siguiente aviso si hay más. Si lo ha visto en la ventana
    de otra pantalla (`_aviso_cambio.html`), vuelve a esa pantalla (`volver`)."""
    aviso = get_object_or_404(Notificacion, pk=pk, destinatario=request.user)
    aviso.marcar_vista()
    # HU-07-04: si un adulto ha dicho que hoy no se puede hacer una tarea con plan B, de
    # aquí se va directo a elegir otra cosa.
    if aviso.tipo == TipoAviso.NO_SE_PUEDE and aviso.tarea_id:
        agenda = servicios.agenda_del_dia(request.estudiante)
        for t in agenda.tareas:
            if t.tarea_original.pk == aviso.tarea_id and t.debe_elegir_plan_b:
                return redirect("agenda:plan_b", pk=t.asignacion.pk)
    volver = request.POST.get("volver", "")
    if volver.startswith("/") and url_has_allowed_host_and_scheme(
        volver, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(volver)
    return redirect("agenda:dia")


@estudiante_requerido
@require_GET
def aviso_cambio(request):
    """HU-07-05 (PA1). Si un adulto le ha cambiado o cancelado una tarea, lo ve en la pantalla
    en la que esté, no solo al abrir «Tareas de hoy». Lo pide HTMX desde todas las pantallas
    del alumno (base.html) al cargar y cada 30 s.

    Responde 204 (HTMX no toca nada) si no hay avisos sin ver. Si hay, la ventana con el
    primero: el pictograma de la tarea, una frase con lo que cambia y qué hará en su lugar
    (PA2, PA3) y «Entendido», que lo deja apuntado (PA4) y vuelve a la misma pantalla.
    """
    aviso = pendientes(request.user).first()
    if aviso is None:
        return HttpResponse(status=204)
    return render(
        request,
        "agenda/_aviso_cambio.html",
        {
            "aviso": aviso,
            "quedan": pendientes(request.user).count() - 1,
            "volver": request.GET.get("volver", ""),
        },
    )


@estudiante_requerido
@require_GET
def detalle(request, pk):
    """HU-02-02. Una tarea con su descripción, sus pasos, «Antes» y «Después» (B07)."""
    ahora = servicios.ahora()
    agenda = servicios.agenda_del_dia(request.estudiante, ahora)
    try:
        t, antes, despues = servicios.con_contexto(agenda, pk)
    except Asignacion.DoesNotExist:
        raise Http404 from None
    return render(
        request,
        "agenda/tarea.html",
        {
            "t": t,
            "antes": antes,
            "despues": despues,
            "agenda": agenda,
            "ahora": ahora,
            "estudiante": request.estudiante,
            "perfil": getattr(request.estudiante, "perfil", None),
            # Con lector de pantalla la app no pone su propia voz (para no solaparse).
            "ofrecer_voz": not _usa_lector(request.estudiante),
            # HU-05-08: en la tarea «Visita guiada» del embajador, ir a las aulas.
            "visita": _visita_de_la_tarea(t),
        },
    )


# --- HU-05-08 · Consultar las aulas de mi visita (boceto B65) ------------------------------
# Las visitas y sus aulas las crea el administrador (HU-05-07, Javi). Aquí solo se leen, con
# la API que deja Javi en apps/centro/visitas.py: visita_de() y aulas_de().


def _visita_de_la_tarea(t):
    """La visita que guía el estudiante en esta tarea de hoy, o None.

    Si la ha cambiado por una del plan B o se ha cancelado, ya no hay aulas que enseñar.
    """
    if t.es_plan_b or t.cancelada:
        return None
    return visitas.visita_de(t.asignacion)


def _visita_de_hoy(request, pk):
    """La tarea «Visita guiada» de hoy del estudiante, su visita y sus aulas (404 si no)."""
    try:
        t = servicios.tarea_del_dia(request.estudiante, pk)
    except Asignacion.DoesNotExist:
        raise Http404 from None
    visita = _visita_de_la_tarea(t)
    aulas = visitas.aulas_de(visita) if visita else []
    # PA3: una visita sin aulas no se enseña (no aparece en su agenda: ver servicios).
    if not aulas:
        raise Http404
    return t, visita, aulas


@estudiante_requerido
@require_GET
def visita_aulas(request, pk):
    """PA1: las aulas de mi visita, en el orden del recorrido (B65, la rejilla)."""
    t, visita, aulas = _visita_de_hoy(request, pk)
    return render(
        request,
        "agenda/visita_aulas.html",
        {"t": t, "visita": visita, "aulas": aulas, "estudiante": request.estudiante},
    )


@estudiante_requerido
@require_GET
def visita_aula(request, pk, aula_pk):
    """PA2: un aula de mi visita con su nombre y su descripción, y «Escuchar» (B65)."""
    t, visita, aulas = _visita_de_hoy(request, pk)
    numero = next((i for i, a in enumerate(aulas, start=1) if a.pk == aula_pk), None)
    if numero is None:
        raise Http404  # no es un aula de esta visita
    aula = aulas[numero - 1]
    return render(
        request,
        "agenda/visita_aula.html",
        {
            "t": t,
            "aula": aula,
            "numero": numero,
            "total": len(aulas),
            "estudiante": request.estudiante,
            "ofrecer_voz": not _usa_lector(request.estudiante),
        },
    )


@estudiante_requerido
@require_GET
def aviso(request):
    """Aviso de la siguiente tarea al pie (RF2.10.1). Lo pide HTMX cada 30 s.

    `mostrado` es la asignación que ya se ve (0 = ninguna). Si no ha cambiado responde
    204 y HTMX no toca nada: así el lector de pantalla no repite el aviso.

    Si mientras tanto un adulto le ha cambiado o cancelado una tarea (HU-03-04, HU-03-05),
    se vuelve a cargar la agenda, que enseña primero ese aviso.
    """
    if pendientes(request.user).exists():
        respuesta = HttpResponse(status=200)
        respuesta["HX-Redirect"] = reverse("agenda:dia")
        return respuesta
    agenda = servicios.agenda_del_dia(request.estudiante)
    actual = agenda.aviso.asignacion.pk if agenda.aviso else 0
    if request.GET.get("mostrado") == str(actual):
        return HttpResponse(status=204)
    return render(request, "agenda/_aviso_siguiente.html", {"agenda": agenda})


# Las tareas de las que ya se ha avisado 5 minutos antes («pk:fecha»), para no repetirlo.
SESION_AVISOS_PREVIOS = "avisos_previos"


@estudiante_requerido
@require_GET
def aviso_previo(request):
    """Decisión 0009 (C): «En 5 minutos: <tarea>». Lo pide HTMX desde todas las pantallas
    del alumno (base.html) al cargar y cada 30 s.

    Responde 204 (HTMX no toca nada) si el tutor lo ha quitado del perfil o si no hay nada que
    avisar. Si hay, se apunta en la sesión en cuanto se enseña: nunca sale dos veces, ni al
    recargar ni en otra pantalla. `abierta` es la tarea que tiene abierta: de esa no se avisa.
    """
    perfil = getattr(request.estudiante, "perfil", None)
    if perfil is None or not perfil.aviso_antes_de_empezar:
        return HttpResponse(status=204)
    abierta = request.GET.get("abierta", "")
    hoy = servicios.ahora().date().isoformat()
    # Solo se guardan las de hoy: la lista no crece de un día para otro.
    ya = [c for c in request.session.get(SESION_AVISOS_PREVIOS, []) if c.endswith(f":{hoy}")]
    t = servicios.tarea_que_va_a_empezar(
        request.estudiante,
        ya_avisadas=ya,
        abierta=int(abierta) if abierta.isdigit() else None,
    )
    if t is None:
        return HttpResponse(status=204)
    request.session[SESION_AVISOS_PREVIOS] = [*ya, servicios.clave_aviso_previo(t)]
    # Como los avisos del temporizador (HU-07-06): según tipo_aviso y sin baja sobrecarga
    # sensorial (ni la paleta suave, que la acompaña).
    tipo_aviso = getattr(perfil, "tipo_aviso", None) or TipoAvisoTiempo.VISUAL_SONIDO
    silencio = perfil.baja_sobrecarga_sensorial or perfil.paleta == Paleta.SUAVE
    sonido = tipo_aviso == TipoAvisoTiempo.VISUAL_SONIDO and perfil.sonidos_activos and not silencio
    voz = (
        tipo_aviso == TipoAvisoTiempo.VISUAL_VOZ and not silencio and not perfil.usa_lector_pantalla
    )
    return render(
        request,
        "agenda/_aviso_previo.html",
        {
            "t": t,
            "minutos": servicios.minutos_para_empezar(t),
            "tipo_aviso": tipo_aviso,
            "sonido": sonido,
            "voz": voz,
            "sonido_uri": SONIDO_AVISO_WAV,
        },
    )


@estudiante_requerido
@require_POST
def empezar(request, pk):
    """HU-02-03. Confirmar el inicio de una tarea."""
    try:
        ejecucion = servicios.empezar(request.estudiante, pk)
    except Asignacion.DoesNotExist:
        raise Http404 from None
    except servicios.ErrorDeAgenda as error:
        messages.error(request, str(error))
        return redirect("agenda:detalle", pk=pk)
    # Reunión del 10/12 (HU-05-04): al empezar la tarea «Comedor», directamente a anotar
    # quién come. Desde allí, «Volver a la tarea» lleva a «Terminar» y «No puedo hacerla».
    # Si ha elegido un plan B, lo que empieza es otra tarea: se queda en ella.
    if not ejecucion.plan_b_id and ComedorDelDia.objects.filter(asignacion_id=pk).exists():
        return redirect("centro:comedor_hoy")
    return redirect("agenda:detalle", pk=pk)


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def terminar(request, pk):
    """HU-02-04. POST registra el fin.

    La confirmación (B08) es un <dialog> en la pantalla de la tarea (RF2.5.1). Este GET
    es la misma pregunta en una página, para cuando el navegador no tiene JavaScript.
    """
    try:
        t = servicios.tarea_del_dia(request.estudiante, pk)
    except Asignacion.DoesNotExist:
        raise Http404 from None
    if request.method == "POST":
        try:
            servicios.terminar(request.estudiante, pk)
        except servicios.ErrorDeAgenda as error:
            messages.error(request, str(error))
            return redirect("agenda:detalle", pk=pk)
        # HU-06-01 (Manu, decisión 0010): antes, «¿Cómo te has sentido?» (B09); al contestar
        # o al pulsar «No responder» sigue al «¡Bravo!» de la retrospectiva del 19/11.
        return redirect("seguimiento:emocion_tarea", pk=pk)
    if not t.puede_terminar:
        if t.en_curso:
            messages.error(request, "Todavía te faltan pasos por hacer.")
        return redirect("agenda:detalle", pk=pk)
    return _confirmar(
        request,
        t,
        "¿Has terminado?",
        reverse("agenda:terminar", args=[pk]),
        "He terminado",
        "check",
    )


@estudiante_requerido
@require_GET
def bravo(request, pk):
    """«¡Bravo!» tras terminar una tarea (retrospectiva del 19/11).

    Una pantalla de enhorabuena con el pictograma de la tarea, sin sonido ni animación que no
    pueda pararse (baja sobrecarga, prefers-reduced-motion), y dos salidas: la siguiente tarea
    de hoy, si la hay, y «Mis tareas». Si la tarea no está hecha, vuelve a la tarea.
    """
    ahora = servicios.ahora()
    agenda = servicios.agenda_del_dia(request.estudiante, ahora)
    try:
        t, _, _ = servicios.con_contexto(agenda, pk)
    except Asignacion.DoesNotExist:
        raise Http404 from None
    if t.estado != "hecha":
        return redirect("agenda:detalle", pk=pk)
    siguiente = next(
        (
            o
            for o in agenda.tareas
            if o is not t and o.estado == "pendiente" and o.fin > ahora and o.inicio >= t.inicio
        ),
        None,
    )
    hechas = sum(1 for o in agenda.tareas if o.estado == "hecha")
    return render(
        request,
        "agenda/bravo.html",
        {
            "t": t,
            "siguiente": siguiente,
            "hechas": hechas,
            "total": sum(1 for o in agenda.tareas if o.estado != "cancelada"),
            "estudiante": request.estudiante,
        },
    )


def _confirmar(request, t, pregunta, accion, boton, icono, peligro=False):
    """HU-02-07 · La confirmación en una página, para cuando no se abre el <dialog>.

    Decisión 0008: sin «Sí / No»; el botón de la acción dice lo que hace (`boton`).
    """
    return render(
        request,
        "agenda/confirmar.html",
        {
            "t": t,
            "pregunta": pregunta,
            "accion": accion,
            "boton": boton,
            "icono": icono,
            "peligro": peligro,
            "estudiante": request.estudiante,
        },
    )


def avisar_al_tutor(t):
    """HU-07-04 (PA5): el tutor sabe qué tarea no se ha podido hacer y qué ha elegido."""
    avisar(
        t.asignacion.estudiante.tutor,
        servicios.texto_para_el_tutor(t),
        tipo=TipoAviso.PLAN_B,
        tarea=t.tarea,
    )


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def no_puedo(request, pk):
    """HU-07-04 · «No puedo hacerla» (B07), después de confirmarlo (HU-02-07).

    Con plan B, pasa a elegir otra cosa (B11). Sin plan B, se queda como «No se ha podido»
    y se avisa al tutor.
    """
    try:
        t = servicios.tarea_del_dia(request.estudiante, pk)
    except Asignacion.DoesNotExist:
        raise Http404 from None
    if request.method == "GET":
        if not t.puede_decir_no_puedo:
            return redirect("agenda:detalle", pk=pk)
        return _confirmar(
            request,
            t,
            "¿No puedes hacerla?",
            reverse("agenda:no_puedo", args=[pk]),
            "No puedo hacerla",
            "x",
            peligro=True,
        )
    try:
        t = servicios.no_puedo(request.estudiante, pk, por=request.user)
    except servicios.ErrorDeAgenda as error:
        messages.error(request, str(error))
        return redirect("agenda:detalle", pk=pk)
    if t.debe_elegir_plan_b:
        return redirect("agenda:plan_b", pk=pk)
    avisar_al_tutor(t)
    return redirect("agenda:detalle", pk=pk)


@estudiante_requerido
@require_http_methods(["GET", "POST"])
def plan_b(request, pk):
    """HU-07-04 · B11 «Puedes hacer esto»: las actividades del plan B, por su orden. La
    que elige sustituye a la tarea en la agenda y se avisa al tutor."""
    try:
        t = servicios.tarea_del_dia(request.estudiante, pk)
    except Asignacion.DoesNotExist:
        raise Http404 from None
    if request.method == "POST":
        try:
            alternativa = int(request.POST.get("alternativa", ""))
            t = servicios.elegir_plan_b(request.estudiante, pk, alternativa)
        except (ValueError, Tarea.DoesNotExist):
            raise Http404 from None
        except servicios.ErrorDeAgenda as error:
            messages.error(request, str(error))
            return redirect("agenda:detalle", pk=pk)
        avisar_al_tutor(t)
        return redirect("agenda:dia")
    if not t.debe_elegir_plan_b:
        return redirect("agenda:detalle", pk=pk)
    return render(
        request,
        "agenda/plan_b.html",
        {"t": t, "estudiante": request.estudiante},
    )


@estudiante_requerido
@require_POST
def paso_hecho(request, pk, paso_pk):
    """HU-02-05. «Hecho» en el paso que toca. Vuelve a la pantalla de la tarea.

    Sin JavaScript se recarga la página y baja hasta los pasos (#pasos). Con HTMX el
    navegador sigue la redirección y solo se cambian los pasos, el botón principal, los
    mensajes y la confirmación de «Terminar» (ver tarea.html).
    """
    try:
        servicios.marcar_paso_hecho(request.estudiante, pk, paso_pk)
    except (Asignacion.DoesNotExist, Paso.DoesNotExist):
        raise Http404 from None
    except servicios.ErrorDeAgenda as error:
        # Sin bajar a los pasos: el aviso sale arriba y tiene que verse.
        messages.error(request, str(error))
        return redirect("agenda:detalle", pk=pk)
    return redirect(reverse("agenda:detalle", args=[pk]) + "#pasos")


# --- HU-02-06 · Ver mi semana y mi horario de clases (B30) ----------------------------


@estudiante_requerido
@require_GET
def semana(request):
    """B30 · Los 7 días de esta semana con su nombre, su letra, su forma y su color, y en
    cada uno la hora y el pictograma de sus tareas (PA1 y PA2). Al tocar un día se abre
    entero (PA3). El horario de la clase está en «Mi horario de clase» (PA4 y PA5)."""
    if not SEMANA_ACTIVA:
        return redirect("horario:inicio")
    if not _puede_ver_semana(request.estudiante):
        return redirect("agenda:dia")
    ahora = servicios.ahora()
    dias = servicios.semana(request.estudiante, ahora)
    return render(
        request,
        "agenda/semana.html",
        {
            "estudiante": request.estudiante,
            "laborables": dias[:5],
            "fin_de_semana": dias[5:],
            "hoy": next(d for d in dias if d.es_hoy),
            "hoy_fecha": f"{ahora.day} de {planificacion.MESES[ahora.month - 1]}",
        },
    )


@estudiante_requerido
@require_GET
def otro_dia(request, fecha):
    """HU-02-06, PA3 · Un día de esta semana, entero: sus tareas en la línea de tiempo, solo
    para ver (no se empiezan antes de su día). Hoy es la agenda de siempre."""
    if not SEMANA_ACTIVA:
        return redirect("horario:inicio")
    if not _puede_ver_semana(request.estudiante):
        return redirect("agenda:dia")
    try:
        dia = date.fromisoformat(fecha)
    except ValueError:
        raise Http404 from None
    ahora = servicios.ahora()
    if dia == ahora.date():
        return redirect("agenda:dia")
    if servicios.lunes_de(dia) != servicios.lunes_de(ahora.date()):
        raise Http404  # solo los días de esta semana
    tareas = servicios.tareas_del_dia(request.estudiante, dia, ahora)
    return render(
        request,
        "agenda/otro_dia.html",
        {
            "estudiante": request.estudiante,
            "tareas": tareas,
            "fecha": dia,
            "fecha_texto": planificacion.fecha_en_texto(dia),
            "dia_nombre": planificacion.DIAS[dia.weekday()],
            "pasado": dia < ahora.date(),
        },
    )
