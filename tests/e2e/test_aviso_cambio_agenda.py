"""HU-07-05 · Recibir un aviso de un cambio en mi agenda, en el navegador.

Un adulto cancela una tarea de mañana del alumno: en la pantalla en la que esté le sale una
ventana con el pictograma y una frase (qué cambia y qué hará en su lugar). «Entendido» la cierra,
lo deja apuntado y sigue en la misma pantalla. Esc la cierra sin apuntarlo: vuelve a salir.

En los tamaños de revisión, con el perfil por defecto (Hugo) y con el peor (Sofía: letra 32,
botones 88, alto contraste): axe, sin desplazamiento, nada fuera de su caja y objetivos de 48 px
o más; y la ventana entera, sin desplazarse. También con los botones arriba (HU-04-06).
Se lanzan con:  pytest -m e2e tests/e2e/test_aviso_cambio_agenda.py
"""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from apps.agenda import avisos_cambio
from apps.comun.models import Notificacion, TipoAviso, avisar
from apps.perfil.models import Perfil, PosicionBotones
from apps.usuarios.models import Estudiante
from tests.e2e.ayudas import PEOR_PERFIL, RESOLUCIONES, con_sesion, revisar

pytestmark = pytest.mark.e2e

ESTUDIANTES = {"defecto": "A04", "peor": PEOR_PERFIL}
VENTANA = "dialog#aviso-cambio-ventana[open]"


def manana():
    return timezone.localdate() + timedelta(days=1)


def cancelar_manana(est, nombre="Lavarse las manos"):
    """Lo que hace HU-03-05 al cancelar una tarea de mañana: el aviso al alumno."""
    asignacion = est.asignaciones.get(tarea__nombre=nombre)
    return avisar(
        est.usuario,
        avisos_cambio.cancelada_un_dia(est, asignacion, manana(), asignacion.hora_inicio),
        tipo=TipoAviso.CANCELACION,
        tarea=asignacion.tarea,
    )


@pytest.fixture
def alumno(request, datos, page, live_server, client):
    codigo = ESTUDIANTES[getattr(request, "param", "defecto")]
    est = Estudiante.objects.get(codigo_estudiante=codigo)
    con_sesion(page, live_server, client, est.usuario)
    return est


def ir(page, live_server, nombre):
    page.goto(live_server.url + reverse(nombre))


def tamano(page, nombre):
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))


@pytest.mark.parametrize("alumno", list(ESTUDIANTES), indirect=True)
@pytest.mark.parametrize("resolucion", list(RESOLUCIONES))
def test_la_ventana_se_ve_entera_y_pasa_axe(live_server, page, alumno, resolucion):
    cancelar_manana(alumno)
    tamano(page, resolucion)
    ir(page, live_server, "horario:mi_horario")
    ventana = page.get_by_role("dialog", name="Tarea cancelada")
    expect(ventana).to_be_visible()
    expect(ventana.get_by_text("«Lavarse las manos» del")).to_be_visible()
    entendido = ventana.get_by_role("button", name="Entendido")
    expect(entendido).to_be_focused()
    assert entendido.bounding_box()["height"] >= 48
    assert page.evaluate(
        "() => { const d = document.getElementById('aviso-cambio-ventana');"
        " return d.scrollHeight <= d.clientHeight + 1; }"
    )
    revisar(page, letra=alumno.codigo_estudiante == PEOR_PERFIL)


@pytest.mark.parametrize("resolucion", ["movil-360", "tablet-horizontal"])
def test_entendido_lo_apunta_y_sigue_en_la_misma_pantalla(live_server, page, alumno, resolucion):
    aviso = cancelar_manana(alumno)
    tamano(page, resolucion)
    ir(page, live_server, "horario:mi_horario")
    ventana = page.locator(VENTANA)
    expect(ventana).to_be_visible()
    page.keyboard.press("Enter")  # el foco está en «Entendido»
    page.wait_for_url(f"**{reverse('horario:mi_horario')}")
    page.wait_for_timeout(1000)  # lo que tarda en llegar si llegara otra vez
    expect(page.locator(VENTANA)).to_have_count(0)
    aviso.refresh_from_db()
    assert aviso.leida and aviso.vista_el is not None


def test_esc_la_cierra_sin_apuntarlo_y_el_foco_vuelve(live_server, page, alumno):
    tamano(page, "tablet-horizontal")
    ir(page, live_server, "horario:mi_horario")
    volver = page.locator("a, button").first
    volver.focus()
    aviso = cancelar_manana(alumno)
    # La misma petición que hace HTMX cada 30 s, sin esperar esos 30 s.
    page.evaluate(
        """() => { const zona = document.getElementById('aviso-cambio');
          return htmx.ajax('GET', zona.getAttribute('hx-get'),
                           {source: zona, target: zona, swap: 'innerHTML'}); }"""
    )
    expect(page.locator(VENTANA)).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(VENTANA)).to_have_count(0)
    expect(volver).to_be_focused()
    assert not Notificacion.objects.get(pk=aviso.pk).leida
    page.reload()
    expect(page.locator(VENTANA)).to_be_visible()


def test_con_los_botones_arriba_entendido_va_primero(live_server, page, alumno):
    Perfil.objects.filter(estudiante=alumno).update(posicion_botones=PosicionBotones.ARRIBA)
    cancelar_manana(alumno)
    tamano(page, "movil-360")
    ir(page, live_server, "horario:mi_horario")
    ventana = page.locator(VENTANA)
    expect(ventana).to_be_visible()
    boton = ventana.get_by_role("button", name="Entendido").bounding_box()
    texto = ventana.get_by_text("«Lavarse las manos» del").bounding_box()
    assert boton["y"] < texto["y"]
    revisar(page)
