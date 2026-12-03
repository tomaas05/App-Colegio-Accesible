"""Lo que pidió la profesora el 03/12 (decisión 0009), en el navegador.

A · El alumno rellena su horario del día: huecos, elegir actividad, elegir tiempo, cambiarla y
    quitarla (con una ventana que dice lo que hace cada botón). Y el tutor lo ve.
B · Dentro de una tarea, los pasos hechos se siguen viendo (✓ y pictograma) junto al de ahora.
C · «En 5 minutos: <tarea>», una sola vez y con un botón grande para cerrarlo.

Cada pantalla, en los tamaños de revisión (ayudas.RESOLUCIONES, con 393×659 y 412×780), con el
perfil por defecto (Hugo) y con el peor (Sofía: letra 32, botones 88, alto contraste): axe, sin
desplazamiento, nada fuera de su caja y objetivos de 48 px o más. Y con teclado: el foco va
donde debe al abrir y al cerrar.
Se lanzan con:  pytest -m e2e tests/e2e/test_agenda_del_alumno.py
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from apps.agenda import servicios as agenda
from apps.horario import del_alumno
from apps.horario import servicios as horario
from apps.horario.models import ActividadDelDia, Asignatura
from apps.usuarios.models import Estudiante, Usuario
from tests.e2e.ayudas import MOVILES, PEOR_PERFIL, RESOLUCIONES, con_sesion, ir_a, revisar

pytestmark = pytest.mark.e2e

# Hugo tiene el perfil por defecto; Sofía, el peor. Los dos, con el horario vacío.
ESTUDIANTES = {"defecto": "A04", "peor": PEOR_PERFIL}
HOY = timezone.localdate()
# Un día lectivo (si las pruebas corren en fin de semana, el lunes que viene).
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)
TABLETA = {"width": 1024, "height": 768}


def a_las(hora, minuto=0, segundo=0):
    return timezone.make_aware(datetime.combine(DIA, time(hora, minuto, segundo)))


def a_la_hora(monkeypatch, hora, minuto=0, segundo=0):
    momento = a_las(hora, minuto, segundo)
    monkeypatch.setattr(agenda, "ahora", lambda: momento)
    monkeypatch.setattr(horario, "ahora", lambda: momento)


@pytest.fixture
def alumno(request, datos, page, live_server, client, monkeypatch):
    """El alumno del perfil pedido (por defecto, Hugo), un día lectivo a las 10:00."""
    a_la_hora(monkeypatch, 10, 0)
    codigo = ESTUDIANTES[getattr(request, "param", "defecto")]
    est = Estudiante.objects.get(codigo_estudiante=codigo)
    con_sesion(page, live_server, client, est.usuario)
    page.set_viewport_size(TABLETA)
    return est


def ir(page, live_server, nombre, *args, query=""):
    page.goto(live_server.url + reverse(nombre, args=args) + query)


def poner(est, inicio, minutos, nombre="Recreo"):
    return del_alumno.poner(est, DIA, Asignatura.objects.get(nombre=nombre), inicio, minutos)


def peor(est):
    return est.codigo_estudiante == PEOR_PERFIL


# --- A · Las pantallas, en todos los tamaños y con los dos perfiles ------------------------


@pytest.mark.parametrize("alumno", list(ESTUDIANTES), indirect=True)
@pytest.mark.parametrize("tamano", list(RESOLUCIONES))
def test_a_las_pantallas_de_rellenar_el_horario_caben_y_pasan_axe(
    live_server, page, alumno, tamano
):
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    puesta = poner(alumno, time(9, 30), 60, "Música")
    nueva_tarea = alumno.asignaciones.get(tarea__nombre__icontains="regar")
    assert nueva_tarea  # en el horario sale también la tarea del tutor de las 12:00

    ir(page, live_server, "horario:mi_horario")
    revisar(page, letra=peor(alumno))
    ir(page, live_server, "horario:poner", query="?inicio=10:45")
    revisar(page, letra=peor(alumno))
    recreo = Asignatura.objects.get(nombre="Recreo")
    ir(page, live_server, "horario:poner_tiempo", query=f"?inicio=12:30&actividad={recreo.pk}")
    revisar(page, letra=peor(alumno))
    ir(page, live_server, "horario:actividad", puesta.pk)
    revisar(page, letra=peor(alumno))
    # La ventana de quitar, abierta.
    page.get_by_role("link", name="Quitar Música").click()
    expect(page.locator("dialog#confirmar-quitar")).to_be_visible()
    revisar(page, letra=peor(alumno))


@pytest.mark.parametrize("tamano", ["movil-360", "tablet-grande"])
def test_a_el_tutor_ve_el_horario_del_alumno_en_el_seguimiento(
    live_server, page, client, datos, monkeypatch, tamano
):
    a_la_hora(monkeypatch, 10, 0)
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    poner(lucia, time(9, 30), 60, "Logopedia")
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    ir(page, live_server, "seguimiento:hoy")
    revisar(page)
    enlace = page.get_by_role("link", name="Su horario de hoy de Lucía")
    ir_a(page, f"a[href='{reverse('horario:del_alumno', args=['A01'])}']")
    enlace.click()
    expect(page.get_by_text("Logopedia")).to_be_visible()
    revisar(page)


# --- A · Con teclado: poner, cambiar y quitar ------------------------------------------------


def test_a_poner_algo_con_el_teclado(live_server, page, alumno):
    ir(page, live_server, "horario:mi_horario")
    # Se abre por lo de ahora (10:00, el hueco de 9:30 a 10:30).
    hueco = page.locator(f"a[href='{reverse('horario:poner')}?inicio=09:30']")
    expect(hueco).to_be_visible()
    hueco.focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name="¿Qué vas a hacer?")).to_be_visible()
    recreo = f"button[name=actividad][value='{Asignatura.objects.get(nombre='Recreo').pk}']"
    ir_a(page, recreo)
    page.locator(recreo).focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name="¿Cuánto dura?")).to_be_visible()
    # Solo caben 30 minutos y 1 hora (a las 10:30, «Lavarse las manos»).
    expect(page.locator(".elegir-tiempo__texto")).to_have_text(["30 minutos", "1 hora"])
    page.locator("button[name=minutos][value='60']").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_text("Puesta: Recreo, de 09:30 a 10:30.")).to_be_visible()
    tarjeta = page.locator(".mi-horario__actividad", has_text="Recreo")
    expect(tarjeta).to_be_visible()
    expect(tarjeta.locator(".reloj-agujas__dibujo")).to_be_visible()  # con su reloj
    assert ActividadDelDia.objects.filter(estudiante=alumno).count() == 1


def test_a_quitar_pregunta_y_el_foco_vuelve_al_cerrar(live_server, page, alumno):
    puesta = poner(alumno, time(9, 30), 60, "Música")
    ir(page, live_server, "horario:actividad", puesta.pk)
    quitar = page.get_by_role("link", name="Quitar Música")
    quitar.focus()
    page.keyboard.press("Enter")
    ventana = page.locator("dialog#confirmar-quitar")
    expect(ventana).to_be_visible()
    # El foco empieza en el botón seguro; ninguno dice «Sí» ni «No».
    expect(ventana.get_by_role("button", name="Dejarla")).to_be_focused()
    expect(ventana.get_by_role("button", name="Quitar Música")).to_be_visible()
    page.keyboard.press("Escape")
    expect(ventana).to_be_hidden()
    expect(quitar).to_be_focused()
    # Ahora sí: se quita.
    page.keyboard.press("Enter")
    ventana.get_by_role("button", name="Quitar Música").click()
    expect(page.get_by_text("Quitada: Música.")).to_be_visible()
    assert not ActividadDelDia.objects.filter(pk=puesta.pk).exists()


def test_a_si_alguien_ocupa_el_hueco_antes_de_guardar_se_dice(live_server, page, alumno):
    recreo = Asignatura.objects.get(nombre="Recreo")
    ir(page, live_server, "horario:poner_tiempo", query=f"?inicio=12:30&actividad={recreo.pk}")
    # Mientras elige, otra pestaña pone algo en ese hueco.
    poner(alumno, time(12, 30), 60, "Biblioteca")
    page.locator("button[name=minutos][value='60']").click()
    expect(page.get_by_text("Ese hueco ya no está libre.")).to_be_visible()
    assert ActividadDelDia.objects.filter(estudiante=alumno).count() == 1


@pytest.mark.parametrize("tamano", MOVILES)
def test_a_con_el_horario_lleno_de_mateo_en_el_movil(
    live_server, page, client, datos, monkeypatch, tamano
):
    a_la_hora(monkeypatch, 11, 0)
    mateo = Estudiante.objects.get(codigo_estudiante="A02")
    con_sesion(page, live_server, client, mateo.usuario)
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    ir(page, live_server, "horario:mi_horario")
    revisar(page)
    # Se abre por lo de ahora: el recreo de 10:45 a 11:15.
    expect(page.locator(".linea__ahora .tarjeta__nombre")).to_have_text("Recreo")
