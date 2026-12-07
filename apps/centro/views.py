"""Pantallas de las tareas del centro (Objetivo 5, Javi).

HU-05-03 · Comedor y menú (administrador): de un mes, quién reparte el menú, el menú del
mes y quién se encarga del comedor cada día (boceto B67, «Tareas del centro»).
HU-05-04 · Anotar quién come (el estudiante encargado del comedor de hoy): las clases (B60)
y los compañeros de cada clase (B61).
HU-05-06 · Anotar las entregas del menú (el estudiante que reparte el menú este mes): las
clases (B62) y los compañeros de cada clase con «Dar el menú» (B63).
HU-05-01 · Reprografía (tutor y administrador, boceto B66): los trabajos de hoy en adelante,
crear uno, cambiarlo mientras el estudiante no lo empiece y ver sus fases.
HU-05-07 · Visitas guiadas (administrador, boceto B67): las visitas de hoy en adelante con
sus aulas y sus embajadores, crear una, cambiarla o quitarla, y las aulas de visita.
"""

import re
from datetime import date
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.agenda.acceso import estudiante_requerido
from apps.comun.buscar import coincide, texto_buscado
from apps.usuarios.models import Clase, Estudiante, Rol
from apps.usuarios.permisos import admin_requerido

from . import comedor as quien_come
from . import menu, reprografia, servicios, visitas
from .forms import (
    FormAulaVisita,
    FormComedor,
    FormMenu,
    FormReparto,
    FormReprografia,
    FormVisita,
)
from .models import AulaVisita, ComedorDelDia

MES = re.compile(r"(\d{4})-(\d{2})")


def _mes_pedido(valor):
    """«2026-11» → 1/11/2026. Si no es un mes válido, el mes de hoy."""
    encontrado = MES.fullmatch(valor or "")
    if encontrado:
        anio, mes = int(encontrado[1]), int(encontrado[2])
        if 2000 <= anio <= 2100 and 1 <= mes <= 12:
            return date(anio, mes, 1)
    return servicios.primer_dia(servicios.hoy())


def _fecha(valor):
    try:
        return date.fromisoformat(valor)
    except ValueError:
        return None


def reparto_actual(mes):
    """La asignación del reparto del mes, o None."""
    reparto = servicios.reparto_del_mes(mes)
    return reparto.asignacion if reparto else None


def _url_mes(mes):
    return f"{reverse('centro:comedor')}?mes={mes:%Y-%m}"


@admin_requerido
@require_http_methods(["GET", "POST"])
def comedor(request):
    """HU-05-03 (PA1 a PA5). Solo el administrador."""
    datos = request.POST if request.method == "POST" else request.GET
    mes = _mes_pedido(datos.get("mes"))
    usuario = request.user
    accion = request.POST.get("accion", "")
    abierto = ""  # qué formulario se enseña abierto (el que tiene errores)
    error = None
    comedor_abierto = None  # «Cambiar» en un día con estudiante: su ComedorDelDia

    form_comedor = FormComedor(usuario=usuario, mes=mes)
    form_reparto = FormReparto(usuario=usuario)
    form_menu = FormMenu()

    # «Asignar», «Cambiar» o «Subir»: la pantalla enseña solo ese formulario (sin
    # desplazamiento, decisión 0005). En un día de la lista, el formulario trae ese día.
    if request.method == "GET":
        abierto = request.GET.get("abrir", "")
        if abierto not in ("comedor", "reparto", "menu"):
            abierto = ""
        if abierto == "comedor" and request.GET.get("dia"):
            inicial = {"dia": request.GET["dia"]}
            comedor_abierto = ComedorDelDia.objects.filter(fecha=_fecha(request.GET["dia"])).first()
            if comedor_abierto:  # «Cambiar»: con su estudiante y sus horas
                a = comedor_abierto.asignacion
                inicial.update(
                    estudiante=a.estudiante_id, hora_inicio=a.hora_inicio, hora_fin=a.hora_fin
                )
            form_comedor = FormComedor(usuario=usuario, mes=mes, initial=inicial)
        a = reparto_actual(mes) if abierto == "reparto" else None
        if a:
            form_reparto = FormReparto(
                usuario=usuario,
                initial={
                    "estudiante": a.estudiante_id,
                    "dias": a.dias_semana,
                    "hora_inicio": a.hora_inicio,
                    "hora_fin": a.hora_fin,
                },
            )

    if request.method == "POST":
        try:
            if accion == "comedor":
                form_comedor = FormComedor(request.POST, usuario=usuario, mes=mes)
                abierto = "comedor"
                if form_comedor.is_valid():
                    d = form_comedor.cleaned_data
                    resultado = servicios.asignar_comedor(
                        d["dia"], d["estudiante"], d["hora_inicio"], d["hora_fin"], usuario
                    )
                    messages.success(request, resultado.texto)
                    return redirect(_url_mes(mes))
            elif accion == "quitar_comedor":
                fecha = date.fromisoformat(request.POST.get("dia", ""))
                estudiante = servicios.quitar_comedor(fecha)
                if estudiante:
                    messages.success(
                        request,
                        f"Comedor del {servicios.texto_fecha(fecha)}: pendiente de asignar "
                        f"(quitado {estudiante.usuario.get_full_name()}).",
                    )
                return redirect(_url_mes(mes))
            elif accion == "reparto":
                form_reparto = FormReparto(request.POST, usuario=usuario)
                abierto = "reparto"
                if form_reparto.is_valid():
                    d = form_reparto.cleaned_data
                    resultado = servicios.asignar_reparto(
                        mes, d["estudiante"], d["hora_inicio"], d["hora_fin"], d["dias"], usuario
                    )
                    messages.success(request, resultado.texto)
                    return redirect(_url_mes(mes))
            elif accion == "quitar_reparto":
                estudiante = servicios.quitar_reparto(mes)
                if estudiante:
                    messages.success(
                        request,
                        f"Reparto del menú de {servicios.nombre_mes(mes)}: pendiente de asignar "
                        f"(quitado {estudiante.usuario.get_full_name()}).",
                    )
                return redirect(_url_mes(mes))
            elif accion == "menu":
                form_menu = FormMenu(request.POST, request.FILES)
                abierto = "menu"
                if form_menu.is_valid():
                    servicios.subir_menu(mes, form_menu.cleaned_data["archivo"])
                    messages.success(request, f"Guardado el menú de {servicios.nombre_mes(mes)}.")
                    return redirect(_url_mes(mes))
            elif accion == "quitar_menu":
                servicios.quitar_menu(mes)
                messages.success(request, f"Quitado el menú de {servicios.nombre_mes(mes)}.")
                return redirect(_url_mes(mes))
        except servicios.ErrorDeCentro as e:
            error = str(e)
        except ValueError:
            error = "No se ha guardado: el día no es válido."

    mes_pasado = servicios.ultimo_dia(mes) < servicios.hoy()
    if mes_pasado:
        abierto = ""  # un mes que ya ha pasado solo se consulta
        # Sin formulario abierto, sus errores no se verían: se dice por qué no se ha guardado
        # (antes respondía 400 sin ningún aviso). De la rama de Tomás (sesión con el colegio).
        if (
            request.method == "POST"
            and not error
            and (form_comedor.errors or form_reparto.errors or form_menu.errors)
        ):
            error = "No se ha guardado: ese mes ya ha pasado."
    hay_errores = bool(error or form_comedor.errors or form_reparto.errors or form_menu.errors)
    reparto = servicios.reparto_del_mes(mes)
    menu = reparto.menu if reparto and reparto.menu else None
    return render(
        request,
        "centro/comedor.html",
        {
            "mes": mes,
            "nombre_mes": servicios.nombre_mes(mes),
            "mes_anterior": servicios.mes_anterior(mes),
            "mes_siguiente": servicios.mes_siguiente(mes),
            "mes_param": f"{mes:%Y-%m}",
            "url_mes": _url_mes(mes),
            "nombre_mes_anterior": servicios.nombre_mes(servicios.mes_anterior(mes)),
            "nombre_mes_siguiente": servicios.nombre_mes(servicios.mes_siguiente(mes)),
            "corto_anterior": servicios.MESES[servicios.mes_anterior(mes).month - 1],
            "corto_siguiente": servicios.MESES[servicios.mes_siguiente(mes).month - 1],
            "mes_pasado": mes_pasado,
            "mes_empezado": mes < servicios.hoy(),
            "dias": servicios.comedor_del_mes(mes),
            "reparto": reparto,
            "texto_dias_reparto": (
                servicios.texto_dias(reparto.asignacion.dias_semana)
                if reparto and reparto.asignacion
                else ""
            ),
            "menu": menu,
            "menu_es_imagen": bool(menu) and servicios.menu_es_imagen(menu),
            "form_comedor": form_comedor,
            "form_reparto": form_reparto,
            "form_menu": form_menu,
            "abierto": abierto,
            "comedor_abierto": comedor_abierto,
            "texto_dia_abierto": (
                servicios.texto_fecha(comedor_abierto.fecha) if comedor_abierto else ""
            ),
            "error": error,
        },
        status=400 if hay_errores else 200,
    )


# --- HU-05-04 · Anotar quién come (el estudiante encargado del comedor de hoy) -----------


def _encargado(vista):
    """Solo entra el estudiante que hoy tiene el comedor (HU-05-03). Deja su ComedorDelDia
    en `request.encargo`."""

    @estudiante_requerido
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        request.encargo = quien_come.encargo_de_hoy(request.estudiante)
        if request.encargo is None:
            raise PermissionDenied  # hoy no le toca: la tarea no está en su agenda
        return vista(request, *args, **kwargs)

    return envoltura


def _volver_a_la_tarea(request):
    return reverse("agenda:detalle", args=[request.encargo.asignacion_id])


@_encargado
@require_GET
def comedor_hoy(request):
    """B60 · Las clases del centro: cuántos lleva marcados de cada una, cuáles ha terminado y
    cuántos comen hoy en todo el centro (PA1, PA4, RF5.2.7)."""
    return render(
        request,
        "centro/comedor_hoy.html",
        {"resumen": quien_come.resumen(servicios.hoy()), "volver": _volver_a_la_tarea(request)},
    )


def _clase(pk):
    """La clase, si es del centro (tiene algún estudiante activo). Si no, 404."""
    return get_object_or_404(
        Clase.objects.filter(estudiantes__usuario__is_active=True).distinct(), pk=pk
    )


def _es_htmx(request):
    return request.headers.get("HX-Request") == "true"


def _url_clase(clase, ultimo=""):
    url = reverse("centro:comedor_clase", args=[clase.pk])
    return f"{url}?ultimo={ultimo}" if ultimo else url


def _pantalla_clase(request, clase, tocado=None):
    """B61. `tocado`: el compañero que se acaba de marcar, para anunciarlo al lector."""
    hoy = servicios.hoy()
    dia = quien_come.clase_del_dia(clase, hoy)
    anuncio = next(
        (
            f"{c.nombre}: {'come' if c.come else 'no come'}."
            for c in dia.companeros
            if c.estudiante.pk == tocado and c.marcado
        ),
        "",
    )
    return render(
        request,
        "centro/comedor_clase.html",
        {
            "dia": dia,
            "comen_hoy": quien_come.comen_hoy(hoy),
            "anuncio": anuncio,
            "ultimo": request.GET.get("ultimo", ""),
        },
    )


@_encargado
@require_GET
def comedor_clase(request, pk):
    """B61 · Los compañeros de una clase con su avatar y su marca (PA1, PA2, PA3)."""
    return _pantalla_clase(request, _clase(pk))


@_encargado
@require_POST
def comedor_marcar(request, pk, codigo):
    """PA2 y PA3: «Come» o «No come» deja esa marca al compañero (decisión 0008).

    Cada botón envía la marca que tiene que quedar (`come=1` o `0`), así que si el mismo
    toque llega dos veces (doble pulsación sin JavaScript, reintento) no cambia nada. Con HTMX
    solo cambian su estado, el recuento y los mensajes; sin JavaScript, vuelve a la clase.
    """
    clase = _clase(pk)
    companero = get_object_or_404(
        Estudiante.objects.select_related("usuario", "clase"),
        codigo_estudiante=codigo,
        clase=clase,
        usuario__is_active=True,
    )
    htmx = _es_htmx(request)
    come = request.POST.get("come")
    if come not in ("0", "1"):
        return HttpResponseBadRequest("Falta «Come» o «No come».")
    try:
        quien_come.marcar(request.estudiante, companero, come == "1")
    except servicios.ErrorDeCentro as e:
        messages.error(request, str(e))
        if htmx:
            # La pantalla ya no vale (p. ej. la clase se ha terminado en otra pestaña):
            # se carga entera, con el mensaje.
            respuesta = HttpResponse(status=204)
            respuesta["HX-Redirect"] = _url_clase(clase, codigo)
            return respuesta
        return redirect(_url_clase(clase, codigo))
    if htmx:
        return _pantalla_clase(request, clase, tocado=companero.pk)
    return redirect(_url_clase(clase, codigo))


@_encargado
@require_POST
def comedor_terminar(request, pk):
    """PA4 y PA5: «Clase terminada» si todos tienen marca. Vuelve a las clases."""
    clase = _clase(pk)
    try:
        quien_come.terminar_clase(request.estudiante, clase)
    except servicios.ErrorDeCentro as e:
        messages.error(request, str(e))
        return redirect(_url_clase(clase))
    faltan = quien_come.resumen(servicios.hoy()).texto_faltan
    messages.success(request, f"{clase.nombre} terminada. {faltan}")
    return redirect("centro:comedor_hoy")


# --- HU-05-06 · Anotar las entregas del menú (el estudiante que reparte el menú) --------


def _repartidor(vista):
    """Solo entra el estudiante que este mes reparte el menú (HU-05-03), con su asignación
    vigente hoy (menu.encargo_del_mes). Deja su RepartoMenu en `request.encargo`."""

    @estudiante_requerido
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        request.encargo = menu.encargo_del_mes(request.estudiante)
        if request.encargo is None:
            raise PermissionDenied  # este mes no le toca: la tarea no está en su agenda
        return vista(request, *args, **kwargs)

    return envoltura


def _url_clase_menu(clase, ultimo=""):
    url = reverse("centro:menu_clase", args=[clase.pk])
    return f"{url}?ultimo={ultimo}" if ultimo else url


@_repartidor
@require_GET
def menu_hoy(request):
    """B62 · Las clases del centro con «Entregados N de M» o «✓ Terminada» y, al pie, a
    cuántos les falta el menú en todo el centro (PA1, RF5.3.2 y RF5.3.6)."""
    return render(
        request,
        "centro/menu_hoy.html",
        {"resumen": menu.resumen(request.encargo), "volver": _volver_a_la_tarea(request)},
    )


def _pantalla_clase_menu(request, clase, tocado=None):
    """B63. `tocado`: el compañero al que se acaba de dar el menú, para anunciarlo al lector."""
    dia = menu.clase_del_mes(request.encargo, clase)
    anuncio = next(
        (
            f"Menú entregado a {c.nombre}."
            for c in dia.companeros
            if c.estudiante.pk == tocado and c.entregado
        ),
        "",
    )
    return render(
        request,
        "centro/menu_clase.html",
        {"dia": dia, "anuncio": anuncio, "ultimo": request.GET.get("ultimo", "")},
    )


@_repartidor
@require_GET
def menu_clase(request, pk):
    """B63 · Los compañeros de una clase con su avatar y «Dar el menú» o «✓ Entregado»
    (PA1, PA2 y PA3)."""
    return _pantalla_clase_menu(request, _clase(pk))


@_repartidor
@require_POST
def menu_entregar(request, pk, codigo):
    """PA2: «Dar el menú» anota la entrega a ese compañero. PA3: si ya lo tenía, no se
    guarda otra y se dice «Ya le has dado el menú a …».

    Con HTMX solo cambian su sitio («✓ Entregado» en lugar del botón), el recuento y los
    mensajes, también cuando ya lo tenía (otra pestaña, doble toque): así se ve por qué.
    Sin JavaScript, vuelve a la clase en la página de ese compañero.
    """
    clase = _clase(pk)
    companero = get_object_or_404(
        Estudiante.objects.select_related("usuario", "clase"),
        codigo_estudiante=codigo,
        clase=clase,
        usuario__is_active=True,
    )
    try:
        menu.entregar(request.estudiante, companero)
    except servicios.ErrorDeCentro as e:
        messages.error(request, str(e))
        if _es_htmx(request):
            return _pantalla_clase_menu(request, clase)
        return redirect(_url_clase_menu(clase, codigo))
    if _es_htmx(request):
        return _pantalla_clase_menu(request, clase, tocado=companero.pk)
    return redirect(_url_clase_menu(clase, codigo))


# --- HU-05-01 · Reprografía (tutor y administrador) ------------------------------------


def _tutor_o_admin(vista):
    """Solo el tutor y el administrador. Sin sesión, a la portada; con otro rol, 403."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not reprografia.puede_crear(request.user):
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura


def _fila(request, pk):
    """El trabajo, si es de un estudiante que ve el usuario (si no, 404), con su día."""
    trabajo = get_object_or_404(
        reprografia.visibles(request.user).select_related(
            "asignacion__estudiante__usuario", "asignacion__estudiante__clase"
        ),
        pk=pk,
    )
    return reprografia.Fila(trabajo, *reprografia.como_queda(trabajo))


def _texto_guardado(trabajo, verbo):
    a = trabajo.asignacion
    return (
        f"Reprografía {verbo} en la agenda de {a.estudiante.usuario.get_full_name()}: "
        f"{servicios.texto_fecha(a.vigencia_desde)}, de {a.hora_inicio:%H:%M} a "
        f"{a.hora_fin:%H:%M}."
    )


@_tutor_o_admin
@require_GET
def reprografia_lista(request):
    """PA1: los trabajos de reprografía de hoy en adelante y «Nueva tarea de reprografía».

    Visita al colegio (decisión 0008): con buscador por estudiante, clase, trabajo o aula.
    """
    filas = reprografia.lista(request.user)
    texto = texto_buscado(request)
    hay_trabajos = bool(filas)
    if texto:
        filas = [
            f
            for f in filas
            if coincide(
                texto,
                f.estudiante.usuario.get_full_name(),
                f.estudiante.clase.nombre,
                f.trabajo.texto_trabajo,
                f.trabajo.aula,
            )
        ]
    return render(
        request,
        "centro/reprografia.html",
        {"filas": filas, "texto": texto, "hay_trabajos": hay_trabajos},
    )


def _formulario(request, fila=None):
    """«Nueva» (sin fila) o «Cambiar» (con la fila del trabajo)."""
    usuario = request.user
    error = None
    if request.method == "POST" and request.POST.get("accion") == "quitar" and fila:
        try:
            reprografia.quitar(fila.trabajo)
        except servicios.ErrorDeCentro as e:
            messages.error(request, str(e))
            return redirect("centro:reprografia_cambiar", pk=fila.trabajo.pk)
        messages.success(
            request,
            f"Quitada la reprografía de la agenda de {fila.estudiante.usuario.get_full_name()}.",
        )
        return redirect("centro:reprografia")
    if request.method == "POST":
        form = FormReprografia(request.POST, usuario=usuario)
        if form.is_valid():
            try:
                if fila:
                    trabajo = reprografia.cambiar(fila.trabajo, form.datos(), usuario)
                    texto = _texto_guardado(trabajo, "cambiada")
                else:
                    trabajo = reprografia.crear(form.datos(), usuario)
                    texto = _texto_guardado(trabajo, "creada")
            except servicios.ErrorDeCentro as e:
                error = str(e)
            else:
                messages.success(request, texto)
                return redirect("centro:reprografia")
    elif fila:
        form = FormReprografia.de_un_trabajo(fila, usuario=usuario)
    else:
        form = FormReprografia(usuario=usuario)
    return render(
        request,
        "centro/reprografia_form.html",
        {"form": form, "fila": fila, "error": error},
        status=400 if (error or form.errors) else 200,
    )


@_tutor_o_admin
@require_http_methods(["GET", "POST"])
def reprografia_nueva(request):
    """PA1 y PA2: crear la tarea de reprografía en la agenda de un estudiante."""
    return _formulario(request)


@_tutor_o_admin
@require_http_methods(["GET", "POST"])
def reprografia_cambiar(request, pk):
    """Cambiar (o quitar) un trabajo. PA4: si ya no está pendiente (la ha empezado, ya
    pasó su hora o está cancelada), solo se ven sus datos."""
    fila = _fila(request, pk)
    if not fila.se_puede_cambiar:
        if request.method == "POST":
            # Lo ha empezado mientras se rellenaba el formulario: no se guarda nada.
            messages.error(request, reprografia.por_que_no_se_cambia(fila.trabajo, fila.estado))
            return redirect("centro:reprografia_cambiar", pk=pk)
        return render(request, "centro/reprografia_ver.html", {"fila": fila})
    return _formulario(request, fila)


@_tutor_o_admin
@require_GET
def reprografia_fases(request):
    """PA3: las fases con las que viene la tarea. El tutor las cambia en «Pasos de la
    tarea» (HU-03-02, Úrsula); el administrador no entra ahí (no gestiona tareas)."""
    tarea, pasos = reprografia.fases(request.user)
    return render(
        request,
        "centro/reprografia_fases.html",
        {
            "tarea": tarea,
            "pasos": pasos,
            "puede_cambiar": request.user.rol == Rol.TUTOR,
        },
    )


# --- HU-05-07 · Visitas guiadas (administrador) -----------------------------------------


def _texto_embajadores(visita):
    nombres = [
        e.asignacion.estudiante.usuario.get_full_name()
        # En el orden en que se eligieron: sin order_by, la base de datos los da en cualquiera.
        for e in visita.embajadores.select_related("asignacion__estudiante__usuario").order_by("pk")
    ]
    if not nombres:
        return "Pendiente de asignar embajador."
    if len(nombres) == 1:
        return f"Embajador: {nombres[0]}."
    return f"Embajadores: {', '.join(nombres[:-1])} y {nombres[-1]}."


def _texto_visita(visita, verbo):
    return (
        f"Visita guiada {verbo}: {servicios.texto_fecha(visita.fecha)}, de "
        f"{visita.hora_inicio:%H:%M} a {visita.hora_fin:%H:%M}. {_texto_embajadores(visita)}"
    )


@admin_requerido
@require_GET
def visitas_lista(request):
    """PA1, PA4 y PA5: las visitas de hoy en adelante, cada una con su día, sus horas, sus
    aulas y sus embajadores (con cómo va cada uno) o «Pendiente de asignar». Con buscador
    por día, aula o embajador (decisión 0008)."""
    filas = visitas.lista()
    texto = texto_buscado(request)
    hay_visitas = bool(filas)
    if texto:
        filas = [
            f
            for f in filas
            if coincide(
                texto,
                f.texto_fecha,
                f.texto_aulas,
                "pendiente de asignar" if f.pendiente else "",
                *(e.estudiante.usuario.get_full_name() for e in f.embajadores),
                *(e.estudiante.clase.nombre for e in f.embajadores),
            )
        ]
    return render(
        request,
        "centro/visitas.html",
        {
            "filas": filas,
            "texto": texto,
            "hay_visitas": hay_visitas,
            "hay_aulas": AulaVisita.objects.exists(),
        },
    )


def _formulario_visita(request, fila=None):
    """«Nueva visita» (sin fila) o «Cambiar» (con la fila de la visita)."""
    usuario = request.user
    error = None
    if request.method == "POST" and request.POST.get("accion") == "quitar" and fila:
        try:
            visitas.quitar_visita(fila.visita)
        except servicios.ErrorDeCentro as e:
            messages.error(request, str(e))
            return redirect("centro:visita_cambiar", pk=fila.visita.pk)
        messages.success(request, f"Quitada la visita guiada del {fila.texto_fecha}.")
        return redirect("centro:visitas")
    if request.method == "POST":
        form = FormVisita(request.POST, usuario=usuario)
        if form.is_valid():
            try:
                if fila:
                    visita = visitas.cambiar_visita(fila.visita, form.datos(), usuario)
                    texto = _texto_visita(visita, "cambiada")
                else:
                    visita = visitas.crear_visita(form.datos(), usuario)
                    texto = _texto_visita(visita, "creada")
            except servicios.ErrorDeCentro as e:
                error = str(e)
            else:
                messages.success(request, texto)
                return redirect("centro:visitas")
    elif fila:
        form = FormVisita.de_una_visita(fila, usuario=usuario)
    else:
        form = FormVisita(usuario=usuario)
    return render(
        request,
        "centro/visita_form.html",
        {"form": form, "fila": fila, "error": error},
        status=400 if (error or form.errors) else 200,
    )


@admin_requerido
@require_http_methods(["GET", "POST"])
def visita_nueva(request):
    """PA1, PA3, PA4 y PA5: crear una visita con su día, sus horas, sus aulas y, si ya se
    sabe, sus embajadores."""
    return _formulario_visita(request)


@admin_requerido
@require_http_methods(["GET", "POST"])
def visita_cambiar(request, pk):
    """Cambiar (o quitar) una visita. Si ya ha pasado, solo se ven sus datos."""
    fila = visitas.fila_de(pk)
    if fila is None:
        raise Http404
    if not fila.se_puede_cambiar:
        if request.method == "POST":
            messages.error(request, "No se ha guardado: esta visita ya ha pasado.")
            return redirect("centro:visita_cambiar", pk=pk)
        return render(request, "centro/visita_ver.html", {"fila": fila})
    return _formulario_visita(request, fila)


@admin_requerido
@require_GET
def aulas_visita(request):
    """PA2: las aulas de visita, en el orden del recorrido, con «Nueva aula» y «Modificar»
    (boceto B67)."""
    return render(request, "centro/aulas_visita.html", {"aulas": list(AulaVisita.objects.all())})


def _formulario_aula(request, aula=None):
    error = None
    if request.method == "POST":
        form = FormAulaVisita(request.POST, aula=aula)
        if form.is_valid():
            d = form.cleaned_data
            try:
                if aula:
                    aula = visitas.cambiar_aula(aula, d["nombre"], d["descripcion"], d["orden"])
                    texto = f"Aula modificada: {aula.nombre}."
                else:
                    aula = visitas.crear_aula(d["nombre"], d["descripcion"], d["orden"])
                    texto = f"Aula creada: {aula.nombre}."
            except servicios.ErrorDeCentro as e:
                error = str(e)
            else:
                messages.success(request, texto)
                return redirect("centro:aulas_visita")
    else:
        form = FormAulaVisita(aula=aula)
    return render(
        request,
        "centro/aula_visita_form.html",
        {"form": form, "aula": aula, "error": error},
        status=400 if (error or form.errors) else 200,
    )


@admin_requerido
@require_http_methods(["GET", "POST"])
def aula_visita_nueva(request):
    """PA2: crear un aula de visita con su nombre y su descripción."""
    return _formulario_aula(request)


@admin_requerido
@require_http_methods(["GET", "POST"])
def aula_visita_cambiar(request, pk):
    """PA2: modificar un aula de visita."""
    return _formulario_aula(request, get_object_or_404(AulaVisita, pk=pk))
