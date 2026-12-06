"""Pruebas en navegador de HU-04-04 · Activar el modo de baja sobrecarga sensorial (AGENDA-245).

Comprueba con Playwright + axe + encuadre (`revisar`, decisión 0007):
- La nueva categoría «Baja sobrecarga» en `/perfil/<codigo>/` y en «Mi pantalla» en las 6
  resoluciones y con el peor perfil (`PEOR_PERFIL`, letra 32 y botones 88).
- Con el modo activo: exactamente 1 tarea visible por pantalla en `/agenda/` (con avance de 1
  en 1 con las flechas laterales), cero sonidos de aviso y cero animaciones/transiciones CSS.
"""

from datetime import datetime, time

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from apps.agenda import servicios
from apps.horario import servicios as horario_servicios
from apps.perfil.models import TipoTemporizador
from apps.usuarios.models import Estudiante, Usuario
from tests.e2e.ayudas import PEOR_PERFIL, RESOLUCIONES, con_sesion, revisar

pytestmark = pytest.mark.e2e


def a_las(hora, minuto=0, segundo=0):
    return timezone.make_aware(datetime.combine(timezone.localdate(), time(hora, minuto, segundo)))


@pytest.mark.parametrize("resolucion", RESOLUCIONES)
def test_panel_baja_sobrecarga_tutor_encuadrado_con_peor_perfil(
    live_server, page, client, datos, resolucion
):
    """El panel «Baja sobrecarga» del tutor cabe sin desplazarse ni solaparse en los 6 tamaños."""
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    ancho, alto = RESOLUCIONES[resolucion]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(live_server.url + reverse("perfil:editar", args=[PEOR_PERFIL]))

    # La categoría puede estar en otra página del paginador en móvil.
    from tests.e2e.ayudas import ir_a

    ir_a(page, '[data-abrir="baja_sobrecarga"]')
    page.locator('[data-abrir="baja_sobrecarga"]').click()
    expect(page.locator('[data-panel="baja_sobrecarga"]')).to_be_visible()
    revisar(page)


@pytest.mark.parametrize("resolucion", RESOLUCIONES)
def test_agenda_con_baja_sobrecarga_muestra_una_tarea_por_pantalla_y_encuadra(
    live_server, page, client, datos, monkeypatch, resolucion
):
    """PA1 en navegador real: 1 sola tarea visible por pantalla en los 6 tamaños con peor perfil."""
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))
    monkeypatch.setattr(horario_servicios, "ahora", lambda: a_las(10, 35))

    sofia = Estudiante.objects.get(codigo_estudiante=PEOR_PERFIL)
    sofia.perfil.baja_sobrecarga_sensorial = True
    sofia.perfil.max_tarjetas = 4
    sofia.perfil.save()

    con_sesion(page, live_server, client, sofia.usuario)
    ancho, alto = RESOLUCIONES[resolucion]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(live_server.url + reverse("agenda:dia"))

    visibles = page.locator("#tareas > li:visible")
    expect(visibles).to_have_count(1)
    revisar(page, letra=True)


def test_baja_sobrecarga_sin_sonidos_ni_animaciones_y_vuelve_al_desactivar(
    live_server, page, client, datos, monkeypatch
):
    """PA2 y PA3 en navegador: ni sonidos ni animaciones/transiciones con el modo activo."""
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 24, 59))

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    lucia.perfil.sonidos_activos = True
    lucia.perfil.baja_sobrecarga_sensorial = True
    lucia.perfil.tipo_temporizador = TipoTemporizador.LINEAL
    lucia.perfil.max_tarjetas = 3
    lucia.perfil.save()

    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar.pk, a_las(12, 5))

    con_sesion(page, live_server, client, lucia.usuario)
    page.add_init_script(
        "window.__sonidos = 0;"
        "HTMLMediaElement.prototype.play = function () {"
        "  window.__sonidos += 1; return Promise.resolve(); };"
    )
    page.clock.install()
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(live_server.url + reverse("agenda:detalle", args=[regar.pk]))

    # Al entrar en el umbral de 5 min aparece el aviso visual, pero NO suena ningún audio.
    page.clock.run_for(2_000)
    expect(page.locator("[data-temporizador-aviso]")).to_be_visible()
    assert page.evaluate("window.__sonidos") == 0

    # La barra de progreso no tiene transición CSS activa.
    duracion_transicion = page.evaluate(
        "getComputedStyle(document.querySelector('[data-temporizador-relleno]')).transitionDuration"
    )
    assert duracion_transicion == "0s"
    revisar(page)

    # En la pantalla «¡Bravo!» tras terminar una tarea, tampoco se anima el dibujo.
    servicios.terminar(lucia, regar.pk, a_las(12, 26))
    page.goto(live_server.url + reverse("agenda:bravo", args=[regar.pk]))
    animacion = page.evaluate(
        "getComputedStyle(document.querySelector('.bravo__dibujo')).animationName"
    )
    assert animacion == "none"
    revisar(page)

    # PA3: al desactivar el modo, vuelven las 3 tarjetas y la animación normal.
    lucia.perfil.baja_sobrecarga_sensorial = False
    lucia.perfil.save(update_fields=["baja_sobrecarga_sensorial"])
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))
    page.goto(live_server.url + reverse("agenda:dia"))
    assert page.locator("#tareas > li:visible").count() == 3


def test_mi_pantalla_baja_sobrecarga_encuadra_con_peor_perfil(live_server, page, client, datos):
    """El alumno con permiso abre «Baja sobrecarga» en «Mi pantalla» sin fallos de encuadre."""
    sofia = Estudiante.objects.get(codigo_estudiante=PEOR_PERFIL)
    sofia.perfil.puede_cambiar = ["baja_sobrecarga"]
    sofia.perfil.save(update_fields=["puede_cambiar"])

    con_sesion(page, live_server, client, sofia.usuario)
    page.set_viewport_size({"width": 360, "height": 640})
    page.goto(live_server.url + reverse("perfil:mi_pantalla") + "?categoria=baja_sobrecarga")
    expect(page.get_by_role("button", name="Sí")).to_be_visible()
    expect(page.get_by_role("button", name="No")).to_be_visible()
    revisar(page, letra=True)
