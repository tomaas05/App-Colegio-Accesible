"""HU-06-01 · Expresar cómo me siento (B09) en el navegador. Decisión 0010.

- «¿Cómo te has sentido?» y «¿Cómo ha ido el día?» con Hugo (perfil por defecto) y con Sofía
  (el peor perfil: letra 32, botones 88 y alto contraste) en los 7 tamaños de revisión: axe,
  sin desplazamiento, nada fuera de su sitio y objetivos de 48 px o más (`revisar`).
- Con el teclado, de punta a punta: «He terminado» → una cara → «¡Bravo!», y «No responder»
  en el día, que sigue sin guardar nada.
- Lo que ven los adultos: el seguimiento de hoy (tutor) y el día del familiar.

Nunca con la fecha real: DIA es un día lectivo y la hora se fija con monkeypatch.
Se lanzan con:  pytest -m e2e tests/e2e/test_como_me_siento.py
"""

import pytest
from django.urls import reverse

from apps.agenda import servicios as agenda
from apps.horario import servicios as horario
from apps.seguimiento.models import Emocion, EmocionDia, EmocionTarea
from apps.usuarios.models import Estudiante, Usuario
from tests.e2e.ayudas import PEOR_PERFIL, RESOLUCIONES, con_sesion, revisar
from tests.test_como_me_siento import DIA, a_las, de, hacer, un_dia_contestado

pytestmark = [pytest.mark.e2e, pytest.mark.pregunta_del_dia]

# Los 6 tamaños comunes y la tableta en vertical.
TAMANOS = {**RESOLUCIONES, "tablet-vertical": (768, 1024)}
ESTUDIANTES = {"defecto": "A04", "peor": PEOR_PERFIL}


@pytest.fixture
def reloj(monkeypatch):
    def fijar(h, m=0):
        momento = a_las(h, m)
        monkeypatch.setattr(agenda, "ahora", lambda: momento)
        monkeypatch.setattr(horario, "ahora", lambda: momento)

    return fijar


@pytest.fixture
def alumno(request, datos, page, live_server, client):
    est = Estudiante.objects.select_related("usuario").get(
        codigo_estudiante=ESTUDIANTES[request.param]
    )
    con_sesion(page, live_server, client, est.usuario)
    return est


def tamano(page, cual):
    ancho, alto = TAMANOS[cual]
    page.set_viewport_size({"width": ancho, "height": alto})


def las_tres_caras_se_ven(page):
    for _, texto in Emocion.choices:
        assert page.get_by_role("button", name=texto, exact=True).is_visible()
    assert page.get_by_role("button", name="No responder").is_visible()


@pytest.mark.parametrize("cual", TAMANOS)
@pytest.mark.parametrize("alumno", ESTUDIANTES, indirect=True)
def test_b09_de_una_tarea_en_cada_tamano(live_server, page, alumno, reloj, cual):
    reloj(10, 33)
    manos = hacer(alumno, "Lavarse las manos", 10, 31)
    tamano(page, cual)
    page.goto(live_server.url + reverse("seguimiento:emocion_tarea", args=[manos.pk]))
    page.get_by_role("heading", name="¿Cómo te has sentido?").wait_for()
    las_tres_caras_se_ven(page)
    revisar(page, letra=alumno.codigo_estudiante == PEOR_PERFIL)


@pytest.mark.parametrize("cual", TAMANOS)
@pytest.mark.parametrize("alumno", ESTUDIANTES, indirect=True)
def test_b09_del_dia_en_cada_tamano(live_server, page, alumno, reloj, cual):
    reloj(18, 0)  # ya no le queda nada por hacer: sale al abrir «Tareas de hoy»
    tamano(page, cual)
    page.goto(live_server.url + reverse("agenda:dia"))
    page.get_by_role("heading", name="¿Cómo ha ido el día?").wait_for()
    las_tres_caras_se_ven(page)
    revisar(page, letra=alumno.codigo_estudiante == PEOR_PERFIL)


def tab_hasta(page, nombre, maximo=20):
    """Avanza con Tab, como el barrido, hasta el botón `nombre`. Devuelve cuántos pasos."""
    for paso in range(1, maximo + 1):
        page.keyboard.press("Tab")
        texto = page.evaluate("document.activeElement.innerText.trim()")
        if texto == nombre:
            return paso
    raise AssertionError(f"Con Tab no se llega a «{nombre}»")


@pytest.mark.parametrize("alumno", ["peor"], indirect=True)
def test_con_el_teclado_de_terminar_al_bravo(live_server, page, alumno, reloj):
    """Sofía en 360×640: «He terminado» en la ventana, «Bien» con el teclado y «¡Bravo!»."""
    reloj(10, 33)
    manos = de(alumno, "Lavarse las manos")
    agenda.empezar(alumno, manos.pk, a_las(10, 31))
    t = agenda.tarea_del_dia(alumno, manos.pk, a_las(10, 31))
    for p in t.pasos:
        agenda.marcar_paso_hecho(alumno, manos.pk, p.paso.pk, a_las(10, 32))
    tamano(page, "movil-360")
    page.goto(live_server.url + reverse("agenda:terminar", args=[manos.pk]))
    page.get_by_role("button", name="He terminado").click()
    page.get_by_role("heading", name="¿Cómo te has sentido?").wait_for()
    # Orden del barrido = orden de la pantalla: Bien, Regular, Mal y «No responder». Con los
    # botones arriba (HU-04-06), «No responder» va primero.
    if page.locator("html").get_attribute("data-posicion-botones") == "arriba":
        pasos = [tab_hasta(page, "No responder"), tab_hasta(page, "Bien", 1)]
        pasos += [tab_hasta(page, "Regular", 1), tab_hasta(page, "Mal", 1)]
        atras = 2  # de «Mal» a «Bien»
    else:
        pasos = [tab_hasta(page, "Bien")]
        pasos += [tab_hasta(page, "Regular", 1), tab_hasta(page, "Mal", 1)]
        pasos.append(tab_hasta(page, "No responder", 1))
        atras = 3  # de «No responder» a «Bien»
    assert pasos[1:] == [1, 1, 1]
    for _ in range(atras):
        page.keyboard.press("Shift+Tab")  # de vuelta en «Bien»
    page.keyboard.press("Enter")
    page.get_by_role("heading", name="¡Bravo!").wait_for()
    guardada = EmocionTarea.objects.get(ejecucion__asignacion=manos, ejecucion__fecha=DIA)
    assert guardada.emocion == Emocion.BIEN


@pytest.mark.parametrize("alumno", ["peor"], indirect=True)
def test_con_el_teclado_no_responder_al_dia_y_seguir(live_server, page, alumno, reloj):
    reloj(18, 0)
    tamano(page, "movil-360")
    page.goto(live_server.url + reverse("horario:inicio"))
    page.get_by_role("heading", name="¿Cómo ha ido el día?").wait_for()
    tab_hasta(page, "No responder")
    page.keyboard.press("Enter")
    page.wait_for_url(f"**{reverse('horario:inicio')}")
    assert not EmocionDia.objects.filter(estudiante=alumno, fecha=DIA).exists()
    # No se le vuelve a preguntar hoy.
    page.goto(live_server.url + reverse("agenda:dia"))
    assert page.url.endswith(reverse("agenda:dia"))
    revisar(page, letra=True)


@pytest.mark.parametrize("cual", TAMANOS)
def test_el_seguimiento_de_hoy_con_como_se_ha_sentido(
    live_server, page, client, datos, reloj, cual
):
    un_dia_contestado()
    reloj(17, 40)
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    tamano(page, cual)
    page.goto(live_server.url + reverse("seguimiento:hoy"))
    revisar(page)
    # La tarjeta de Hugo, pasando de página si hace falta.
    tarjeta = page.locator(".seg-est", has_text="Hugo Romero")
    for _ in range(8):
        if tarjeta.is_visible():
            break
        page.locator("[data-paginador=estudiantes] [data-pag='1']").click()
    # Plegado: a la vista, la cara del día. Al abrirlo con el teclado, la de cada tarea ocupa
    # el sitio de las cuentas y el aviso, y la tarjeta sigue cabiendo.
    resumen = tarjeta.locator("summary", has_text="Cómo se ha sentido")
    assert "el día, mal" in resumen.inner_text()
    assert not tarjeta.get_by_text("Lavarse las manos: Sin contestar").is_visible()
    resumen.focus()
    page.keyboard.press("Enter")
    assert tarjeta.get_by_text("Lavarse las manos: Sin contestar").is_visible()
    assert tarjeta.get_by_text("Escuchar música: Regular").is_visible()
    revisar(page)


@pytest.mark.parametrize("cual", TAMANOS)
def test_el_dia_del_familiar_con_como_se_ha_sentido(live_server, page, client, datos, cual):
    anterior = EmocionDia.objects.get(estudiante__codigo_estudiante="A01").fecha
    con_sesion(page, live_server, client, Usuario.objects.get(username="familiar"))
    tamano(page, cual)
    url = reverse("seguimiento:dia", args=["A01"]) + f"?dia={anterior.isoformat()}"
    page.goto(live_server.url + url)
    revisar(page)
    parte = page.locator(".dia-sentir")
    for _ in range(3):
        if parte.is_visible():
            break
        page.locator("[data-paginador=partes] [data-pag='1']").click()
    assert parte.get_by_text("El día: Regular").is_visible()
    assert parte.get_by_text("Preparar la mochila: Bien").is_visible()
    revisar(page)
