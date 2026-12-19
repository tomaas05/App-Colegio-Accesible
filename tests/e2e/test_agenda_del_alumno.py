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
from apps.perfil.models import TipoTemporizador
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


# Lo que sobra en la ficha de una actividad (alto libre de la zona menos lo que ocupan la
# ficha y los botones) y el alto de una línea de sus botones.
HOLGURA_ACTIVIDAD = """() => {
  const zona = document.querySelector('.actividad-alumno__cuerpo');
  const cs = getComputedStyle(zona);
  const libre = zona.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
  const ficha = zona.querySelector('.actividad-alumno__ficha').getBoundingClientRect();
  const botones = zona.querySelector('.actividad-alumno__botones');
  const usado = botones.getBoundingClientRect().bottom - ficha.top;
  return [libre - usado, parseFloat(getComputedStyle(botones.querySelector('.boton')).lineHeight)];
}"""


def ir(page, live_server, nombre, *args, query=""):
    page.goto(live_server.url + reverse(nombre, args=args) + query)


def poner(est, inicio, minutos, nombre="Recreo"):
    return del_alumno.poner(est, DIA, Asignatura.objects.get(nombre=nombre), inicio, minutos)


def peor(est):
    return est.codigo_estudiante == PEOR_PERFIL


def tarea_con_pasos(est, cuantos, hechos=0, inicio=(9, 30), fin=(10, 15)):
    """Una tarea con `cuantos` pasos (con los pictogramas de la mochila), empezada a su hora y
    con `hechos` pasos hechos. Devuelve la asignación."""
    from apps.tareas.models import Asignacion, Paso, Tarea

    mochila = Tarea.objects.get(nombre="Preparar la mochila")
    imagenes = list(mochila.pasos.order_by("orden"))
    tarea = Tarea.objects.create(
        nombre=f"Tarea de {cuantos} pasos",
        descripcion="Para probar los pasos hechos.",
        descripcion_imagen="Mochila",
        imagen=mochila.imagen.name,
        ambito=mochila.ambito,
        creador=mochila.creador,
    )
    for i in range(cuantos):
        modelo = imagenes[i % len(imagenes)]
        Paso.objects.create(
            tarea=tarea,
            orden=i + 1,
            descripcion=f"{modelo.descripcion} ({i + 1})",
            descripcion_imagen=modelo.descripcion_imagen,
            imagen=modelo.imagen.name,
        )
    asignacion = Asignacion.objects.create(
        tarea=tarea,
        estudiante=est,
        asignado_por=Usuario.objects.get(username="tutor"),
        hora_inicio=time(*inicio),
        hora_fin=time(*fin),
        dias_semana=[DIA.isoweekday()],
        vigencia_desde=DIA,
        vigencia_hasta=DIA,
    )
    agenda.empezar(est, asignacion.pk, a_las(*inicio))
    for paso in tarea.pasos.order_by("orden")[:hechos]:
        agenda.marcar_paso_hecho(est, asignacion.pk, paso.pk, a_las(*inicio))
    return asignacion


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
    if peor(alumno) and tamano in MOVILES:
        # Con letra 32 no sobraba casi nada: con otra fuente del sistema «Cambiar el tiempo» se
        # partía en tres líneas y «Quitar Música» se salía de la pantalla (sobraban 47 px y una
        # línea mide 46). Tiene que quedar sitio para una línea más y media de margen.
        holgura, linea = page.evaluate(HOLGURA_ACTIVIDAD)
        assert holgura >= 1.5 * linea, f"Solo sobran {holgura:.0f} px (una línea: {linea:.0f})"
    # La ventana de quitar, abierta.
    page.get_by_role("link", name="Quitar Música").click()
    expect(page.locator("dialog#confirmar-quitar")).to_be_visible()
    revisar(page, letra=peor(alumno))
    # La misma pregunta en una página (sin JavaScript se llega a ella) y cambiar por otra.
    ir(page, live_server, "horario:quitar_actividad", puesta.pk)
    revisar(page, letra=peor(alumno))
    ir(page, live_server, "horario:cambiar_actividad", puesta.pk)
    revisar(page, letra=peor(alumno))


@pytest.mark.parametrize("alumno", list(ESTUDIANTES), indirect=True)
@pytest.mark.parametrize("tamano", list(RESOLUCIONES))
def test_a_el_buscador_se_ve_y_cabe(live_server, page, alumno, tamano):
    """A la vista, sin plegar: una caja grande y «Buscar»; con algo buscado, «Ver todas»."""
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    ir(page, live_server, "horario:poner", query="?inicio=10:45")
    caja = page.get_by_role("searchbox", name="Nombre de la actividad")
    expect(caja).to_be_visible()
    expect(page.get_by_role("button", name="Buscar", exact=True)).to_be_visible()
    alto = caja.bounding_box()["height"]
    assert alto >= 48, f"La caja de buscar mide {alto} px de alto"
    caja.fill("MUSICA")
    caja.press("Enter")
    expect(page.locator("#actividades .tarjeta__nombre")).to_have_text(["Música"])
    expect(caja).to_have_value("MUSICA")
    revisar(page, letra=peor(alumno))
    caja.fill("zzz")
    page.get_by_role("button", name="Buscar", exact=True).click()
    expect(page.get_by_text("No hay ninguna que se llame «zzz».")).to_be_visible()
    revisar(page, letra=peor(alumno))
    page.get_by_role("link", name="Ver todas").click()
    expect(page.locator("#actividades .tarjeta__nombre").first).to_be_visible()
    expect(caja).to_have_value("")


@pytest.mark.parametrize("tamano", list(RESOLUCIONES))
def test_a_los_ajustes_del_tutor_caben(live_server, page, client, datos, tamano):
    """«Mi horario» y el aviso de 5 minutos antes, en el perfil visual del tutor."""
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    for clave in ["horario", "avisos"]:
        ir(page, live_server, "perfil:editar", "A01")
        ir_a(page, f"button[data-abrir='{clave}']")
        page.locator(f"button[data-abrir='{clave}']").click()
        revisar(page)
    ir_a(page, "input[name=aviso_antes_de_empezar]")
    expect(page.get_by_label("Aviso 5 minutos antes de empezar una tarea")).to_be_checked()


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


# --- B · Los pasos hechos se siguen viendo junto al de ahora --------------------------------

# Pendiente de antes (tests/e2e/test_encuadre.py, PENDIENTES): con letra 32 y botones de 88,
# la parte «Hacerla» de una tarea en marcha mide ella sola más que un móvil pequeño. La tira de
# pasos no lo empeora (al contrario: ahora mide menos), pero no lo arregla.
PASOS_PENDIENTES = {("peor", "movil-360"), ("peor", "iphone-15-safari")}
# Tras mover el foco, agenda.js ignora «Hecho» durante 500 ms (pulsación larga).
TRAS_LA_ESPERA_MS = 600


def tira_visible(page):
    """Las clases de los pasos que se ven en la tira y si se ve «Te faltan N»."""
    return page.evaluate(
        """() => {
          const tira = document.querySelector('[data-tira-pasos]');
          const se_ve = (el) => el.getClientRects().length > 0;
          const pasos = [...tira.querySelectorAll('.pasos__tira-paso')].filter(se_ve);
          const faltan = tira.querySelector('.pasos__tira-faltan');
          return {
            corta: tira.classList.contains('pasos__tira--corta'),
            pasos: pasos.map((p) => p.className.replace('pasos__tira-paso ', '')),
            faltan: faltan && se_ve(faltan) ? faltan.textContent.trim() : null,
          };
        }"""
    )


@pytest.mark.parametrize("alumno", list(ESTUDIANTES), indirect=True)
@pytest.mark.parametrize("tamano", list(RESOLUCIONES))
@pytest.mark.parametrize("cuantos", [3, 5, 8])
def test_b_los_pasos_hechos_caben_con_3_5_y_8_pasos(
    request, live_server, page, alumno, tamano, cuantos, monkeypatch
):
    """A mitad de la tarea: los hechos con ✓, el de ahora y los que faltan; sin desplazarse.
    Si no cabe entera, se queda el último hecho, el de ahora y «Te faltan N»."""
    perfil = "peor" if peor(alumno) else "defecto"
    if (perfil, tamano) in PASOS_PENDIENTES:
        request.applymarker(
            pytest.mark.xfail(strict=True, reason="«Hacerla» no cabe en un móvil pequeño")
        )
    a_la_hora(monkeypatch, 9, 40)
    hechos = cuantos // 2
    asignacion = tarea_con_pasos(alumno, cuantos, hechos=hechos)
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    ir(page, live_server, "agenda:detalle", asignacion.pk)
    expect(page.get_by_text(f"Paso {hechos + 1} de {cuantos}")).to_be_visible()

    tira = tira_visible(page)
    hecho, ultimo, actual = (
        "pasos__tira-paso--hecho",
        "pasos__tira-paso--hecho pasos__tira-paso--ultimo",
        "pasos__tira-paso--actual",
    )
    if tira["corta"]:
        assert tira["pasos"] == [ultimo, actual]
        assert tira["faltan"] == f"Te faltan {cuantos - hechos}"
    else:
        falta = ["pasos__tira-paso--falta"] * (cuantos - hechos - 1)
        assert tira["pasos"] == [hecho] * (hechos - 1) + [ultimo, actual] + falta
        assert tira["faltan"] is None  # entera, los que faltan ya se ven
    # Los hechos llevan su ✓ (forma, no solo color) a la vista.
    assert page.locator(".pasos__tira-paso--ultimo .pasos__tira-marca").is_visible()
    # Manu, 04/12: que no se vean tan pequeños. En la tableta, en su fila y más grandes.
    lado = page.locator(".pasos__tira-paso--actual").bounding_box()["width"]
    assert lado >= (48 if tamano in MOVILES else 64), lado
    revisar(page, letra=peor(alumno))


@pytest.mark.parametrize("alumno", list(ESTUDIANTES), indirect=True)
@pytest.mark.parametrize("tamano", list(RESOLUCIONES))
def test_b_con_todos_hechos_los_pasos_se_ven_en_grande(
    live_server, page, alumno, tamano, monkeypatch
):
    """Manu, 04/12: con todos hechos, el sitio del paso de ahora se quedaba vacío y la tira,
    pequeña, en una esquina. Ahora ahí van los pasos en grande, cada uno con su ✓."""
    a_la_hora(monkeypatch, 9, 40)
    asignacion = tarea_con_pasos(alumno, 4, hechos=4)
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    ir(page, live_server, "agenda:detalle", asignacion.pk)
    expect(page.get_by_text("Todos los pasos hechos")).to_be_visible()
    pasos = page.locator(".pasos__tira--completa .pasos__tira-paso")
    expect(pasos).to_have_count(4)
    for i in range(4):
        lado = pasos.nth(i).bounding_box()["width"]
        assert lado >= (64 if tamano in MOVILES else 120), lado
        assert pasos.nth(i).locator(".pasos__tira-marca").is_visible()
    expect(page.get_by_role("link", name="Terminar")).to_be_visible()
    revisar(page, letra=peor(alumno))


@pytest.mark.parametrize("alumno", list(ESTUDIANTES), indirect=True)
@pytest.mark.parametrize("tamano", list(RESOLUCIONES))
def test_el_numero_del_temporizador_circular_cabe_dentro_del_aro(
    request, live_server, page, alumno, tamano, monkeypatch
):
    """Manu, 04/12: con letra grande, el círculo «se comía» los números. Crece con la letra
    y lleva el número y «min» en dos filas, dentro del aro."""
    if ("peor" if peor(alumno) else "defecto", tamano) in PASOS_PENDIENTES:
        request.applymarker(
            pytest.mark.xfail(strict=True, reason="«Hacerla» no cabe en un móvil pequeño")
        )
    alumno.perfil.tipo_temporizador = TipoTemporizador.RADIAL
    alumno.perfil.save()
    a_la_hora(monkeypatch, 9, 40)
    asignacion = tarea_con_pasos(alumno, 4, hechos=1)  # de 9:30 a 10:15: quedan 35 min
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    ir(page, live_server, "agenda:detalle", asignacion.pk)
    expect(page.locator("[data-temporizador-corto]")).to_have_text("35")
    # Las cuatro esquinas del texto, dentro del círculo de dentro del aro (en el SVG, de 88 de
    # lado: radio 36 y trazo 8, así que por dentro queda un radio de 32).
    dentro = page.evaluate(
        """() => {
          const c = document.querySelector('.temporizador-radial-envoltorio')
            .getBoundingClientRect();
          const t = document.querySelector('.temporizador-radial-texto').getBoundingClientRect();
          const radio = (c.width / 88) * 32;
          const cx = c.left + c.width / 2, cy = c.top + c.height / 2;
          return [[t.left, t.top], [t.right, t.top], [t.left, t.bottom], [t.right, t.bottom]]
            .every(([x, y]) => Math.hypot(x - cx, y - cy) <= radio + 1);
        }"""
    )
    assert dentro
    revisar(page, letra=peor(alumno))


@pytest.mark.parametrize(("tamano", "corta"), [("movil-360", True), ("tablet-horizontal", False)])
def test_b_con_8_pasos_en_el_movil_se_acorta_y_en_la_tableta_no(
    live_server, page, alumno, monkeypatch, tamano, corta
):
    a_la_hora(monkeypatch, 9, 40)
    asignacion = tarea_con_pasos(alumno, 8, hechos=4)
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    ir(page, live_server, "agenda:detalle", asignacion.pk)
    tira = tira_visible(page)
    assert tira["corta"] is corta
    assert len(tira["pasos"]) == (2 if corta else 8)
    # Al girar la tableta o hacer la ventana más pequeña, se vuelve a medir.
    otro = "tablet-horizontal" if corta else "movil-360"
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[otro], strict=True)))
    page.wait_for_timeout(200)
    assert tira_visible(page)["corta"] is not corta


@pytest.mark.parametrize("tamano", ["movil-360", "tablet-horizontal"])
def test_b_al_marcar_un_paso_con_el_teclado_la_tira_lo_apunta(
    live_server, page, alumno, monkeypatch, tamano
):
    """Sin recargar (HTMX): el paso pasa a hecho con su ✓ y el foco, al «Hecho» siguiente."""
    a_la_hora(monkeypatch, 9, 40)
    asignacion = tarea_con_pasos(alumno, 5, hechos=1)
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    ir(page, live_server, "agenda:detalle", asignacion.pk)
    page.evaluate("() => { window.misma_pagina = true; }")
    hecho = page.get_by_role("button", name="Hecho, paso 2", exact=True)
    hecho.focus()
    page.wait_for_timeout(TRAS_LA_ESPERA_MS)
    page.keyboard.press("Enter")
    siguiente = page.get_by_role("button", name="Hecho, paso 3", exact=True)
    siguiente.wait_for()
    expect(siguiente).to_be_focused()
    expect(page.locator(".pasos__cuenta")).to_contain_text("Paso 3 de 5")
    # Lo que se lee: los hechos, por su nombre.
    expect(page.locator(".pasos__cuenta")).to_contain_text(
        "Ya has hecho: Coger la agenda (1), Meter el estuche (2)."
    )
    tira = tira_visible(page)
    assert tira["pasos"][-1 if tira["corta"] else 2] == "pasos__tira-paso--actual"
    assert page.locator(".pasos__tira-paso--ultimo").count() == 1
    assert page.evaluate("() => window.misma_pagina === true")
    revisar(page)


# --- C · «En 5 minutos: <tarea>» -------------------------------------------------------------
# Hugo y Sofía tienen «Lavarse las manos» a las 10:30: a las 10:25 llega el aviso.

AVISO_ABIERTO = "dialog#aviso-previo-ventana[open]"


def pedir_el_aviso(page):
    """La misma petición que hace HTMX cada 30 s, sin esperar esos 30 s."""
    page.evaluate(
        """() => {
          const zona = document.getElementById('aviso-previo');
          return htmx.ajax('GET', zona.getAttribute('hx-get'),
                           {source: zona, target: zona, swap: 'innerHTML'});
        }"""
    )


def sin_aviso(page):
    page.wait_for_timeout(1000)  # lo que tarda en llegar si llegara
    expect(page.locator(AVISO_ABIERTO)).to_have_count(0)


@pytest.mark.aviso_previo
@pytest.mark.parametrize("alumno", list(ESTUDIANTES), indirect=True)
@pytest.mark.parametrize("tamano", list(RESOLUCIONES))
def test_c_el_aviso_se_ve_entero_y_pasa_axe(live_server, page, alumno, tamano, monkeypatch):
    a_la_hora(monkeypatch, 10, 25)
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    ir(page, live_server, "agenda:dia")
    ventana = page.get_by_role("dialog", name="En 5 minutos: Lavarse las manos")
    expect(ventana).to_be_visible()
    expect(ventana.get_by_text("Empieza a las 10:30.")).to_be_visible()
    entendido = ventana.get_by_role("button", name="Entendido")
    expect(entendido).to_be_focused()
    assert entendido.bounding_box()["height"] >= 48
    # La ventana no se desplaza: todo lo que lleva se ve.
    assert page.evaluate(
        "() => { const d = document.getElementById('aviso-previo-ventana');"
        " return d.scrollHeight <= d.clientHeight + 1; }"
    )
    revisar(page, letra=peor(alumno))


@pytest.mark.aviso_previo
@pytest.mark.parametrize("tamano", ["movil-360", "tablet-horizontal"])
def test_c_con_el_teclado_el_foco_vuelve_y_no_sale_dos_veces(
    live_server, page, alumno, monkeypatch, tamano
):
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[tamano], strict=True)))
    a_la_hora(monkeypatch, 10, 20)  # aún no toca
    ir(page, live_server, "agenda:dia")
    sin_aviso(page)
    # Está en la agenda con el foco en «volver»; a las 10:25 llega el aviso.
    volver = page.locator(".barra a").first
    volver.focus()
    a_la_hora(monkeypatch, 10, 25)
    pedir_el_aviso(page)
    ventana = page.locator(AVISO_ABIERTO)
    expect(ventana).to_be_visible()
    expect(ventana.get_by_role("button", name="Entendido")).to_be_focused()
    page.keyboard.press("Escape")
    expect(ventana).to_have_count(0)
    expect(volver).to_be_focused()  # el foco vuelve a donde estaba
    # Nunca dos veces: ni al pedirlo otra vez, ni al recargar, ni en otra pantalla.
    pedir_el_aviso(page)
    sin_aviso(page)
    page.reload()
    sin_aviso(page)
    ir(page, live_server, "horario:mi_horario")
    sin_aviso(page)


@pytest.mark.aviso_previo
def test_c_dentro_de_otra_tarea_tambien_avisa(live_server, page, alumno, monkeypatch):
    """En tableta: en un móvil de 360×640, en los 5 últimos minutos de una tarea con pasos, el
    aviso del temporizador («¡Quedan 4 minutos!» y la siguiente tarea) ya hacía desplazarse
    <main> antes de este cambio (pendiente del temporizador, apuntado en la decisión 0009)."""
    a_la_hora(monkeypatch, 10, 25)
    otra = tarea_con_pasos(alumno, 3, hechos=1, inicio=(10, 0), fin=(10, 29))
    page.set_viewport_size(TABLETA)
    ir(page, live_server, "agenda:detalle", otra.pk)
    ventana = page.get_by_role("dialog", name="En 5 minutos: Lavarse las manos")
    expect(ventana).to_be_visible()
    entendido = ventana.get_by_role("button", name="Entendido")
    expect(entendido).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator(AVISO_ABIERTO)).to_have_count(0)
    # Sigue con su tarea: el «Hecho» del paso de ahora está ahí.
    expect(page.get_by_role("button", name="Hecho, paso 2", exact=True)).to_be_visible()
    revisar(page)


@pytest.mark.aviso_previo
def test_c_no_avisa_de_la_tarea_que_tiene_abierta(live_server, page, alumno, monkeypatch):
    a_la_hora(monkeypatch, 10, 25)
    manos = alumno.asignaciones.get(tarea__nombre__icontains="manos")
    ir(page, live_server, "agenda:detalle", manos.pk)
    sin_aviso(page)
    # En otra pantalla sí (aún no se le había avisado).
    ir(page, live_server, "agenda:dia")
    expect(page.locator(AVISO_ABIERTO)).to_be_visible()
