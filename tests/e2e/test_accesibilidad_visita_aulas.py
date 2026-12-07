"""Accesibilidad de HU-05-08 · Consultar las aulas de mi visita (boceto B65). Dueño: Tomás.

Las aulas de la visita y un aula abierta, con las ayudas de ayudas.py: axe WCAG 2.2 AA, sin
desplazamiento (decisión 0005), nada fuera de su caja, objetivos de 48 px o más y, con el peor
perfil (Sofía), la letra de su perfil. En los 6 tamaños, con Sofía y con el perfil por defecto
(Hugo). También, que con las flechas se llega a la última aula como haría una persona.

Se lanzan con:  pytest -m e2e
"""

import re
from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.centro import servicios, visitas
from apps.tareas.models import Asignacion
from apps.usuarios.models import Estudiante, Usuario

from . import ayudas

pytestmark = pytest.mark.e2e

AULAS = [
    ("Biblioteca", "Aquí leemos cuentos y buscamos libros. Hay mesas grandes y cojines."),
    ("Huerto", "Plantamos tomates, lechugas y flores. Cada clase cuida su parte."),
    ("Taller de cocina", "Preparamos recetas sencillas, como macedonia, y aprendemos a recoger."),
    ("Gimnasio", "Hacemos educación física y jugamos con pelotas, aros y colchonetas."),
    ("Sala de música", "Cantamos y tocamos instrumentos: tambores, panderetas y un piano."),
]


@pytest.fixture
def embajador(request, datos, page, live_server, client, monkeypatch):
    """El estudiante pedido guía hoy (un día lectivo), de 13:00 a 13:45, una visita de cinco
    aulas; son las 12:00. Devuelve su asignación de la tarea «Visita guiada»."""
    hoy = timezone.localdate()
    dia = next(hoy + timedelta(days=n) for n in range(7) if (hoy + timedelta(days=n)).weekday() < 5)
    monkeypatch.setattr(servicios, "hoy", lambda: dia)
    monkeypatch.setattr(
        agenda, "ahora", lambda: timezone.make_aware(datetime.combine(dia, time(12)))
    )
    estudiante = Estudiante.objects.select_related("usuario").get(codigo_estudiante=request.param)
    aulas = [visitas.crear_aula(nombre, texto) for nombre, texto in AULAS]
    visita = visitas.crear_visita(
        visitas.Datos(dia, time(13), time(13, 45), aulas, [estudiante]),
        Usuario.objects.get(username="admin"),
    )
    ayudas.con_sesion(page, live_server, client, estudiante.usuario)
    return Asignacion.objects.get(embajador_visita__visita=visita)


def _ver(page, live_server, url, tamano):
    ancho, alto = ayudas.RESOLUCIONES[tamano]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(f"{live_server.url}{url}")


def _letra(tarea):
    return tarea.estudiante.codigo_estudiante == ayudas.PEOR_PERFIL


@pytest.mark.parametrize("tamano", ayudas.RESOLUCIONES)
@pytest.mark.parametrize("embajador", ["A03", "A04"], indirect=True)
def test_aulas_de_la_visita(live_server, page, embajador, tamano):
    _ver(page, live_server, reverse("agenda:visita_aulas", args=[embajador.pk]), tamano)
    ayudas.revisar(page, _letra(embajador))
    # Con las flechas se llega a la última aula, y sigue encuadrado.
    ayudas.ir_a(page, "#aulas-visita > li:last-child .aula-visita")
    # El lector lee el número de orden y, tras una pausa, el nombre: «5 . Sala de música».
    assert page.get_by_role("link", name=re.compile(r"^5\s*\.\s*Sala de música$")).is_visible()
    ayudas.revisar(page, _letra(embajador))


@pytest.mark.parametrize("tamano", ayudas.RESOLUCIONES)
@pytest.mark.parametrize("embajador", ["A03", "A04"], indirect=True)
def test_un_aula(live_server, page, embajador, tamano):
    aula = visitas.aulas_de(visitas.visita_de(embajador))[2]
    _ver(page, live_server, reverse("agenda:visita_aula", args=[embajador.pk, aula.pk]), tamano)
    ayudas.revisar(page, _letra(embajador))
    assert page.get_by_role("heading", level=1).inner_text() == "Taller de cocina"
    assert page.get_by_text("Preparamos recetas sencillas").is_visible()


@pytest.mark.parametrize("tamano", ayudas.RESOLUCIONES)
@pytest.mark.parametrize("embajador", ["A04"], indirect=True)
def test_la_tarea_lleva_a_las_aulas(live_server, page, embajador, tamano):
    """«Ver las aulas» en la tarea «Visita guiada», con el perfil por defecto."""
    _ver(page, live_server, reverse("agenda:detalle", args=[embajador.pk]), tamano)
    ayudas.revisar(page)
    ayudas.ir_a(page, ".visita__ir")
    page.get_by_role("link", name="Ver las aulas").click()
    page.wait_for_url(f"**{reverse('agenda:visita_aulas', args=[embajador.pk])}")
