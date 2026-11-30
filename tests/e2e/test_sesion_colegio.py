"""Sesión con la profesora y el alumnado del colegio (acta en docs/actas/): en navegador.

Lo que se comprueba con un navegador de verdad: las flechas a los lados (y al pie en el
móvil), el foco al pasar de página y al marcar en el comedor, los tamaños de los botones de la
tarea y de la flecha «Ahora», la vista previa del tamaño de letra y que el comedor ya no se
descoloca con la letra y los botones grandes (axe, sin desplazamiento y nada fuera de su caja,
en los 6 tamaños). Las pantallas de «Mi horario» con el peor perfil están en test_encuadre.py.
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios
from apps.centro import servicios as centro
from apps.usuarios.models import Estudiante, Usuario
from tests.e2e.ayudas import PEOR_PERFIL, RESOLUCIONES, con_sesion, ir_a, revisar

pytestmark = pytest.mark.e2e


def a_las(hora, minuto=0, dia=None):
    dia = dia or timezone.localdate()
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


def tamano(page, nombre):
    ancho, alto = RESOLUCIONES[nombre]
    page.set_viewport_size({"width": ancho, "height": alto})


def caja(locator):
    return locator.evaluate(
        "e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, ancho: r.width, "
        "alto: r.height, letra: parseFloat(getComputedStyle(e).fontSize)}; }"
    )


@pytest.fixture
def lucia(datos, page, live_server, client, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))
    est = Estudiante.objects.get(codigo_estudiante="A01")
    est.perfil.max_tarjetas = 2  # 5 tareas: 3 páginas
    est.perfil.save()
    con_sesion(page, live_server, client, est.usuario)
    return est


# --- 2.4.4 · Flechas a los lados (en el móvil, al pie) ---


def test_2_4_4_flechas_a_los_lados_en_la_tableta(live_server, page, lucia):
    tamano(page, "tablet-horizontal")
    page.goto(live_server.url + reverse("agenda:dia"))
    antes = page.locator(".flecha-lado--antes button")
    despues = page.locator(".flecha-lado--despues button")
    lista = page.locator("#tareas")
    # En la primera página, ‹ no lleva a nada: no se ve, pero guarda su sitio.
    assert despues.is_visible() and antes.is_disabled() and not antes.is_visible()
    assert caja(antes)["ancho"] >= 48
    assert not page.locator(".flechas-pie").is_visible()
    # A los lados de la línea, grandes y sin texto a la vista (nombre: «Antes» y «Después»).
    assert caja(antes)["x"] + caja(antes)["ancho"] <= caja(lista)["x"]
    assert caja(despues)["x"] >= caja(lista)["x"] + caja(lista)["ancho"]
    assert caja(despues)["alto"] >= 3 * 48 and caja(despues)["ancho"] >= 64
    assert despues.get_attribute("aria-label") == "Después"
    # Se abre por la tarea de ahora (Lavarse las manos, la 2.ª, con la anterior): página 1.
    assert page.locator("#tareas").get_attribute("data-pagina") == "1"
    despues.click()
    assert page.locator("#tareas").get_attribute("data-pagina") == "2"
    despues.click()
    # En la última página la flecha que ya no lleva a nada no se ve y el foco pasa a la otra.
    assert page.locator("#tareas").get_attribute("data-pagina") == "3"
    assert despues.is_disabled() and not despues.is_visible()
    assert antes.evaluate("e => e === document.activeElement")
    # «Página 3 de 3» se lee al pasar.
    assert page.locator("[data-pag-estado]").inner_text().endswith("3 de 3")
    revisar(page)


def test_2_4_4_en_el_movil_las_flechas_van_juntas_al_pie(live_server, page, lucia):
    tamano(page, "movil-360")
    page.goto(live_server.url + reverse("agenda:dia"))
    assert not page.locator(".flecha-lado--despues button").is_visible()
    pie = page.locator(".flechas-pie")
    assert pie.is_visible()
    despues = pie.get_by_role("button", name="Después")
    assert caja(despues)["y"] > caja(page.locator("#tareas"))["y"]
    despues.click()
    assert page.locator("#tareas").get_attribute("data-pagina") == "2"
    revisar(page)


# --- 2.2 · La flecha de la hora, más grande ---


def test_2_2_la_flecha_ahora_es_grande(live_server, page, lucia):
    tamano(page, "tablet-horizontal")
    page.goto(live_server.url + reverse("agenda:dia"))
    flecha = page.locator(".linea__flecha")
    flecha.wait_for(state="attached")
    medida = caja(flecha)
    letra = caja(page.locator("body"))["letra"]  # 24 px, la de Lucía
    assert medida["ancho"] >= 2 * letra and medida["alto"] >= 1.5 * letra


# --- 2.4.2 y 2.4.6 · «Terminar» y «No puedo hacerla», y la confirmación ---


@pytest.mark.parametrize("nombre", ["tablet-horizontal", "movil-360"])
def test_2_4_2_terminar_y_no_puedo_grandes_y_juntos(live_server, page, lucia, monkeypatch, nombre):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 5))
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar.pk, a_las(12, 5))
    tamano(page, nombre)
    page.goto(live_server.url + reverse("agenda:detalle", args=[regar.pk]))
    terminar = caja(page.get_by_role("link", name="Terminar"))
    no_puedo = caja(page.get_by_role("link", name="No puedo hacerla"))
    # Del mismo tamaño, uno al lado del otro y más grandes que un botón normal.
    assert abs(terminar["ancho"] - no_puedo["ancho"]) <= 2
    assert abs(terminar["y"] - no_puedo["y"]) <= 2 and terminar["x"] < no_puedo["x"]
    assert min(terminar["alto"], no_puedo["alto"]) >= 64
    revisar(page)


def test_2_4_6_terminar_pregunta_con_he_terminado_y_volver(live_server, page, lucia, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 5))
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar.pk, a_las(12, 5))
    tamano(page, "tablet-horizontal")
    page.goto(live_server.url + reverse("agenda:detalle", args=[regar.pk]))
    page.get_by_role("link", name="Terminar").click()
    dialogo = page.get_by_role("dialog", name="¿Has terminado?")
    dialogo.wait_for()
    volver = dialogo.get_by_role("button", name="Volver a la tarea")
    assert volver.evaluate("e => e === document.activeElement")  # pulsar sin querer: nada
    assert dialogo.get_by_role("button", name="Sí").count() == 0
    revisar(page)
    volver.click()
    assert not dialogo.is_visible()
    page.get_by_role("link", name="Terminar").click()
    dialogo.get_by_role("button", name="He terminado").click()
    page.get_by_role("heading", name="¡Bravo!").wait_for()


# --- 2.4.1 · Comedor: dos botones con icono y que no se descoloca al agrandar ---


@pytest.fixture
def encargado(request, datos, page, live_server, client, monkeypatch):
    """El encargado del comedor de hoy (miércoles a las 13:05) con el perfil pedido, con su
    tarea «Comedor» empezada."""
    hoy = timezone.localdate() + timedelta(days=(2 - timezone.localdate().weekday()) % 7)
    monkeypatch.setattr(centro, "hoy", lambda: hoy)
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(13, 5, hoy))
    from apps.centro.models import ComedorDelDia

    est = Estudiante.objects.get(codigo_estudiante=request.param)
    centro.asignar_comedor(hoy, est, time(13), time(14), Usuario.objects.get(username="admin"))
    asignacion = ComedorDelDia.objects.get(fecha=hoy).asignacion
    servicios.empezar(est, asignacion.pk, a_las(13, 5, hoy))
    con_sesion(page, live_server, client, est.usuario)
    return est


ENCARGADOS = {"defecto": "A04", "peor": PEOR_PERFIL}


@pytest.mark.parametrize("pantalla", ["clases", "companeros"])
@pytest.mark.parametrize("nombre", RESOLUCIONES)
@pytest.mark.parametrize("encargado", ENCARGADOS.values(), ids=ENCARGADOS, indirect=True)
def test_2_4_1_el_comedor_no_se_descoloca(live_server, page, encargado, nombre, pantalla):
    tamano(page, nombre)
    ruta = reverse("centro:comedor_hoy")
    if pantalla == "companeros":
        ruta = reverse("centro:comedor_clase", args=[encargado.clase.pk])
    page.goto(live_server.url + ruta)
    revisar(page, letra=encargado.codigo_estudiante == PEOR_PERFIL)


@pytest.mark.parametrize("encargado", [PEOR_PERFIL], indirect=True)
def test_2_4_1_no_come_se_marca_de_una_vez_y_el_foco_se_queda(live_server, page, encargado):
    tamano(page, "tablet-horizontal")
    page.goto(live_server.url + reverse("centro:comedor_clase", args=[encargado.clase.pk]))
    ir_a(page, "#marca-A02-nombre")  # con letra 32 Mateo está en otra página: con las flechas
    mateo = page.get_by_role("group", name="Mateo")
    no_come = mateo.get_by_role("button", name="No come")
    come = mateo.get_by_role("button", name="Come", exact=True)
    assert no_come.get_attribute("aria-pressed") == "false"
    no_come.focus()
    page.keyboard.press("Enter")
    # La marca guardada llega con HTMX y centro.js la pasa a los botones (aria-pressed).
    page.wait_for_function("() => document.querySelector('#marca-A02').dataset.marca === 'no_come'")
    page.wait_for_timeout(300)
    assert no_come.get_attribute("aria-pressed") == "true"
    assert come.get_attribute("aria-pressed") == "false"
    assert no_come.evaluate("e => e === document.activeElement")
    assert "Mateo: no come." in page.locator("#comedor-cuenta").inner_text()
    revisar(page, letra=True)


# --- 2.4.8 · Perfil: cada tamaño de letra escrito con su tamaño ---


def test_2_4_8_vista_previa_del_tamano_de_letra(live_server, page, client, datos):
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    tamano(page, "tablet-horizontal")
    page.goto(live_server.url + reverse("perfil:editar", args=[PEOR_PERFIL]))
    page.get_by_role("button", name="Tamaño de letra").click()
    for valor in (16, 20, 24, 32):
        assert caja(page.locator(f".opcion__letra--{valor}"))["letra"] == valor
    revisar(page)
