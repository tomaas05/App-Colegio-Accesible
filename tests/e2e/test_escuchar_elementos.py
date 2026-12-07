"""Pruebas en navegador de HU-04-03 · Oír el nombre de un botón o de una tarea (AGENDA-240).

Comprueba con Playwright + axe + encuadre (`revisar`, decisión 0007):
- PA1: activar «Escuchar» y tocar un botón dice su nombre sin ejecutar su acción.
- PA2: activar «Escuchar» y tocar una tarea dice su nombre sin cambiar de pantalla.
- PA3: usa la voz del dispositivo (`window.speechSynthesis` en español).
- PA4: con baja sobrecarga sensorial activa, nada suena por sí solo al abrir pantallas.
- Encuadre en las 6 resoluciones con el peor perfil (letra 32 y botones 88).
"""

from datetime import datetime, time

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from apps.agenda import servicios
from apps.horario import servicios as horario_servicios
from apps.usuarios.models import Estudiante
from tests.e2e.ayudas import PEOR_PERFIL, RESOLUCIONES, con_sesion, revisar

pytestmark = pytest.mark.e2e

ESPIA_VOZ = """
window.__frasesLeidas = [];
window.SpeechSynthesisUtterance = function (texto) {
  this.text = texto;
  this.lang = "";
  this.voice = null;
};
Object.defineProperty(window, "speechSynthesis", {
  configurable: true,
  value: {
    speaking: false,
    pending: false,
    paused: false,
    getVoices: function () {
      return [{ name: "Mónica", lang: "es-ES" }];
    },
    cancel: function () {},
    resume: function () {},
    speak: function (frase) {
      window.__frasesLeidas.push({ texto: frase.text, lang: frase.lang });
      if (typeof frase.onstart === "function") frase.onstart();
    },
  },
});
"""


def a_las(hora, minuto=0):
    return timezone.make_aware(datetime.combine(timezone.localdate(), time(hora, minuto)))


def test_pa1_pa2_pa3_oir_nombre_de_boton_y_de_tarea_con_voz_del_dispositivo(
    live_server, page, client, datos, monkeypatch
):
    """PA1, PA2 y PA3: en modo escucha se oye el nombre del botón y el de la tarea sin navegar."""
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))
    monkeypatch.setattr(horario_servicios, "ahora", lambda: a_las(10, 35))

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    con_sesion(page, live_server, client, lucia.usuario)
    page.add_init_script(ESPIA_VOZ)
    page.set_viewport_size({"width": 1280, "height": 800})
    url_agenda = live_server.url + reverse("agenda:dia")
    page.goto(url_agenda)

    # Nada suena al cargar.
    assert page.evaluate("window.__frasesLeidas") == []

    boton_modo = page.locator("[data-modo-voz]")
    expect(boton_modo).to_be_visible()
    expect(boton_modo).to_have_attribute("aria-pressed", "false")

    # Activa el modo «Escuchar».
    boton_modo.click()
    expect(boton_modo).to_have_attribute("aria-pressed", "true")
    revisar(page)

    # PA1: toca el botón de volver «Mi horario» → oye su nombre y sigue en /agenda/.
    page.locator("a.volver-picto").click()
    assert page.url == url_agenda
    frases = page.evaluate("window.__frasesLeidas")
    assert len(frases) == 1
    assert "Mi horario" in frases[0]["texto"]
    assert frases[0]["lang"].lower().startswith("es")

    # PA2: toca la tarjeta de tarea «Lavarse las manos» → oye su nombre y sigue en /agenda/.
    page.locator(".tarjeta", has_text="Lavarse las manos").click()
    assert page.url == url_agenda
    frases = page.evaluate("window.__frasesLeidas")
    assert len(frases) == 2
    assert frases[1]["texto"] == "Lavarse las manos"
    assert frases[1]["lang"].lower().startswith("es")

    # Al volver a pulsar el botón se desactiva el modo y la tarjeta ya abre la tarea normal.
    boton_modo.click()
    expect(boton_modo).to_have_attribute("aria-pressed", "false")
    page.locator(".tarjeta", has_text="Lavarse las manos").click()
    assert "/agenda/tarea/" in page.url


def test_pa4_con_baja_sobrecarga_nada_suena_por_si_solo(
    live_server, page, client, datos, monkeypatch
):
    """PA4: con baja sobrecarga sensorial activa, ninguna pantalla habla sola."""
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))
    monkeypatch.setattr(horario_servicios, "ahora", lambda: a_las(10, 35))

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    lucia.perfil.baja_sobrecarga_sensorial = True
    lucia.perfil.save(update_fields=["baja_sobrecarga_sensorial"])

    con_sesion(page, live_server, client, lucia.usuario)
    page.add_init_script(ESPIA_VOZ)
    page.set_viewport_size({"width": 1280, "height": 800})

    manos = lucia.asignaciones.get(tarea__nombre="Lavarse las manos")
    for ruta in (
        reverse("horario:inicio"),
        reverse("agenda:dia"),
        reverse("agenda:detalle", args=[manos.pk]),
    ):
        page.goto(live_server.url + ruta)
        page.wait_for_timeout(150)
        assert page.evaluate("window.__frasesLeidas") == []


@pytest.mark.parametrize("resolucion", RESOLUCIONES)
@pytest.mark.parametrize("pantalla", ["inicio", "agenda"])
def test_boton_escuchar_encuadra_en_las_seis_resoluciones_con_peor_perfil(
    live_server, page, client, datos, monkeypatch, resolucion, pantalla
):
    """Con letra 32 y botones 88 (y sin lector de pantalla), el botón «Escuchar» encuadra."""
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))
    monkeypatch.setattr(horario_servicios, "ahora", lambda: a_las(10, 35))

    sofia = Estudiante.objects.get(codigo_estudiante=PEOR_PERFIL)
    sofia.perfil.usa_lector_pantalla = False
    sofia.perfil.save(update_fields=["usa_lector_pantalla"])

    con_sesion(page, live_server, client, sofia.usuario)
    page.add_init_script(ESPIA_VOZ)
    ancho, alto = RESOLUCIONES[resolucion]
    page.set_viewport_size({"width": ancho, "height": alto})

    ruta = reverse("horario:inicio") if pantalla == "inicio" else reverse("agenda:dia")
    page.goto(live_server.url + ruta)
    expect(page.locator("[data-modo-voz]")).to_be_visible()
    revisar(page, letra=True)
