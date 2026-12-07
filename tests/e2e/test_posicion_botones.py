"""HU-04-06 en el navegador: con los botones arriba, se ven encima del contenido y el pulsador
llega a ellos antes. Sofía (A03) es el peor perfil: letra 32, botones 88 y alto contraste.

En los 6 tamaños de revisión, en «Tarea» (la mochila, con pasos, en curso) y en «Tareas de
hoy»: axe sin fallos, sin desplazamiento, nada fuera de su caja y objetivos de 48 px o más
(ayudas.revisar), y los botones por encima del contenido. Las demás pantallas del alumno se
comprueban pasando todas las pruebas de navegador con DESPEGA_POSICION_BOTONES=arriba.
"""

import os
from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.horario import servicios as horario
from apps.usuarios.models import Estudiante

from .ayudas import PEOR_PERFIL, RESOLUCIONES, con_sesion, revisar

pytestmark = pytest.mark.e2e

HOY = timezone.localdate()
DIA = next(HOY + timedelta(days=n) for n in range(1, 8) if (HOY + timedelta(days=n)).weekday() < 5)


def a_las(hora, minuto=0):
    return timezone.make_aware(datetime.combine(DIA, time(hora, minuto)))


@pytest.fixture
def sofia_arriba(datos, monkeypatch, page, live_server, client):
    """Sofía con los botones arriba, a las 9:05 con «Preparar la mochila» empezada."""
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(9, 5))
    monkeypatch.setattr(horario, "ahora", lambda: a_las(9, 5))
    sofia = Estudiante.objects.get(codigo_estudiante=PEOR_PERFIL)
    sofia.perfil.posicion_botones = "arriba"
    sofia.perfil.save(update_fields=["posicion_botones"])
    mochila = sofia.asignaciones.get(tarea__nombre="Preparar la mochila")
    agenda.empezar(sofia, mochila.pk)
    con_sesion(page, live_server, client, sofia.usuario)
    return mochila


# Ya conocido en el equipo (test_encuadre, test_agenda_del_alumno): con el peor perfil, la
# tarea con pasos en curso no cabe en un móvil pequeño, esté donde esté la zona de botones.
NO_CABE = {"movil-360", "iphone-15-safari"}


def _pendiente(request, nombre):
    if nombre in NO_CABE:
        request.applymarker(
            pytest.mark.xfail(strict=True, reason="«Hacerla» no cabe en un móvil pequeño")
        )


def _ver(page, live_server, url, nombre):
    ancho, alto = RESOLUCIONES[nombre]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(live_server.url + url)
    page.wait_for_load_state("networkidle")


def _arriba(page, botones, contenido):
    """La parte de arriba de los botones está por encima de la del contenido (lo visible)."""
    caja_b = page.locator(botones).first.bounding_box()
    caja_c = page.locator(contenido).first.bounding_box()
    assert caja_b and caja_c, (botones, contenido)
    assert caja_b["y"] < caja_c["y"], (botones, caja_b, contenido, caja_c)


def _foco_antes(page, primero, despues):
    """En el orden del barrido (el del HTML), `primero` llega antes que `despues`."""
    assert page.evaluate(
        """([a, b]) => {
          const x = document.querySelector(a), y = document.querySelector(b);
          return Boolean(x.compareDocumentPosition(y) & Node.DOCUMENT_POSITION_FOLLOWING);
        }""",
        [primero, despues],
    )


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_en_la_tarea_los_botones_van_arriba(request, live_server, page, sofia_arriba, nombre):
    _pendiente(request, nombre)
    _ver(page, live_server, reverse("agenda:detalle", args=[sofia_arriba.pk]), nombre)
    assert page.locator("html").get_attribute("data-posicion-botones") == "arriba"
    revisar(page, True)
    _foco_antes(page, ".zona-botones", ".pasos-zona")
    _arriba(page, ".zona-botones", ".pasos-zona")


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_en_tareas_de_hoy_el_pie_va_arriba(live_server, page, sofia_arriba, nombre):
    _ver(page, live_server, reverse("agenda:dia"), nombre)
    revisar(page, True)
    _foco_antes(page, ".pie--agenda", ".con-flechas")


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_con_abajo_sigue_como_siempre(request, live_server, page, sofia_arriba, nombre):
    if os.environ.get("DESPEGA_POSICION_BOTONES"):
        pytest.skip("DESPEGA_POSICION_BOTONES fuerza la misma posición para todos")
    _pendiente(request, nombre)
    sofia = Estudiante.objects.get(codigo_estudiante=PEOR_PERFIL)
    sofia.perfil.posicion_botones = "abajo"
    sofia.perfil.save(update_fields=["posicion_botones"])
    _ver(page, live_server, reverse("agenda:detalle", args=[sofia_arriba.pk]), nombre)
    revisar(page, True)
    _foco_antes(page, ".pasos-zona", ".zona-botones")
