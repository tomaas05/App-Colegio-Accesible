"""HU-01-05 · Cambiar el tutor a un estudiante (AGENDA-140), en el navegador.

En «Vínculos» (B25), si Lucía ya tiene tutor y se elige otro, «Guardar» abre la ventana
«¿Cambiar el tutor de Lucía?»: el foco empieza en «Cancelar», Escape la cierra sin guardar y el
foco vuelve a «Guardar»; «Sí, cambiar» guarda y el aviso dice cuántas tareas han pasado. Sin
JavaScript, la misma pregunta en una página. axe WCAG 2.2 AA y sin desplazamiento horizontal
en 360×640, 1280×800 y 1366×768.

Se lanzan con:  pytest -m e2e tests/e2e/test_cambiar_tutor.py
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from apps.agenda import servicios as agenda
from apps.usuarios.models import Estudiante, Usuario
from tests.e2e.ayudas import sin_errores_axe
from tests.e2e.test_accesibilidad_usuarios import RESOLUCIONES, con_sesion

pytestmark = pytest.mark.e2e

HOY = timezone.localdate()
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)
VINCULOS = reverse("usuarios:vinculos") + "?estudiante=A01"


@pytest.fixture
def admin(live_server, page, client, datos, monkeypatch):
    """El administrador, un día lectivo a las 08:00 (las tareas vigentes no dependen del día)."""
    momento = timezone.make_aware(datetime.combine(DIA, time(8, 0)))
    monkeypatch.setattr(agenda, "ahora", lambda: momento)
    con_sesion(page, live_server, client, Usuario.objects.get(username="admin"))
    return page


def tutor_de_lucia():
    return Estudiante.objects.get(codigo_estudiante="A01").tutor.username


def tamano(page, nombre):
    ancho, alto = RESOLUCIONES[nombre]
    page.set_viewport_size({"width": ancho, "height": alto})


def sin_scroll_horizontal(page, nombre):
    ancho = page.evaluate("document.documentElement.scrollWidth")
    assert ancho <= RESOLUCIONES[nombre][0], f"Scroll horizontal en {nombre}: {ancho}px"


def elegir_pedro_y_llegar_a_guardar(page):
    """Elige a Pedro en «Su tutor» y pasa de bloque (si no caben juntos) hasta «Guardar»."""
    page.locator("select[name=tutor]").select_option(label="Pedro Gómez Sanz")
    guardar = page.locator("button[name=accion][value=guardar]")
    for _ in range(5):
        if guardar.is_visible():
            break
        page.locator("[data-paginador='bloques'] [data-pag='1']").click()
        page.wait_for_timeout(150)
    expect(guardar).to_be_visible()
    return guardar


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_la_ventana_con_teclado(live_server, admin, nombre):
    page = admin
    tamano(page, nombre)
    page.goto(live_server.url + VINCULOS)
    guardar = elegir_pedro_y_llegar_a_guardar(page)

    # Con el teclado: «Guardar» abre la ventana y el foco empieza en «Cancelar».
    guardar.focus()
    page.keyboard.press("Enter")
    ventana = page.get_by_role("dialog", name="¿Cambiar el tutor de Lucía?")
    expect(ventana).to_be_visible()
    expect(ventana).to_contain_text("Su tutor será Pedro Gómez Sanz.")
    expect(ventana).to_contain_text("4 tareas de su agenda pasan a Pedro Gómez Sanz.")
    expect(ventana).to_contain_text("Ana Martín Ruiz deja de ver a Lucía.")
    expect(ventana).to_contain_text("Lucía entra igual y ve su agenda sin cambios.")
    expect(ventana.get_by_role("button", name="Cancelar")).to_be_focused()
    sin_errores_axe(page)
    sin_scroll_horizontal(page, nombre)

    # Escape: se cierra sin guardar y el foco vuelve a «Guardar».
    page.keyboard.press("Escape")
    expect(ventana).to_be_hidden()
    expect(guardar).to_be_focused()
    assert tutor_de_lucia() == "tutor"

    # «Cancelar» con Enter: lo mismo.
    page.keyboard.press("Enter")
    expect(ventana).to_be_visible()
    page.keyboard.press("Enter")
    expect(ventana).to_be_hidden()
    expect(guardar).to_be_focused()
    assert tutor_de_lucia() == "tutor"

    # Tab hasta «Sí, cambiar» y Enter: se guarda y el aviso dice cuántas han pasado.
    page.keyboard.press("Enter")
    expect(ventana.get_by_role("button", name="Cancelar")).to_be_focused()
    page.keyboard.press("Tab")
    expect(ventana.get_by_role("button", name="Sí, cambiar")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.get_by_text("4 tareas han pasado a Pedro.")).to_be_visible()
    assert tutor_de_lucia() == "tutor2"
    sin_errores_axe(page)


def test_sin_cambiar_de_tutor_no_sale_la_ventana(live_server, admin):
    page = admin
    tamano(page, "ordenador")
    page.goto(live_server.url + VINCULOS)
    page.locator("button[name=accion][value=quitar]").click()  # quita a la familiar
    guardar = page.locator("button[name=accion][value=guardar]")
    guardar.click()
    expect(page.get_by_text("Vínculos de Lucía Fernández")).to_be_visible()
    expect(page.locator("dialog#confirmar-tutor")).to_be_hidden()
    assert Estudiante.objects.get(codigo_estudiante="A01").familiar is None


def test_sin_javascript_la_pregunta_es_una_pagina(live_server, browser, client, datos):
    """Sin JavaScript, «Guardar» lleva a la página con la misma pregunta. Aquí no se puede
    evaluar nada en la página (axe se prueba en la siguiente): solo lo que se ve y se envía."""
    client.force_login(Usuario.objects.get(username="admin"))
    contexto = browser.new_context(
        java_script_enabled=False, viewport={"width": 360, "height": 640}
    )
    contexto.add_cookies(
        [{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}]
    )
    page = contexto.new_page()
    page.goto(live_server.url + VINCULOS)
    page.locator("select[name=tutor]").select_option(label="Pedro Gómez Sanz")
    page.locator("button[name=accion][value=guardar]").click()
    expect(page.get_by_role("heading", name="¿Cambiar el tutor de Lucía?")).to_be_visible()
    expect(page.get_by_text("4 tareas de su agenda pasan a Pedro Gómez Sanz.")).to_be_visible()
    # El foco empieza en «Cancelar» con `autofocus`, que no necesita JavaScript.
    expect(page.get_by_role("link", name="Cancelar")).to_have_attribute("autofocus", "")
    assert tutor_de_lucia() == "tutor"
    page.get_by_role("button", name="Sí, cambiar").click()
    expect(page.get_by_text("4 tareas han pasado a Pedro.")).to_be_visible()
    assert tutor_de_lucia() == "tutor2"
    contexto.close()


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_la_pagina_de_la_pregunta_en_cada_tamano(live_server, admin, nombre):
    """La misma página, con JavaScript pero sin `usuarios.js` (la ventana no se abre y el
    formulario llega al servidor): foco en «Cancelar», axe y sin desplazamiento horizontal."""
    page = admin
    page.route("**/usuarios.js", lambda ruta: ruta.abort())
    tamano(page, nombre)
    page.goto(live_server.url + VINCULOS)
    elegir_pedro_y_llegar_a_guardar(page).click()
    expect(page.get_by_role("heading", name="¿Cambiar el tutor de Lucía?")).to_be_visible()
    expect(page.get_by_role("link", name="Cancelar")).to_be_focused()
    sin_errores_axe(page)
    sin_scroll_horizontal(page, nombre)
    page.get_by_role("link", name="Cancelar").click()
    expect(page.locator("select[name=tutor]")).to_be_visible()
    assert tutor_de_lucia() == "tutor"
