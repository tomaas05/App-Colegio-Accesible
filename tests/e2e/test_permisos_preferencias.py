"""HU-04-05 (AGENDA-250) en el navegador: el tutor marca qué puede cambiar Sofía y ella lo
cambia en «Mi pantalla». Sofía (A03) es el peor perfil: letra 32, botones 88 y alto contraste.

En los 6 tamaños de revisión y en la tableta en vertical (768×1024): axe sin fallos, sin
desplazamiento, nada fuera de su caja y objetivos de 48 px o más (ayudas.revisar).
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from apps.agenda import servicios as agenda
from apps.horario import servicios as horario
from apps.perfil.models import AJUSTES_DEL_TUTOR, TipoTemporizador
from apps.usuarios.models import Estudiante, Usuario
from tests.e2e.ayudas import PEOR_PERFIL, RESOLUCIONES, con_sesion, ir_a, revisar

pytestmark = pytest.mark.e2e

TAMANOS = {**RESOLUCIONES, "tablet-vertical": (768, 1024)}
HOY = timezone.localdate()
DIA = next(HOY + timedelta(days=n) for n in range(1, 8) if (HOY + timedelta(days=n)).weekday() < 5)


def a_las(hora, minuto=0):
    return timezone.make_aware(datetime.combine(DIA, time(hora, minuto)))


def tamano(page, nombre):
    ancho, alto = TAMANOS[nombre]
    page.set_viewport_size({"width": ancho, "height": alto})


@pytest.fixture
def sofia(datos, monkeypatch):
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(12, 5))
    monkeypatch.setattr(horario, "ahora", lambda: a_las(12, 5))
    return Estudiante.objects.get(codigo_estudiante=PEOR_PERFIL)


def abrir_categoria(page, clave):
    ir_a(page, f'[data-abrir="{clave}"]')
    page.click(f'[data-abrir="{clave}"]')


# --- El tutor --------------------------------------------------------------------------------


@pytest.mark.parametrize("nombre", TAMANOS)
def test_el_tutor_permite_el_tipo_de_temporizador_y_no_los_avisos(
    live_server, page, client, sofia, nombre
):
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    tamano(page, nombre)
    page.goto(live_server.url + reverse("perfil:editar", args=[PEOR_PERFIL]))
    revisar(page)

    # Los ajustes del tutor: sin casilla y, en su tarjeta, «Solo el tutor».
    for clave in AJUSTES_DEL_TUTOR:
        abrir_categoria(page, clave)
        panel = page.locator(f'[data-panel="{clave}"]')
        expect(panel).to_be_visible()
        expect(panel.locator("input[name=puede_cambiar]")).to_have_count(0)
        revisar(page)
        page.click("[data-perfil-atras]")

    abrir_categoria(page, "tipo_temporizador")
    panel = page.locator('[data-panel="tipo_temporizador"]')
    revisar(page)
    casilla = panel.get_by_label("Sofía puede cambiarlo")
    ir_a(page, '[data-panel="tipo_temporizador"] input[name=puede_cambiar]')
    casilla.check()
    page.click("[data-perfil-atras]")
    tarjeta = page.locator('[data-abrir="tipo_temporizador"]')
    expect(tarjeta.locator("[data-permiso-si]")).to_be_visible()
    with page.expect_navigation():
        page.get_by_role("button", name="Guardar perfil visual").click()

    sofia.perfil.refresh_from_db()
    assert sofia.perfil.puede_cambiar == ["tipo_temporizador"]


@pytest.mark.parametrize("nombre", TAMANOS)
def test_con_la_letra_de_sofia_cabe_cada_categoria(live_server, page, client, sofia, nombre):
    """Cada pantalla de la lista de categorías y cada panel, con la letra 32 y los botones 88
    de Sofía: una tarjeta larga («Mostrar u ocultar el temporizador») o una casilla con una
    frase larga no pueden tapar el paginador ni desplazar la pantalla."""
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    tamano(page, nombre)
    page.goto(live_server.url + reverse("perfil:editar", args=[PEOR_PERFIL]))
    claves = page.locator("[data-abrir]").evaluate_all("bs => bs.map((b) => b.dataset.abrir)")
    siguiente = page.locator("[data-paginador='categorias'] [data-pag='1']")
    for _ in claves:
        revisar(page)
        if not siguiente.is_visible() or siguiente.is_disabled():
            break
        siguiente.click()
    for clave in claves:
        abrir_categoria(page, clave)
        expect(page.locator(f'[data-panel="{clave}"]')).to_be_visible()
        revisar(page)
        page.click("[data-perfil-atras]")


def test_al_marcar_los_avisos_la_tarjeta_los_cuenta(live_server, page, client, sofia):
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    tamano(page, "tablet-horizontal")
    page.goto(live_server.url + reverse("perfil:editar", args=[PEOR_PERFIL]))
    valor = page.locator('[data-abrir="avisos"] [data-cuenta-de]')
    expect(valor).to_have_text("3 de 3 activados")
    abrir_categoria(page, "avisos")
    page.get_by_label("Aviso cuando queda 1 minuto").uncheck()
    page.click("[data-perfil-atras]")
    expect(valor).to_have_text("2 de 3 activados")
    expect(page.locator("[data-perfil-pendiente]")).to_contain_text("cambios sin guardar")


# --- Sofía, en «Mi pantalla» -----------------------------------------------------------------


@pytest.mark.parametrize("nombre", TAMANOS)
def test_sofia_cambia_el_tipo_de_temporizador_en_mi_pantalla(
    live_server, page, client, sofia, nombre
):
    sofia.perfil.puede_cambiar = ["tamano_letra", "tipo_temporizador"]
    sofia.perfil.save(update_fields=["puede_cambiar"])
    con_sesion(page, live_server, client, sofia.usuario)
    tamano(page, nombre)
    page.goto(live_server.url + reverse("perfil:mi_pantalla"))
    revisar(page, letra=True)
    categorias = page.locator(".mi-pantalla__categoria")
    expect(categorias).to_have_count(2)
    for texto in ["Avisos", "Baja sobrecarga", "Sonidos", "Tema"]:
        expect(page.locator("main")).not_to_contain_text(texto)

    ir_a(page, 'a[href="?categoria=tipo_temporizador"]')
    page.locator('a[href="?categoria=tipo_temporizador"]').click()
    revisar(page, letra=True)
    numerico = page.get_by_role("button", name="Numérico")
    ir_a(page, 'button[value="numerico"]')
    with page.expect_navigation():
        numerico.click()
    expect(page.get_by_role("status")).to_contain_text("Hecho: Numérico.")
    expect(page.get_by_role("button", name="Numérico")).to_have_attribute("aria-pressed", "true")
    revisar(page, letra=True)
    sofia.perfil.refresh_from_db()
    assert sofia.perfil.tipo_temporizador == TipoTemporizador.NUMERICO


def test_sofia_lo_hace_con_el_teclado(live_server, page, client, sofia):
    """Con teclado (o pulsador): el orden del DOM lleva a la categoría y a la opción."""
    sofia.perfil.puede_cambiar = ["tipo_temporizador"]
    sofia.perfil.save(update_fields=["puede_cambiar"])
    con_sesion(page, live_server, client, sofia.usuario)
    tamano(page, "tablet-horizontal")
    page.goto(live_server.url + reverse("perfil:mi_pantalla"))
    enlace = page.get_by_role("link", name="Tipo de temporizador")
    for _ in range(15):
        page.keyboard.press("Tab")
        if enlace.evaluate("e => e === document.activeElement"):
            break
    expect(enlace).to_be_focused()
    with page.expect_navigation():
        page.keyboard.press("Enter")
    radial = page.get_by_role("button", name="Radial")
    for _ in range(15):
        page.keyboard.press("Tab")
        if radial.evaluate("e => e === document.activeElement"):
            break
    expect(radial).to_be_focused()
    with page.expect_navigation():
        page.keyboard.press("Enter")
    expect(page.get_by_role("button", name="Radial")).to_have_attribute("aria-pressed", "true")
