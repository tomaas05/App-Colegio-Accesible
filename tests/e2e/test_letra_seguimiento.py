"""INC-L-01 · Revisión de accesibilidad de la iteración 2 de HU-06-02 (AGENDA-64).

En «Seguimiento de hoy» (tutor y profesional) las etiquetas de estado («✓ 1 hecha», «○ 3 por
hacer»…), «A las 12:03» y «Actualizar» se quedaban en 13,6 px en 360×640 y en 15,2 px en el
ordenador, y el nombre de la clase en 14,4 px. Venía de los 0.85rem, 0.9rem y 0.95rem del CSS
de la iteración 1; desde la decisión 0007 todo sale de la escala --letra-*, que no baja de
16 px. Aquí se mide la letra calculada en el navegador para que no vuelva a pasar, también en
las otras dos pantallas del seguimiento (el día del familiar y elegir estudiante), y que la
pantalla sigue cabiendo: en el móvil, la tarjeta con avisos va sola en su página y ninguna
se parte.

Se lanzan con:  pytest -m e2e tests/e2e/test_letra_seguimiento.py
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.agenda.models import Ejecucion, EstadoEjecucion
from apps.tareas.models import Tarea
from apps.usuarios.models import Estudiante, Usuario
from tests.e2e.ayudas import con_sesion, problemas_de_encuadre, sin_errores_axe
from tests.e2e.test_accesibilidad_usuarios import RESOLUCIONES

pytestmark = pytest.mark.e2e

HOY = timezone.localdate()
# Un día lectivo fijo (si las pruebas corren en fin de semana, el lunes que viene).
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)
MINIMO = 16  # px: en las pantallas de los adultos nada por debajo

# Los textos visibles con su letra calculada. No cuentan los que solo lee el lector de pantalla
# (recortados a 1 px) ni los de una <template>; sí los de las otras páginas del paginador, que
# se ven al pasar de página.
_LETRAS = """() => {
  const paraLector = (el) => {
    for (let e = el; e && e !== document.body; e = e.parentElement) {
      if (e.closest('template')) return true;
      const cs = getComputedStyle(e);
      if (cs.clipPath === 'inset(50%)' || (cs.position === 'absolute' && cs.clip !== 'auto'))
        return true;
    }
    return false;
  };
  const textos = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!['A', 'B', 'BUTTON', 'H1', 'H2', 'H3', 'LABEL', 'LI', 'P', 'SPAN', 'STRONG', 'SUMMARY',
          'TIME', 'LEGEND', 'TD', 'TH', 'DT', 'DD'].includes(el.tagName)) continue;
    if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    if (paraLector(el)) continue;
    const letra = parseFloat(getComputedStyle(el).fontSize);
    textos.push([letra, el.className, el.textContent.trim().replace(/\\s+/g, ' ').slice(0, 40)]);
  }
  return textos;
}"""


def letras(page):
    """[(px, clase, texto)] de cada texto de la pantalla."""
    page.evaluate("document.fonts.ready.then(() => true)")
    return page.evaluate(_LETRAS)


def pequenos(page):
    return [t for t in letras(page) if t[0] < MINIMO - 0.05]


def letra_de(page, selector):
    return page.locator(selector).first.evaluate("e => parseFloat(getComputedStyle(e).fontSize)")


@pytest.fixture
def con_avisos(datos, monkeypatch):
    """Un día lectivo a las 12:10. Lucía no ha podido regar (eligió música) ni preparar la
    mochila (sin plan B): su tarjeta, la más alta, sale la primera."""
    momento = timezone.make_aware(datetime.combine(DIA, time(12, 10)))
    monkeypatch.setattr(agenda, "ahora", lambda: momento)
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    for nombre, plan_b, estado in (
        ("Regar las plantas", "Escuchar música", EstadoEjecucion.PENDIENTE),
        ("Preparar la mochila", None, EstadoEjecucion.NO_REALIZABLE),
    ):
        Ejecucion.objects.update_or_create(
            asignacion=lucia.asignaciones.get(tarea__nombre=nombre),
            fecha=DIA,
            defaults={
                "estado": estado,
                "no_realizable_el": momento - timedelta(minutes=5),
                "no_realizable_por": lucia.usuario,
                "plan_b": Tarea.objects.get(nombre=plan_b) if plan_b else None,
                "motivo": "" if plan_b else "Falta material",
            },
        )
    return momento


def tamano(page, nombre):
    ancho, alto = RESOLUCIONES[nombre]
    page.set_viewport_size({"width": ancho, "height": alto})


@pytest.mark.parametrize("quien", ["tutor", "profesional"])
@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_seguimiento_sin_letra_por_debajo_de_16_px(
    live_server, page, client, con_avisos, quien, nombre
):
    con_sesion(page, live_server, client, Usuario.objects.get(username=quien))
    tamano(page, nombre)
    page.goto(live_server.url + reverse("seguimiento:hoy"))
    # Lo que señaló la revisión, uno por uno.
    for selector in (
        ".seg-cuenta",
        ".seg-cuenta--hechas",
        ".seg__hora span",
        ".seg__hora .boton",
        ".seg-est__clase",
        ".seg-aviso",
    ):
        assert letra_de(page, selector) >= MINIMO, f"{selector}: {letra_de(page, selector)} px"
    # Y cualquier otro texto de la pantalla.
    assert not pequenos(page), pequenos(page)
    sin_errores_axe(page)
    # Sigue cabiendo: sin desplazamiento ni nada fuera de su sitio.
    assert not problemas_de_encuadre(page)


def test_en_el_movil_cada_tarjeta_cabe_entera(live_server, page, client, con_avisos):
    """La de Lucía, con sus avisos, es la más alta: va sola en su página y se ve entera. Las
    demás, más bajas, pueden ir de dos en dos (data-pag-variable), pero nunca partidas."""
    alto = RESOLUCIONES["movil-vertical"][1]
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    tamano(page, "movil-vertical")
    page.goto(live_server.url + reverse("seguimiento:hoy"))
    tarjetas = page.locator("#estudiantes > li:not([hidden])")
    assert tarjetas.count() == 1
    assert "No ha podido hacer" in tarjetas.first.inner_text()
    siguiente = page.get_by_role("button", name="Siguiente")
    while True:
        assert tarjetas.count() >= 1
        for i in range(tarjetas.count()):
            caja = tarjetas.nth(i).bounding_box()
            assert caja["y"] >= 0 and caja["y"] + caja["height"] <= alto
        assert not problemas_de_encuadre(page)
        if not siguiente.is_enabled():
            break
        siguiente.click()
        page.wait_for_timeout(150)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_dia_del_familiar_sin_letra_por_debajo_de_16_px(
    live_server, page, client, con_avisos, nombre
):
    con_sesion(page, live_server, client, Usuario.objects.get(username="familiar"))
    tamano(page, nombre)
    page.goto(live_server.url + reverse("seguimiento:dia", args=["A01"]) + f"?dia={DIA}")
    assert "Día de Lucía" in page.content()
    assert not pequenos(page), pequenos(page)
    sin_errores_axe(page)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_elegir_estudiante_sin_letra_por_debajo_de_16_px(live_server, page, client, datos, nombre):
    """La pantalla sale solo con más de un estudiante: Carmen pasa a tener también a Mateo."""
    carmen = Usuario.objects.get(username="familiar")
    Estudiante.objects.filter(codigo_estudiante="A02").update(
        familiar=carmen, fecha_alta_familiar=HOY
    )
    con_sesion(page, live_server, client, carmen)
    tamano(page, nombre)
    page.goto(live_server.url + reverse("seguimiento:familiar"))
    assert page.get_by_role("list", name="¿De quién?").is_visible()
    assert not pequenos(page), pequenos(page)
    sin_errores_axe(page)
