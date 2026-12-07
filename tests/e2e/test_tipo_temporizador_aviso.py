"""Pruebas en navegador de HU-07-06 · Elegir el tipo de temporizador y de aviso (AGENDA-107).

Comprueba con Playwright + axe + encuadre (`revisar`, decisión 0007):
- Las categorías «Tipo de temporizador» y «Tipo de aviso» encuadran sin desplazamiento en las 6
  resoluciones y con el peor perfil (`PEOR_PERFIL`, letra 32 y botones 88), en todas sus páginas.
- Al alcanzar el umbral de 5 minutos, `visual_sonido` reproduce el sonido, `visual` solo muestra
  el aviso sin sonido ni voz, y `visual_voz` pronuncia el aviso con `speechSynthesis`.
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from apps.agenda import servicios
from apps.horario import servicios as horario_servicios
from apps.perfil.models import Paleta, TipoAvisoTiempo, TipoTemporizador
from apps.usuarios.models import Estudiante, Usuario
from tests.e2e.ayudas import PEOR_PERFIL, RESOLUCIONES, con_sesion, ir_a, revisar

pytestmark = pytest.mark.e2e

HOY = timezone.localdate()
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)

ESPIA_MEDIOS = """
window.__sonidos = 0;
window.__voces = [];
HTMLMediaElement.prototype.play = function () {
  if (
    this.hasAttribute("data-temporizador-audio") ||
    this.hasAttribute("data-aviso-previo-audio")
  ) {
    window.__sonidos += 1;
  }
  return Promise.resolve();
};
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
      window.__voces.push(frase.text);
      if (typeof frase.onstart === "function") frase.onstart();
    },
  },
});
"""


def a_las(hora, minuto=0, segundo=0):
    return timezone.make_aware(datetime.combine(DIA, time(hora, minuto, segundo)))


@pytest.mark.parametrize("resolucion", RESOLUCIONES)
def test_paneles_tipo_temporizador_y_tipo_aviso_encuadran_en_las_seis_resoluciones(
    live_server, page, client, datos, resolucion
):
    """«Tipo de temporizador» y «Tipo de aviso» encuadran en los 6 tamaños con el peor perfil."""
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    ancho, alto = RESOLUCIONES[resolucion]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(live_server.url + reverse("perfil:editar", args=[PEOR_PERFIL]))

    for clave in ("tipo_temporizador", "tipo_aviso"):
        ir_a(page, f'[data-abrir="{clave}"]')
        page.locator(f'[data-abrir="{clave}"]').click()
        expect(page.locator(f'[data-panel="{clave}"]')).to_be_visible()
        revisar(page)

        siguiente = page.locator(f'[data-paginador="opciones-{clave}"] [data-pag="1"]')
        while siguiente.is_visible() and not siguiente.is_disabled():
            siguiente.click()
            revisar(page)

        page.locator("[data-perfil-atras]").click()


@pytest.mark.parametrize(
    "tipo_aviso, sonidos_esperados, voces_esperadas",
    [
        (TipoAvisoTiempo.VISUAL_SONIDO, 1, []),
        (TipoAvisoTiempo.VISUAL, 0, []),
        (TipoAvisoTiempo.VISUAL_VOZ, 0, ["¡Quedan 5 minutos!"]),
    ],
)
def test_pa2_tipo_aviso_en_navegador_sonido_solo_visual_o_voz(
    live_server, page, client, datos, monkeypatch, tipo_aviso, sonidos_esperados, voces_esperadas
):
    """PA2 en navegador: al entrar en los últimos 5 min aplica sonido, solo visual o voz."""
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 24, 59))
    monkeypatch.setattr(horario_servicios, "ahora", lambda: a_las(12, 24, 59))

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    lucia.perfil.paleta = Paleta.ESTANDAR
    lucia.perfil.baja_sobrecarga_sensorial = False
    lucia.perfil.usa_lector_pantalla = False
    lucia.perfil.sonidos_activos = True
    lucia.perfil.tipo_temporizador = TipoTemporizador.RADIAL
    lucia.perfil.tipo_aviso = tipo_aviso
    lucia.perfil.save()

    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar.pk, a_las(12, 5))

    con_sesion(page, live_server, client, lucia.usuario)
    page.add_init_script(ESPIA_MEDIOS)
    page.clock.install()
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(live_server.url + reverse("agenda:detalle", args=[regar.pk]))

    aviso = page.locator("[data-temporizador-aviso]")
    expect(aviso).to_be_hidden()

    page.clock.run_for(2_000)
    expect(aviso).to_be_visible()
    assert page.evaluate("window.__sonidos") == sonidos_esperados
    assert page.evaluate("window.__voces") == voces_esperadas
    revisar(page)
