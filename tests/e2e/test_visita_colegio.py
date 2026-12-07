"""Visita al colegio (30/11, decisión 0008): cada punto, en el navegador.

Lo que se ve y se toca: la flecha «Ahora», la contraseña de 2 de 6 imágenes, la barra solo en
el inicio, la semana del inicio, los botones grandes y la ventana de «No puedo», las flechas
de los lados, el comedor con dos botones, «Mi pantalla» y «Permitir todo» del tutor. El
encuadre de cada pantalla en los 6 tamaños está en test_encuadre.py.
Se lanzan con:  pytest -m e2e tests/e2e/test_visita_colegio.py
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from apps.agenda import servicios as agenda
from apps.centro import comedor
from apps.centro import servicios as centro
from apps.horario import servicios as horario
from apps.perfil.models import CATEGORIAS_PERFIL
from apps.usuarios.models import Estudiante, Usuario
from tests.e2e.ayudas import con_sesion, revisar

pytestmark = pytest.mark.e2e

TABLETA = {"width": 1024, "height": 768}
MOVIL = {"width": 393, "height": 659}
# Un día lectivo (si las pruebas corren en fin de semana, el lunes que viene).
HOY = timezone.localdate()
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)


def a_las(hora, minuto=0):
    return timezone.make_aware(datetime.combine(DIA, time(hora, minuto)))


@pytest.fixture
def lucia(datos, page, live_server, client, monkeypatch):
    """Lucía, un día lectivo a las 10:32, con «Lavarse las manos» empezada."""
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(10, 32))
    monkeypatch.setattr(horario, "ahora", lambda: a_las(10, 32))
    est = Estudiante.objects.get(codigo_estudiante="A01")
    manos = est.asignaciones.get(tarea__nombre__icontains="manos")
    agenda.empezar(est, manos.pk, a_las(10, 30))
    con_sesion(page, live_server, client, est.usuario)
    page.set_viewport_size(TABLETA)
    return est


def ir(page, live_server, nombre, *args, query=""):
    page.goto(live_server.url + reverse(nombre, args=args) + query)


# --- 1 y 15 · La flecha «Ahora», grande, dice «Ahora» y no parece un botón ----------------


def test_1_la_flecha_ahora_se_ve_grande_y_no_se_puede_pulsar(live_server, page, lucia):
    ir(page, live_server, "horario:mi_horario")
    # En la tableta, la palabra «Ahora» encima de la línea y el triángulo debajo.
    texto = page.locator(".linea__flecha-texto")
    expect(texto).to_be_visible()
    expect(texto).to_contain_text("Ahora 10:32")  # y la hora, que ya no está en la barra
    flecha = page.locator(".linea__flecha")
    assert flecha.evaluate("e => getComputedStyle(e).pointerEvents") == "none"
    # Ya no hay píldoras «▶ Ahora / ○ Después / ✓ Ya ha pasado».
    assert page.locator(".chip", has_text="Ahora").count() == 0
    expect(page.locator(".momento--ahora").first).to_be_visible()


# --- 2 y 3 · Contraseña: 6 imágenes, se eligen 2, en gris hasta elegirlas ------------------


def test_2_y_3_la_contrasena_es_de_2_de_6_y_las_imagenes_toman_color(live_server, page, datos):
    page.set_viewport_size(MOVIL)
    ir(page, live_server, "usuarios:entrar_estudiante", "A01")
    losetas = page.locator(".losetas--acceso .loseta--marcar")
    expect(losetas).to_have_count(6)
    perro = losetas.filter(has_text="perro")
    filtro = "e => getComputedStyle(e.querySelector('.loseta__imagen')).filter"
    assert "grayscale" in perro.evaluate(filtro)

    perro.click()
    assert perro.evaluate(filtro) == "none"
    losetas.filter(has_text="sol").click()
    # Una tercera no se elige: se avisa.
    gato = losetas.filter(has_text="gato")
    gato.click()
    assert not gato.locator("input").is_checked()
    expect(page.locator("[data-contador-aviso]")).to_be_visible()

    with page.expect_navigation():
        page.get_by_role("button", name="Entrar").click()
    assert page.url.endswith(reverse("horario:inicio"))


# --- 4 y 5 · La barra completa solo en el inicio; la semana con los días ------------------


def test_4_y_5_el_inicio_lleva_la_barra_y_un_dia_abre_su_horario(live_server, page, lucia):
    ir(page, live_server, "horario:inicio")
    expect(page.get_by_role("button", name="Salir")).to_be_visible()
    dias = page.locator(".semana-inicio__dia")
    expect(dias).to_have_count(5)
    hoy = page.locator('[aria-current="date"]')
    expect(hoy).to_have_count(1)
    # Hoy es más grande que los demás (no solo otro color).
    otro = page.locator(".semana-inicio__dia:not(.semana-inicio__dia--hoy)").first
    assert hoy.bounding_box()["width"] > otro.bounding_box()["width"]

    page.get_by_role("link", name="Martes", exact=False).first.click()
    page.wait_for_url(lambda url: url.endswith("?dia=2"))
    expect(page.locator("h1")).to_contain_text("Martes")
    # Sin la fila de días, sin «Salir» y con volver al inicio con su pictograma.
    assert page.locator(".mi-horario__dias").count() == 0
    assert page.get_by_role("button", name="Salir").count() == 0
    # (Lucía tiene el perfil «solo texto»: su botón de volver lleva la palabra, sin dibujo.)
    expect(page.locator(f'a.volver-picto[href="{reverse("horario:inicio")}"]')).to_be_visible()


def test_7_mi_semana_se_ha_retirado(live_server, page, lucia):
    ir(page, live_server, "agenda:semana")
    assert page.url.endswith(reverse("horario:inicio"))
    ir(page, live_server, "agenda:dia")
    assert page.get_by_text("Mi semana").count() == 0


# --- 8, 10 y 12 · Dentro de la tarea ------------------------------------------------------


def test_8_y_10_en_la_tarea_solo_ahora_y_botones_grandes(live_server, page, lucia):
    manos = lucia.asignaciones.get(tarea__nombre__icontains="manos")
    ir(page, live_server, "agenda:detalle", manos.pk)
    assert page.locator("main").get_by_text("Pendiente").count() == 0
    expect(page.locator(".paso .momento--ahora")).to_have_count(1)
    no_puedo = page.get_by_role("link", name="No puedo hacerla")
    expect(no_puedo).to_be_visible()
    assert no_puedo.bounding_box()["height"] >= 0.12 * TABLETA["height"] - 1


def test_10_empezar_y_no_puedo_son_grandes_e_iguales(live_server, page, client, datos, monkeypatch):
    """Hugo, a las 10:32, con «Lavarse las manos» sin empezar: las dos únicas opciones."""
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(10, 32))
    hugo = Estudiante.objects.get(codigo_estudiante="A04")
    con_sesion(page, live_server, client, hugo.usuario)
    page.set_viewport_size(TABLETA)
    manos = hugo.asignaciones.get(tarea__nombre__icontains="manos")
    ir(page, live_server, "agenda:detalle", manos.pk)
    empezar = page.get_by_role("button", name="Empezar")
    no_puedo = page.get_by_role("link", name="No puedo hacerla")
    expect(empezar).to_be_visible()
    expect(no_puedo).to_be_visible()
    alto = 0.12 * TABLETA["height"] - 1
    caja_e, caja_n = empezar.bounding_box(), no_puedo.bounding_box()
    assert caja_e["height"] >= alto and caja_n["height"] >= alto
    assert abs(caja_e["height"] - caja_n["height"]) <= 2  # iguales


def test_12_no_puedo_tiene_botones_que_dicen_lo_que_hacen(live_server, page, lucia):
    manos = lucia.asignaciones.get(tarea__nombre__icontains="manos")
    ir(page, live_server, "agenda:detalle", manos.pk)
    page.get_by_role("link", name="No puedo hacerla").click()
    ventana = page.locator("dialog#confirmar-no-puedo")
    expect(ventana).to_be_visible()
    # Sin «Sí» ni «No»; el foco empieza en la opción segura.
    assert ventana.get_by_role("button", name="No", exact=True).count() == 0
    seguir = ventana.get_by_role("button", name="Seguir con la tarea")
    expect(seguir).to_be_focused()
    expect(ventana.get_by_role("button", name="No puedo hacerla")).to_be_visible()
    seguir.click()
    expect(ventana).to_be_hidden()


# --- 11 · Flechas a los lados de las tareas -----------------------------------------------


def test_11_las_flechas_de_los_lados_pasan_las_tareas(live_server, page, lucia):
    lucia.perfil.max_tarjetas = 1
    lucia.perfil.save(update_fields=["max_tarjetas"])
    ir(page, live_server, "agenda:dia")
    despues = page.get_by_role("button", name="Tareas de después")
    expect(despues).to_be_visible()
    primera = page.locator("#tareas > li:not([hidden])").first.inner_text()
    despues.click()
    expect(page.locator("#tareas > li:not([hidden])").first).not_to_have_text(primera)
    expect(page.get_by_role("button", name="Tareas de antes")).to_be_enabled()
    # Están a los lados: la de antes, a la izquierda de las tareas, y la de después, a la derecha.
    lista = page.locator("#tareas").bounding_box()
    assert page.get_by_role("button", name="Tareas de antes").bounding_box()["x"] < lista["x"]
    assert despues.bounding_box()["x"] >= lista["x"] + lista["width"] - 1


# --- 9 · Comedor: «Come» y «No come» de un toque --------------------------------------------


@pytest.fixture
def encargado(datos, page, live_server, client, monkeypatch):
    monkeypatch.setattr(centro, "hoy", lambda: DIA)
    hugo = Estudiante.objects.select_related("usuario").get(codigo_estudiante="A04")
    centro.asignar_comedor(DIA, hugo, time(13), time(14), Usuario.objects.get(username="admin"))
    comedor.marcar(hugo, Estudiante.objects.get(codigo_estudiante="A01"), True)
    con_sesion(page, live_server, client, hugo.usuario)
    page.set_viewport_size(TABLETA)
    return hugo


def test_9_no_come_de_un_toque_y_el_foco_se_queda(live_server, page, encargado):
    clase = Estudiante.objects.get(codigo_estudiante="A03").clase
    ir(page, live_server, "centro:comedor_clase", clase.pk)
    no_come = page.get_by_role("button", name="No come Sofía", exact=True)
    come = page.get_by_role("button", name="Come Sofía", exact=True)
    expect(no_come).to_have_attribute("aria-pressed", "false")
    no_come.focus()
    with page.expect_response(lambda r: "/marcar/" in r.url):
        page.keyboard.press("Enter")
    expect(no_come).to_have_attribute("aria-pressed", "true")
    expect(come).to_have_attribute("aria-pressed", "false")
    expect(no_come).to_be_focused()
    expect(page.locator("#comedor-cuenta")).to_contain_text("Marcados 2 de 6")
    # Y se corrige con el otro botón.
    come.click()
    expect(come).to_have_attribute("aria-pressed", "true")
    expect(no_come).to_have_attribute("aria-pressed", "false")


# --- 6 · «Mi pantalla»: el alumno cambia lo que su tutor le deja ----------------------------


def test_6_el_alumno_cambia_su_letra_y_se_ve_al_momento(live_server, page, lucia):
    lucia.perfil.puede_cambiar = ["tamano_letra"]
    lucia.perfil.save(update_fields=["puede_cambiar"])
    ir(page, live_server, "horario:inicio")
    page.get_by_role("link", name="Mi pantalla").click()
    page.get_by_role("link", name="Tamaño de letra").click()
    with page.expect_navigation():
        page.get_by_role("button", name="Muy grande (32 px)").click()
    assert page.locator("html").get_attribute("data-letra") == "32"
    # Hay dos avisos «status»: el del cambio y el de la voz (HU-04-03), que está vacío.
    expect(page.get_by_role("status").filter(has_text="Hecho")).to_be_visible()
    expect(page.get_by_role("button", name="Muy grande (32 px)")).to_have_attribute(
        "aria-pressed", "true"
    )


def test_6_el_tutor_lo_permite_todo_de_un_toque(live_server, page, client, datos):
    con_sesion(page, live_server, client, Usuario.objects.get(username="tutor"))
    page.set_viewport_size(TABLETA)
    ir(page, live_server, "perfil:editar", "A01")
    casillas = page.locator("input[name=puede_cambiar]")
    total = len(CATEGORIAS_PERFIL)
    assert casillas.count() == total
    assert page.locator("input[name=puede_cambiar]:checked").count() == 0
    page.get_by_role("button", name="Permitir todo").click()
    expect(page.locator("input[name=puede_cambiar]:checked")).to_have_count(total)
    page.get_by_role("button", name="No permitir nada").click()
    expect(page.locator("input[name=puede_cambiar]:checked")).to_have_count(0)


# --- 13 y 16 · «Tareas de hoy» con pictograma y el reloj de agujas --------------------------


def test_13_y_16_tareas_de_hoy_con_pictograma_y_reloj_de_agujas(
    live_server, page, lucia, horario_de_clase
):
    ir(page, live_server, "horario:mi_horario")
    tareas = page.get_by_role("link", name="Tareas de hoy")
    expect(tareas).to_be_visible()
    expect(tareas.locator("img")).to_be_visible()
    # El reloj de cada clase es un botón (se ve en grande) que dice la hora.
    reloj = page.locator(".reloj-boton").first
    expect(reloj).to_be_visible()
    expect(reloj.locator(".reloj-agujas__dibujo")).to_be_visible()
    assert "De " in reloj.text_content()


# --- 19 · Buscar dentro de un desplegable largo (sin recargar ni perder lo escrito) ---------


def test_19_buscar_estudiante_en_el_desplegable_del_comedor(live_server, page, client, datos):
    con_sesion(page, live_server, client, Usuario.objects.get(username="admin"))
    page.set_viewport_size(TABLETA)
    page.goto(live_server.url + reverse("centro:comedor") + "?abrir=comedor")
    buscar = page.get_by_role("searchbox", name="Buscar estudiante").first
    expect(buscar).to_be_visible()
    lista = page.locator("select[name$=estudiante]").last
    antes = lista.locator("option").count()
    buscar.fill("lucia")
    opciones = lista.locator("option")
    expect(opciones).not_to_have_count(antes)
    textos = [t.strip() for t in opciones.all_inner_texts() if t.strip()]
    assert any("Lucía" in t for t in textos)
    assert all(
        "Lucía" in t or not lista.locator("option").nth(i).get_attribute("value")
        for i, t in enumerate(opciones.all_inner_texts())
    )
    # Intro en el buscador no envía el formulario.
    buscar.press("Enter")
    assert "abrir=comedor" in page.url
    expect(page.locator("[data-filtrar-estado]").last).to_contain_text("Coincide")


# --- 16 · El reloj se toca para verlo en grande; el tutor elige cómo se ve la hora ---------


@pytest.mark.parametrize("tamano", [TABLETA, MOVIL], ids=["tableta", "movil"])
def test_16_el_reloj_se_toca_y_se_ve_en_grande(live_server, page, lucia, tamano, horario_de_clase):
    page.set_viewport_size(tamano)
    ir(page, live_server, "horario:mi_horario")
    reloj = page.locator(".reloj-boton:visible").first
    expect(reloj).to_be_visible()
    nombre = reloj.locator(":scope > .visualmente-oculto").text_content()
    assert nombre.startswith("Ver la hora en grande: De ")
    reloj.click()
    ventana = page.locator("dialog.reloj-grande")
    expect(ventana).to_be_visible()
    cerrar = ventana.get_by_role("button", name="Cerrar")
    expect(cerrar).to_be_focused()
    grande = ventana.get_by_role("img").bounding_box()
    assert grande["width"] >= 0.6 * min(tamano["width"], tamano["height"]) - 1
    revisar(page)  # axe, sin desplazamiento y nada fuera de la pantalla
    page.keyboard.press("Escape")
    expect(ventana).to_be_hidden()
    expect(reloj).to_be_focused()


def test_16_en_tareas_de_hoy_el_reloj_no_es_un_boton(live_server, page, lucia):
    """La tarjeta entera abre la tarea: un botón dentro de un enlace no vale."""
    ir(page, live_server, "agenda:dia")
    assert page.locator(".tarjeta .reloj-boton").count() == 0
    assert page.locator(".tarjeta .reloj-agujas__dibujo").count() > 0


def test_16_con_la_hora_en_numeros_no_hay_reloj(live_server, page, lucia):
    lucia.perfil.muestra_hora = "numero"
    lucia.perfil.save(update_fields=["muestra_hora"])
    ir(page, live_server, "horario:mi_horario")
    assert page.locator(".reloj-agujas__dibujo").count() == 0
    assert page.locator(".reloj-boton").count() == 0
    expect(page.locator(".reloj-agujas__texto").first).to_be_visible()


# --- El aviso de 1 minuto solo suena si el tutor lo quiere (HU-07-02, revisión del 01/12) ---


@pytest.mark.parametrize(
    "aviso_5, aviso_1, antes, despues",
    [(True, False, 1, 1), (True, True, 1, 2), (False, False, 0, 0)],
    ids=["solo-5-min", "los-dos", "ninguno"],
)
def test_los_avisos_del_temporizador_hacen_caso_al_tutor(
    live_server, page, client, datos, monkeypatch, aviso_5, aviso_1, antes, despues
):
    """Cuántas veces suena: a los 5 minutos y, si está puesto, en el último minuto. Antes el
    JS no leía las casillas (dataset.aviso1 no existe: el atributo es data-aviso-1) y los dos
    avisos sonaban siempre."""
    from django.utils import timezone

    hugo = Estudiante.objects.get(codigo_estudiante="A04")
    hugo.perfil.aviso_5_min, hugo.perfil.aviso_1_min = aviso_5, aviso_1
    hugo.perfil.sonidos_activos, hugo.perfil.baja_sobrecarga_sensorial = True, False
    hugo.perfil.save()
    # 12:24:59: a «Regar las plantas» (12:00 a 12:30) le quedan 301 s.
    monkeypatch.setattr(
        agenda, "ahora", lambda: timezone.make_aware(datetime.combine(DIA, time(12, 24, 59)))
    )
    regar = hugo.asignaciones.get(tarea__nombre__icontains="regar")
    agenda.empezar(hugo, regar.pk)
    con_sesion(page, live_server, client, hugo.usuario)
    page.add_init_script(
        "window.__sonidos = 0;"
        "HTMLMediaElement.prototype.play = function () {"
        "  window.__sonidos += 1; return Promise.resolve(); };"
    )
    page.clock.install()
    page.set_viewport_size(TABLETA)
    ir(page, live_server, "agenda:detalle", regar.pk)
    page.clock.run_for(2_000)  # entra en los 5 minutos
    assert page.evaluate("window.__sonidos") == antes
    page.clock.run_for(4 * 60_000 + 10_000)  # ya en el último minuto
    aviso = page.locator("[data-temporizador-aviso]")
    if aviso_5 or aviso_1:
        expect(aviso).to_be_visible()
    else:
        expect(aviso).to_be_hidden()
    assert page.evaluate("window.__sonidos") == despues
