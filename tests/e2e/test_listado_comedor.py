"""HU-05-05 · Listado del comedor (AGENDA-282, B68), en el navegador.

El administrador elige el día con el teclado, pulsa «Ver», pasa las clases con «Siguiente» si
no caben y descarga el PDF (`comedor-AAAA-MM-DD.pdf`). axe WCAG 2.2 AA y encuadre (sin
desplazamiento, nada se sale, objetivos de 48 px) en los siete tamaños de revisión, con un día
completo, uno incompleto y uno sin nada anotado, y con la letra del navegador a 32 px.

Se lanzan con:  pytest -m e2e tests/e2e/test_listado_comedor.py
"""

import io
from collections import Counter
from datetime import date, timedelta

import pytest
from django.urls import reverse
from playwright.sync_api import expect
from pypdf import PdfReader

from apps.centro import listado
from apps.centro.models import AsistenciaComedor, ClaseComedorTerminada
from apps.usuarios.models import Usuario
from tests.e2e.ayudas import RESOLUCIONES as COMUNES
from tests.e2e.ayudas import con_sesion, ir_a, revisar, sin_errores_axe

pytestmark = pytest.mark.e2e

# Los seis de siempre y la tableta en vertical (768×1024).
RESOLUCIONES = {**COMUNES, "tablet-vertical": (768, 1024)}

URL = reverse("centro:comedor_listado")


def dias_anotados():
    """{completo, incompleto, sin_nada}: los dos días de los datos de prueba y uno sin nada."""
    terminadas = Counter(ClaseComedorTerminada.objects.values_list("fecha", flat=True))
    completo = next(d for d, n in terminadas.items() if n == 2)
    incompleto = next(d for d, n in terminadas.items() if n == 1)
    sin_nada = completo - timedelta(days=1 if completo.isoweekday() > 1 else 3)
    return {"completo": completo, "incompleto": incompleto, "sin_nada": sin_nada}


@pytest.fixture
def admin(live_server, page, client, datos):
    con_sesion(page, live_server, client, Usuario.objects.get(username="admin"))
    return page


def tamano(page, nombre):
    ancho, alto = RESOLUCIONES[nombre]
    page.set_viewport_size({"width": ancho, "height": alto})


@pytest.mark.parametrize("cual", ["completo", "incompleto", "sin_nada"])
@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_b68_en_cada_tamano(live_server, admin, nombre, cual):
    page = admin
    tamano(page, nombre)
    dia = dias_anotados()[cual]
    page.goto(f"{live_server.url}{URL}?dia={dia:%Y-%m-%d}")
    expect(page.get_by_role("heading", name="Listado del comedor", level=1)).to_be_visible()
    revisar(page)
    if cual == "sin_nada":
        expect(page.get_by_text("Ese día no se anotó nada en el comedor.")).to_be_visible()
        expect(page.get_by_role("link", name="Descargar PDF")).to_have_count(0)
        return
    # La última clase y el total se alcanzan pasando de página (sin desplazarse).
    ir_a(page, "#clases-listado > tr:nth-last-child(2)")
    expect(page.locator("#clases-listado > tr:nth-last-child(2)")).to_contain_text("PTVAL 2")
    revisar(page)
    ir_a(page, "#clases-listado > tr:last-child")
    expect(page.locator("#clases-listado > tr:last-child")).to_contain_text("Total del centro")
    revisar(page)
    expect(page.get_by_role("link", name="Descargar PDF")).to_be_visible()
    if cual == "incompleto":
        expect(page.get_by_text("Listado incompleto: faltan por anotar PTVAL 2.")).to_be_visible()


def test_b68_una_fecha_larga_tambien_cabe(live_server, admin):
    """«Miércoles, 9 de diciembre» ocupa más que «Lunes, 7 de…»: a 360×640 se pasaba 2 px y la
    prueba de arriba fallaba solo algunos días del año."""
    dia = date(2026, 12, 9)
    incompleto = dias_anotados()["incompleto"]
    if incompleto != dia:
        for modelo in (ClaseComedorTerminada, AsistenciaComedor):
            modelo.objects.filter(fecha=dia).delete()
            modelo.objects.filter(fecha=incompleto).update(fecha=dia)
    tamano(admin, "movil-360")
    admin.goto(f"{live_server.url}{URL}?dia={dia:%Y-%m-%d}")
    expect(admin.get_by_text("Listado incompleto: faltan por anotar PTVAL 2.")).to_be_visible()
    revisar(admin)


def test_con_el_teclado_elegir_el_dia_ver_y_descargar(live_server, admin, tmp_path):
    page = admin
    tamano(page, "ordenador")
    dia = dias_anotados()["incompleto"]
    page.goto(live_server.url + URL)
    campo = page.get_by_label("Día")
    campo.focus()
    campo.fill(dia.isoformat())  # el control de fecha nativo; con el teclado, sus flechas
    # Intro dentro del campo envía el formulario (como «Ver»). Tab no sirve para llegar a
    # «Ver»: en el control de fecha pasa del día al mes y al año.
    page.keyboard.press("Enter")
    corto = listado.del_dia(dia).texto_corto
    nombre = f"Vista previa del {corto[0].upper()}{corto[1:]} de {dia.year}: 6 comen hasta ahora"
    expect(page.get_by_role("heading", name=nombre)).to_be_visible()
    assert f"dia={dia:%Y-%m-%d}" in page.url

    descargar = page.get_by_role("link", name="Descargar PDF")
    descargar.focus()
    with page.expect_download() as descarga:
        page.keyboard.press("Enter")
    assert descarga.value.suggested_filename == f"comedor-{dia:%Y-%m-%d}.pdf"
    archivo = tmp_path / descarga.value.suggested_filename
    descarga.value.save_as(archivo)
    lector = PdfReader(io.BytesIO(archivo.read_bytes()))
    texto = " ".join(lector.pages[0].extract_text().split())
    assert "Listado incompleto: faltan por anotar PTVAL 2." in texto
    assert "6 comen hasta ahora" in texto


def test_una_fecha_no_valida_se_dice_junto_al_campo(live_server, admin):
    page = admin
    tamano(page, "movil-360")
    page.goto(f"{live_server.url}{URL}?dia=2026-02-30")
    campo = page.get_by_label("Día")
    expect(campo).to_have_attribute("aria-invalid", "true")
    expect(page.get_by_text("Esa fecha no es válida.")).to_be_visible()
    revisar(page)


@pytest.fixture
def page_letra_32(browser_type, browser_type_launch_args):
    """Un navegador con la letra por defecto a 32 px (ajuste del navegador, no CSS)."""
    argumentos = {**browser_type_launch_args}
    argumentos["args"] = [*argumentos.get("args", []), "--blink-settings=defaultFontSize=32"]
    navegador = browser_type.launch(**argumentos)
    yield navegador.new_page()
    navegador.close()


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_con_la_letra_del_navegador_a_32(live_server, page_letra_32, client, datos, nombre):
    """Como en las demás pantallas de adulto (test_accesibilidad_estructura): axe y nada se
    sale a lo ancho. A lo alto, con esa letra en un móvil no cabe ni una clase y paginar.js
    deja desplazar <main> (su último recurso): el texto nunca se corta."""
    page = page_letra_32
    con_sesion(page, live_server, client, Usuario.objects.get(username="admin"))
    tamano(page, nombre)
    dia = dias_anotados()["incompleto"]
    page.goto(f"{live_server.url}{URL}?dia={dia:%Y-%m-%d}")
    assert page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)") == 32
    sin_errores_axe(page)
    ancho = page.evaluate("document.documentElement.scrollWidth")
    assert ancho <= RESOLUCIONES[nombre][0], f"Se sale a lo ancho: {ancho} px"
    expect(page.get_by_role("link", name="Descargar PDF")).to_have_count(1)
