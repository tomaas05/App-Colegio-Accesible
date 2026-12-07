"""Accesibilidad de las pantallas de las tareas del centro (Javi).

HU-05-03 · Comedor y menú (administrador): la lista del mes con días asignados y
pendientes, y cada formulario, también con errores. HU-05-01 · Reprografía. HU-05-07 ·
Visitas guiadas: la lista, sus formularios y las aulas de visita. Misma comprobación que
test_accesibilidad.py (axe WCAG 2.2 AA y sin scroll horizontal) y, además, sin
desplazamiento vertical (decisión 0005).
HU-05-02 · Hacer un trabajo de reprografía (el estudiante): con las ayudas de ayudas.py, en
los 6 tamaños y con el peor perfil.
HU-05-06 · Anotar las entregas del menú (el estudiante que reparte, B62 y B63): igual, en los
6 tamaños, con el peor perfil (Sofía) y con el de por defecto (Hugo).
Se lanzan con:  pytest -m e2e
"""

from datetime import datetime, time, timedelta

import pytest
from axe_playwright_python.sync_playwright import Axe
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.centro import reprografia, servicios
from apps.usuarios.models import Estudiante, Usuario

from . import ayudas

pytestmark = pytest.mark.e2e

RESOLUCIONES = {
    "movil-vertical": (360, 640),
    "tablet-horizontal": (1280, 800),
    "ordenador": (1366, 768),
}
ETIQUETAS_WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
URL = reverse("centro:comedor")


def revisar(page, nombre):
    ancho, alto = RESOLUCIONES[nombre]
    resultado = Axe().run(page, options={"runOnly": {"type": "tag", "values": ETIQUETAS_WCAG}})
    assert resultado.violations_count == 0, resultado.generate_report()
    tamano = page.evaluate(
        "[document.documentElement.scrollWidth, document.documentElement.scrollHeight]"
    )
    assert tamano[0] <= ancho, f"Scroll horizontal en {nombre}: {tamano[0]}px"
    assert tamano[1] <= alto, f"Scroll vertical en {nombre}: {tamano[1]}px"


@pytest.fixture
def admin(datos, page, live_server, client):
    usuario = Usuario.objects.get(username="admin")
    client.force_login(usuario)
    page.context.add_cookies(
        [{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}]
    )
    # Un día con estudiante y el reparto del mes, para ver las dos cosas en la lista.
    hoy = timezone.localdate()
    dia = next(hoy + timedelta(days=n) for n in range(7) if (hoy + timedelta(days=n)).weekday() < 5)
    hugo = Estudiante.objects.get(codigo_estudiante="A04")
    servicios.asignar_comedor(dia, hugo, time(13), time(14), usuario)
    if servicios.ultimo_dia(hoy) >= dia:
        servicios.asignar_reparto(hoy, hugo, time(11), time(11, 30), [1, 2, 3, 4, 5], usuario)
    return usuario


@pytest.mark.parametrize("abrir", ["", "comedor", "reparto", "menu"])
@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_comedor_y_menu(live_server, page, admin, abrir, nombre):
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(f"{live_server.url}{URL}?abrir={abrir}")
    revisar(page, nombre)


@pytest.mark.parametrize("abrir", ["comedor", "reparto"])
@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_formularios_con_errores(live_server, page, admin, abrir, nombre):
    """Guardar sin rellenar nada: el resumen de errores y cada campo marcado."""
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(f"{live_server.url}{URL}?abrir={abrir}")
    if abrir == "reparto":
        page.evaluate(
            "document.querySelectorAll('input[type=checkbox]')"
            ".forEach((c) => { c.checked = false; })"
        )
    with page.expect_navigation():
        page.evaluate(
            "(accion) => { const f = document.querySelector('form.centro__form');"
            " f.requestSubmit(f.querySelector(`button[value=${accion}]`)); }",
            abrir,
        )
    assert page.locator("[role=alert]").first.is_visible()
    revisar(page, nombre)


# --- HU-05-04 · Anotar quién come (el estudiante encargado, B60 y B61) ------------------


@pytest.fixture
def encargado(datos, page, live_server, client, monkeypatch):
    """Hugo es hoy (un día lectivo) el encargado del comedor y ya ha marcado a alguno."""
    from apps.centro import comedor

    hoy = timezone.localdate()
    dia = next(hoy + timedelta(days=n) for n in range(7) if (hoy + timedelta(days=n)).weekday() < 5)
    monkeypatch.setattr(servicios, "hoy", lambda: dia)
    admin = Usuario.objects.get(username="admin")
    hugo = Estudiante.objects.select_related("usuario").get(codigo_estudiante="A04")
    servicios.asignar_comedor(dia, hugo, time(13), time(14), admin)
    comedor.marcar(hugo, Estudiante.objects.get(codigo_estudiante="A01"), True)
    comedor.marcar(hugo, Estudiante.objects.get(codigo_estudiante="A02"), False)
    client.force_login(hugo.usuario)
    page.context.add_cookies(
        [{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}]
    )
    return hugo


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_anotar_quien_come_clases(live_server, page, encargado, nombre):
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(f"{live_server.url}{reverse('centro:comedor_hoy')}")
    revisar(page, nombre)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_anotar_quien_come_companeros(live_server, page, encargado, nombre):
    """B61, también tras tocar a un compañero (HTMX) y al intentar terminar sin marcar a todos."""
    from apps.usuarios.models import Clase

    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    clase = Clase.objects.get(nombre="PTVAL 1")
    page.goto(f"{live_server.url}{reverse('centro:comedor_clase', args=[clase.pk])}")
    revisar(page, nombre)

    boton = page.locator("form[data-marcar] button").first
    boton.focus()
    with page.expect_response(lambda r: "/marcar/" in r.url):
        page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    assert page.evaluate("document.activeElement.closest('form[data-marcar]') !== null")
    revisar(page, nombre)

    with page.expect_navigation():
        page.get_by_role("button", name="Clase terminada").click(force=True)
    assert page.locator("[role=alert]").first.is_visible()
    revisar(page, nombre)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_anotar_quien_come_todas_terminadas(live_server, page, encargado, nombre):
    """B60 al acabar: «Volver a la tarea» pasa a ser el botón grande del pie."""
    from apps.centro import comedor

    for clase in comedor.clases_del_centro():
        for e in Estudiante.objects.filter(clase=clase, usuario__is_active=True):
            comedor.marcar(encargado, e, True)
        comedor.terminar_clase(encargado, clase)
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(f"{live_server.url}{reverse('centro:comedor_hoy')}")
    assert page.get_by_role("link", name="Volver a la tarea", exact=True).is_visible()
    revisar(page, nombre)


# --- HU-05-01 · Reprografía (tutor y administrador, B66) -------------------------------


@pytest.fixture
def con_trabajos(datos, page, live_server, client, monkeypatch):
    """Ana (tutora de PTVAL 1) con cuatro trabajos de reprografía; Lucía ya ha empezado uno.
    Devuelve una función que entra como tutor o como administrador."""
    from apps.agenda import servicios as agenda
    from apps.centro import reprografia

    hoy = timezone.localdate()
    dia = next(hoy + timedelta(days=n) for n in range(7) if (hoy + timedelta(days=n)).weekday() < 5)
    monkeypatch.setattr(servicios, "hoy", lambda: dia)
    # También la hora: los trabajos son de 13:00 a 13:30 y Lucía empieza a las 13:05. Sin esto,
    # lanzadas después de las 13:30 fallaban con «hoy esa hora ya ha pasado».
    monkeypatch.setattr(
        agenda, "ahora", lambda: timezone.make_aware(datetime.combine(dia, time(13, 10)))
    )
    tutor = Usuario.objects.get(username="tutor")
    trabajos = []
    for i, (codigo, trabajos_, color) in enumerate(
        [
            ("A01", ["fotocopiar"], False),
            ("A02", ["imprimir", "plastificar"], True),
            ("A03", ["plastificar"], False),
            ("A04", ["imprimir", "fotocopiar", "plastificar"], False),
        ]
    ):
        estudiante = Estudiante.objects.select_related("usuario").get(codigo_estudiante=codigo)
        datos_ = reprografia.Datos(
            estudiante, dia, time(13, 0), time(13, 30), 10 + i, trabajos_, color, f"Aula {i + 1}"
        )
        trabajos.append(reprografia.crear(datos_, tutor))
    lucia = trabajos[0].asignacion.estudiante
    agenda.empezar(
        lucia,
        trabajos[0].asignacion_id,
        timezone.make_aware(datetime.combine(dia, time(13, 5))),
    )

    def entrar(username="tutor"):
        client.force_login(Usuario.objects.get(username=username))
        page.context.add_cookies(
            [
                {
                    "name": "sessionid",
                    "value": client.cookies["sessionid"].value,
                    "url": live_server.url,
                }
            ]
        )
        return trabajos

    return entrar


@pytest.mark.parametrize("pantalla", ["lista", "nueva", "cambiar", "ver", "fases"])
@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_reprografia(live_server, page, con_trabajos, pantalla, nombre):
    trabajos = con_trabajos("tutor")
    url = {
        "lista": reverse("centro:reprografia"),
        "nueva": reverse("centro:reprografia_nueva"),
        "cambiar": reverse("centro:reprografia_cambiar", args=[trabajos[1].pk]),
        "ver": reverse("centro:reprografia_cambiar", args=[trabajos[0].pk]),
        "fases": reverse("centro:reprografia_fases"),
    }[pantalla]
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(f"{live_server.url}{url}")
    revisar(page, nombre)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_reprografia_con_errores(live_server, page, con_trabajos, nombre):
    """Crear sin rellenar nada: el resumen de errores y cada campo marcado (PA2)."""
    con_trabajos("admin")
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(f"{live_server.url}{reverse('centro:reprografia_nueva')}")
    with page.expect_navigation():
        page.evaluate(
            "() => { const f = document.querySelector('form.centro__form');"
            " f.requestSubmit(f.querySelector('button[value=guardar]')); }"
        )
    assert page.locator("[role=alert]").first.is_visible()
    revisar(page, nombre)


# --- HU-05-02 · Hacer un trabajo de reprografía (el estudiante, B64) -------------------

# En un móvil, la parte «Hacerla» de la reprografía (la tira de pasos, el paso de ahora, los
# datos del trabajo y los botones de decidir) no cabe en una pantalla:
#  - con la tarea en marcha, con cualquier perfil (sin los datos ya se desplazaba con letra
#    32, ver PENDIENTES en test_encuadre.py, y en el móvil de 360 también con el perfil por
#    defecto);
#  - antes de empezar, con letra 32 (sin los datos ya se desplazaba en 360 y en el iPhone).
# Se desplaza <main>, el último recurso de la decisión 0005; el texto no se corta. Para
# quitarlo, «Hacerla» tiene que partirse en más pantallas (agenda/tarea.html, de Tomás).
REPRO_PENDIENTES = {
    *(("en_curso", perfil, tamano) for perfil in ("A03", "A04") for tamano in ayudas.MOVILES),
    *(("antes", ayudas.PEOR_PERFIL, tamano) for tamano in ayudas.MOVILES),
}
LISTA_REPRO = "[aria-label='Tu trabajo de reprografía']"


@pytest.fixture
def haciendo_reprografia(request, datos, page, live_server, client, monkeypatch):
    """El estudiante pedido (Sofía, el peor perfil, o Hugo, el de por defecto) tiene hoy (un
    día lectivo), de 13:00 a 13:30, un trabajo de reprografía; son las 13:10."""
    hoy = timezone.localdate()
    dia = next(hoy + timedelta(days=n) for n in range(7) if (hoy + timedelta(days=n)).weekday() < 5)
    monkeypatch.setattr(servicios, "hoy", lambda: dia)
    monkeypatch.setattr(
        agenda, "ahora", lambda: timezone.make_aware(datetime.combine(dia, time(13, 10)))
    )
    estudiante = Estudiante.objects.select_related("usuario").get(codigo_estudiante=request.param)
    datos_ = reprografia.Datos(
        estudiante, dia, time(13), time(13, 30), 20, ["imprimir", "plastificar"], True, "Aula 3"
    )
    trabajo = reprografia.crear(datos_, Usuario.objects.get(username="tutor"))
    ayudas.con_sesion(page, live_server, client, estudiante.usuario)
    return trabajo


@pytest.mark.parametrize("estado", ["antes", "en_curso"])
@pytest.mark.parametrize("tamano", ayudas.RESOLUCIONES)
@pytest.mark.parametrize("haciendo_reprografia", ["A03", "A04"], indirect=True)
def test_hacer_reprografia(request, live_server, page, haciendo_reprografia, tamano, estado):
    """Los datos del trabajo en la tarea, antes de empezar y con la tarea en marcha: axe, sin
    desplazamiento, nada fuera de su sitio y, con Sofía, la letra de su perfil."""
    trabajo = haciendo_reprografia
    estudiante = trabajo.asignacion.estudiante
    if (estado, estudiante.codigo_estudiante, tamano) in REPRO_PENDIENTES:
        request.applymarker(pytest.mark.xfail(strict=True, reason="«Hacerla» no cabe"))
    if estado == "en_curso":
        agenda.empezar(estudiante, trabajo.asignacion_id)
    ancho, alto = ayudas.RESOLUCIONES[tamano]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(f"{live_server.url}{reverse('agenda:detalle', args=[trabajo.asignacion_id])}")
    letra = estudiante.codigo_estudiante == ayudas.PEOR_PERFIL
    ayudas.revisar(page, letra)
    # Antes de empezar, en el móvil, los datos están en la parte «Hacerla»: se va hasta ella.
    ayudas.ir_a(page, LISTA_REPRO)
    lista = page.get_by_role("list", name="Tu trabajo de reprografía")
    textos = [" ".join(t.split()) for t in lista.get_by_role("listitem").all_inner_texts()]
    assert textos == [
        "20 copias",
        "Imprimir y plastificar, en color",
        "Recoge y devuelve el material en: Aula 3",  # el principio, solo para el lector
    ]
    ayudas.revisar(page, letra)


# --- HU-05-06 · Anotar las entregas del menú (el estudiante que reparte, B62 y B63) ------


@pytest.fixture
def repartiendo(request, datos, page, live_server, client, monkeypatch):
    """El estudiante pedido (Sofía, el peor perfil, o Hugo, el de por defecto) reparte el menú
    este mes. Ya se lo ha dado a toda PTVAL 2 (terminada) y a Lucía."""
    from apps.centro import menu

    hoy = timezone.localdate()
    dia = next(hoy + timedelta(days=n) for n in range(7) if (hoy + timedelta(days=n)).weekday() < 5)
    monkeypatch.setattr(servicios, "hoy", lambda: dia)
    admin = Usuario.objects.get(username="admin")
    estudiante = Estudiante.objects.select_related("usuario").get(codigo_estudiante=request.param)
    servicios.asignar_reparto(dia, estudiante, time(11), time(11, 30), [1, 2, 3, 4, 5], admin)
    for e in Estudiante.objects.filter(clase__nombre="PTVAL 2"):
        menu.entregar(estudiante, e)
    menu.entregar(estudiante, Estudiante.objects.get(codigo_estudiante="A01"))
    ayudas.con_sesion(page, live_server, client, estudiante.usuario)
    return estudiante


def _ver(page, live_server, url, tamano):
    ancho, alto = ayudas.RESOLUCIONES[tamano]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(f"{live_server.url}{url}")


@pytest.mark.parametrize("tamano", ayudas.RESOLUCIONES)
@pytest.mark.parametrize("repartiendo", ["A03", "A04"], indirect=True)
def test_entregar_menu_clases(live_server, page, repartiendo, tamano):
    """B62: cada clase con «Entregados N de M» o «✓ Terminada» y, al pie, lo que falta."""
    _ver(page, live_server, reverse("centro:menu_hoy"), tamano)
    letra = repartiendo.codigo_estudiante == ayudas.PEOR_PERFIL
    ayudas.revisar(page, letra)
    ayudas.ir_a(page, "a.loseta--terminada")
    assert "Terminada" in page.locator("a.loseta--terminada").inner_text()
    ayudas.revisar(page, letra)


@pytest.mark.parametrize("tamano", ayudas.RESOLUCIONES)
@pytest.mark.parametrize("repartiendo", ["A03", "A04"], indirect=True)
def test_entregar_menu_companeros(live_server, page, repartiendo, tamano):
    """B63, también tras dar el menú con el teclado (HTMX): en su sitio queda «✓ Entregado» y
    el foco pasa al «Dar el menú» siguiente, aunque esté en otra página."""
    from apps.usuarios.models import Clase

    clase = Clase.objects.get(nombre="PTVAL 1")
    _ver(page, live_server, reverse("centro:menu_clase", args=[clase.pk]), tamano)
    letra = repartiendo.codigo_estudiante == ayudas.PEOR_PERFIL
    ayudas.revisar(page, letra)

    boton = page.locator("form[data-entregar] button").first
    nombre = boton.get_attribute("aria-label") or boton.inner_text()
    form = boton.locator("xpath=ancestor::form").first
    codigo = form.get_attribute("action").rstrip("/").rsplit("/", 1)[1]
    boton.focus()
    with page.expect_response(lambda r: "/entregar/" in r.url):
        page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    assert page.locator(f"#entrega-{codigo}.menu__entregado").count() == 1, nombre
    assert page.evaluate("document.activeElement.closest('form[data-entregar]') !== null")
    assert page.evaluate("document.activeElement.offsetParent !== null")  # se ve
    assert "Entregados 2 de 6" in page.locator("#menu-cuenta").inner_text()
    ayudas.revisar(page, letra)


@pytest.mark.parametrize("tamano", ayudas.RESOLUCIONES)
@pytest.mark.parametrize("repartiendo", ["A03"], indirect=True)
def test_entregar_menu_clase_terminada(live_server, page, repartiendo, tamano):
    """B63 con todos entregados: sin botones, y «Volver a las clases» es el botón grande."""
    from apps.usuarios.models import Clase

    clase = Clase.objects.get(nombre="PTVAL 2")
    _ver(page, live_server, reverse("centro:menu_clase", args=[clase.pk]), tamano)
    assert page.get_by_role("link", name="Volver a las clases", exact=True).is_visible()
    ayudas.revisar(page, True)


# --- HU-05-07 · Visitas guiadas (administrador, B67) -----------------------------------


@pytest.fixture
def con_visitas(datos, page, live_server, client, monkeypatch):
    """Tres aulas, una visita con dos embajadores (Lucía ya la ha empezado), otra pendiente
    de asignar y otra que ya ha pasado hoy. Entra como administrador."""
    from apps.agenda import servicios as agenda
    from apps.centro import visitas
    from apps.centro.models import VisitaGuiada

    hoy = timezone.localdate()
    dia = next(hoy + timedelta(days=n) for n in range(7) if (hoy + timedelta(days=n)).weekday() < 5)
    monkeypatch.setattr(servicios, "hoy", lambda: dia)
    monkeypatch.setattr(
        agenda, "ahora", lambda: timezone.make_aware(datetime.combine(dia, time(13, 10)))
    )
    admin = Usuario.objects.get(username="admin")
    aulas = [
        visitas.crear_aula("Biblioteca", "Aquí leemos cuentos y buscamos libros."),
        visitas.crear_aula("Huerto", "Plantamos tomates, lechugas y flores."),
        visitas.crear_aula("Taller de cocina", "Preparamos recetas sencillas y recogemos."),
    ]
    lucia, hugo = (
        Estudiante.objects.select_related("usuario").get(codigo_estudiante=c)
        for c in ("A01", "A04")
    )
    guiada = visitas.crear_visita(
        visitas.Datos(dia, time(13), time(13, 45), aulas, [lucia, hugo]), admin
    )
    visitas.crear_visita(visitas.Datos(dia, time(14), time(15), aulas[:2], []), admin)
    pasada = visitas.crear_visita(visitas.Datos(dia, time(15), time(16), aulas[:1], []), admin)
    # Ya ha terminado hoy (a las 13:00): solo se ve.
    VisitaGuiada.objects.filter(pk=pasada.pk).update(hora_inicio=time(12, 40), hora_fin=time(13))
    asignacion = guiada.embajadores.get(asignacion__estudiante=lucia).asignacion
    agenda.empezar(lucia, asignacion.pk, timezone.make_aware(datetime.combine(dia, time(13, 5))))
    client.force_login(admin)
    page.context.add_cookies(
        [{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}]
    )
    return {"guiada": guiada, "pasada": pasada, "aula": aulas[0]}


@pytest.mark.parametrize(
    "pantalla", ["lista", "nueva", "cambiar", "ver", "aulas", "nueva_aula", "cambiar_aula"]
)
@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_visitas_guiadas(live_server, page, con_visitas, pantalla, nombre):
    url = {
        "lista": reverse("centro:visitas"),
        "nueva": reverse("centro:visita_nueva"),
        "cambiar": reverse("centro:visita_cambiar", args=[con_visitas["guiada"].pk]),
        "ver": reverse("centro:visita_cambiar", args=[con_visitas["pasada"].pk]),
        "aulas": reverse("centro:aulas_visita"),
        "nueva_aula": reverse("centro:aula_visita_nueva"),
        "cambiar_aula": reverse("centro:aula_visita_cambiar", args=[con_visitas["aula"].pk]),
    }[pantalla]
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(f"{live_server.url}{url}")
    revisar(page, nombre)


@pytest.mark.parametrize("pantalla", ["visita_nueva", "aula_visita_nueva"])
@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_visitas_guiadas_con_errores(live_server, page, con_visitas, pantalla, nombre):
    """Crear sin rellenar nada: el resumen de errores y cada campo marcado (PA3)."""
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(f"{live_server.url}{reverse(f'centro:{pantalla}')}")
    page.evaluate(
        "document.querySelectorAll('input[type=checkbox]').forEach((c) => { c.checked = false; })"
    )
    with page.expect_navigation():
        page.evaluate(
            "() => { const f = document.querySelector('form.centro__form');"
            " f.requestSubmit(f.querySelector('button.boton--principal')); }"
        )
    assert page.locator("[role=alert]").first.is_visible()
    revisar(page, nombre)
