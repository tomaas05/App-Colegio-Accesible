"""Accesibilidad de las pantallas de usuarios y acceso (Manu).

Misma comprobación que test_accesibilidad.py (axe WCAG 2.2 AA y sin scroll horizontal) para
las pantallas que no se ven sin más: la entrada de adultos con errores, el bloqueo, el panel
de cada rol (pide sesión) y la entrada del estudiante con datos de prueba (HU-01-06).
Se lanzan con:  pytest -m e2e
"""

import pytest
from axe_playwright_python.sync_playwright import Axe
from django.urls import reverse
from playwright.sync_api import expect

from apps.usuarios.models import Usuario
from tests.e2e.ayudas import ir_a

pytestmark = pytest.mark.e2e

RESOLUCIONES = {
    "movil-vertical": (360, 640),
    "tablet-horizontal": (1280, 800),
    "ordenador": (1366, 768),
}
ETIQUETAS_WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]


def revisar(page, nombre):
    ancho, _ = RESOLUCIONES[nombre]
    resultado = Axe().run(page, options={"runOnly": {"type": "tag", "values": ETIQUETAS_WCAG}})
    assert resultado.violations_count == 0, resultado.generate_report()
    ancho_documento = page.evaluate("document.documentElement.scrollWidth")
    assert ancho_documento <= ancho, f"Scroll horizontal en {nombre}: {ancho_documento}px"


def con_sesion(page, live_server, client, usuario):
    client.force_login(usuario)
    page.context.add_cookies(
        [{"name": "sessionid", "value": client.cookies["sessionid"].value, "url": live_server.url}]
    )


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_entrar_con_errores(live_server, page, datos, nombre):
    """B12 con los mensajes de error a la vista (campos vacíos y datos que no coinciden)."""
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(live_server.url + reverse("usuarios:entrar"))
    page.click("button[type=submit]")
    revisar(page, nombre)
    page.fill("#id_username", "tutor")
    page.fill("#id_password", "no-es-esta")
    page.click("button[type=submit]")
    assert page.locator("[role=alert]").is_visible()
    revisar(page, nombre)


@pytest.mark.parametrize("rol", ["admin", "tutor", "profesional", "familiar"])
@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_panel_de_cada_rol(live_server, page, client, datos, rol, nombre):
    """B13 · Panel."""
    con_sesion(page, live_server, client, Usuario.objects.get(username=rol))
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(live_server.url + reverse("usuarios:panel"))
    revisar(page, nombre)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_bloqueo(live_server, page, settings, datos, nombre):
    """Pantalla de axes tras 5 fallos (HU-01-07, PA5)."""
    settings.AXES_ENABLED = True
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(live_server.url + reverse("usuarios:entrar"))
    for _ in range(5):
        page.fill("#id_username", "tutor")
        page.fill("#id_password", "no-es-esta")
        page.click("button[type=submit]")
    assert "Espera 5 minutos" in page.content()
    revisar(page, nombre)


# --- HU-01-06 · Entrar como estudiante ---


def tamano(nombre):
    return dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True))


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_portada_clases_y_avatares(live_server, page, datos, nombre):
    """B01 + B02 · ¿Cuál es tu clase? (con «Soy un adulto» en pequeño) y B03 · avatares."""
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + reverse("inicio"))
    revisar(page, nombre)
    assert page.get_by_role("link", name="Soy un adulto").is_visible()
    page.click("text=PTVAL 1")
    assert page.locator(".loseta__nombre", has_text="Lucía").is_visible()
    revisar(page, nombre)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_rejilla_de_imagenes_con_error(live_server, page, datos, nombre):
    """Rejilla de Lucía (2 de 6, decisión 0008): sin elegir nada y con el aviso de error."""
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + reverse("usuarios:entrar_estudiante", args=["A01"]))
    revisar(page, nombre)
    for palabra in ("perro", "gato"):  # la buena es perro y sol
        page.locator("label.loseta--marcar", has_text=palabra).click()
    page.click("button[type=submit]")
    assert page.locator("[role=alert]").is_visible()
    revisar(page, nombre)


def test_rejilla_no_deja_marcar_una_tercera_imagen(live_server, page, datos):
    """Decisión 0008: con 2 elegidas, una tercera no se marca y se avisa; las demás no se
    apagan (antes se desactivaban y parecía que no se podían tocar)."""
    page.goto(live_server.url + reverse("usuarios:entrar_estudiante", args=["A01"]))
    loseta = lambda palabra: page.locator("label.loseta--marcar", has_text=palabra)  # noqa: E731
    for palabra in ("perro", "gato"):
        loseta(palabra).click()
    assert page.locator("[data-contador-n]").inner_text() == "2"
    loseta("luna").click()
    assert not loseta("luna").locator("input").is_checked()
    expect(page.locator("[data-contador-aviso]")).to_be_visible()
    assert page.locator("input[name=imagenes]:disabled").count() == 0
    loseta("gato").click()  # quitar una vuelve a dejar elegir
    loseta("sol").click()
    assert page.locator("[data-contador-n]").inner_text() == "2"
    page.click("button[type=submit]")
    page.wait_for_url("**/horario/semana/")  # su inicio: la semana (decisión 0008)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_contrasena_del_estudiante(live_server, page, datos, nombre):
    """Mateo escribe su contraseña; con una equivocada sale el aviso."""
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + reverse("usuarios:entrar_estudiante", args=["A02"]))
    revisar(page, nombre)
    page.fill("#id_password", "no-es-esta")
    page.click("button[type=submit]")
    assert page.locator("[role=alert]").is_visible()
    revisar(page, nombre)


# --- HU-01-01 · Pantallas del administrador ---


def como_admin(page, live_server, client):
    con_sesion(page, live_server, client, Usuario.objects.get(username="admin"))


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_lista_de_usuarios(live_server, page, client, datos, nombre):
    """B20 · Usuarios, con la tabla y los filtros."""
    como_admin(page, live_server, client)
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + reverse("usuarios:lista"))
    revisar(page, nombre)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_crear_cuenta_con_errores_y_por_rol(live_server, page, client, datos, nombre):
    """B21 · Crear cuenta: vacía con errores, y con las secciones de estudiante y de adulto."""
    como_admin(page, live_server, client)
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + reverse("usuarios:crear"))
    page.click("main form button[type=submit]")
    assert page.locator("[role=alert]").is_visible()
    revisar(page, nombre)

    # El formulario va por pantallas (decisión 0005): con errores empieza por el resumen.
    ir_a(page, "#id_rol")
    page.select_option("#id_rol", "estudiante")
    ir_a(page, '[data-solo="estudiante"]')
    assert page.locator('[data-solo="adulto"]:visible').count() == 0
    revisar(page, nombre)

    ir_a(page, "#id_rol")
    page.select_option("#id_rol", "tutor")
    ir_a(page, '[data-solo="adulto"]')
    assert page.locator('[data-solo="estudiante"]:visible').count() == 0
    revisar(page, nombre)


def test_crear_un_estudiante_desde_el_navegador(live_server, page, client, datos):
    """El recorrido completo con JavaScript: rol, clase, 3 imágenes y crear."""
    como_admin(page, live_server, client)
    page.goto(live_server.url + reverse("usuarios:crear"))
    page.select_option("#id_rol", "estudiante")
    page.fill("#id_nombre", "Noa")
    ir_a(page, "#id_clase")
    page.select_option("#id_clase", label="PTVAL 1 (2026-2027)")
    # #id_imagenes: las de la contraseña (la galería de avatares también son losetas).
    ir_a(page, "#id_imagenes label.loseta--marcar")
    for palabra in ("luna", "casa"):  # 2 de 6 (decisión 0008)
        page.locator("#id_imagenes label.loseta--marcar", has_text=palabra).click()
    ir_a(page, "main form button[type=submit]:not([hidden])")
    page.click("main form button[type=submit]:not([hidden])")
    page.wait_for_url("**/usuarios/?clase=*")
    assert "Cuenta creada: Noa" in page.content()


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_cargar_lista_con_resultado(live_server, page, client, datos, nombre, tmp_path):
    """Cargar una lista: el resultado con una fila buena y una mala."""
    como_admin(page, live_server, client)
    archivo = tmp_path / "lista.csv"
    archivo.write_text(
        "nombre;apellidos;imagenes;contrasena\nIris;Sol;gato luna;\nMal;Uno;perro;\n",
        encoding="utf-8",
    )
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + reverse("usuarios:cargar"))
    revisar(page, nombre)
    ir_a(page, "#id_clase")
    page.select_option("#id_clase", label="PTVAL 1 (2026-2027)")
    page.set_input_files("#id_archivo", str(archivo))
    page.click("main form button[type=submit]")
    # Esperar al resultado: leer page.content() justo después del clic fallaba a veces
    # mientras la página todavía estaba cargando la respuesta.
    expect(page.get_by_text("Se ha creado 1 cuenta")).to_be_visible()
    revisar(page, nombre)


# --- HU-03-11 · Horario escolar (Javi) ---


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_horario_escolar_del_administrador(live_server, page, client, datos, nombre):
    """B37 · Horario escolar, también con el aviso de casilla ocupada (PA3)."""
    con_sesion(page, live_server, client, Usuario.objects.get(username="admin"))
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(live_server.url + reverse("horario:cargar"))
    revisar(page, nombre)
    # En el móvil «Poner una asignatura» está plegado: se abre (y ocupa el sitio de la tabla).
    if not page.locator("#asignatura").is_visible():
        page.click(".horario__poner summary")
    page.select_option("#asignatura", index=1)
    page.click(".horario__form button[type=submit]")
    assert page.locator("[role=alert]").is_visible()
    revisar(page, nombre)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_mi_horario_del_estudiante(live_server, page, client, datos, nombre):
    """El estudiante ve el horario de su clase (PA1 y PA4)."""
    lucia = Usuario.objects.get(username="est-a01")
    con_sesion(page, live_server, client, lucia)
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(live_server.url + reverse("horario:mi_horario") + "?dia=1")
    revisar(page, nombre)


# --- HU-01-04 · Vínculos (B25) y «Tus estudiantes» en el panel ---


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_vinculos_con_el_aviso_de_un_segundo_familiar(live_server, page, client, datos, nombre):
    """B25 con Lucía elegida, el aviso de cambio de tutor y el error de un segundo familiar."""
    como_admin(page, live_server, client)
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + reverse("usuarios:vinculos"))
    revisar(page, nombre)
    page.goto(live_server.url + reverse("usuarios:vinculos") + "?estudiante=A01")
    revisar(page, nombre)

    page.select_option("#id_tutor", label="Pedro Gómez Sanz")
    aviso = page.locator("[data-aviso-tutor]")
    assert aviso.is_visible()
    assert "de Ana Martín Ruiz a Pedro Gómez Sanz" in aviso.inner_text()
    revisar(page, nombre)

    # En el móvil, con el aviso del tutor, «Familiar» pasa a la pantalla siguiente.
    ir_a(page, "#id_nuevo_familiar")
    page.select_option("#id_nuevo_familiar", label="Javier Ortega Ramos")
    page.click("button[value=anadir]")
    assert page.locator("[role=alert]").is_visible()
    assert "Solo puede tener uno" in page.content()
    revisar(page, nombre)


def test_vinculos_buscar_filtra_la_lista_sin_recargar(live_server, page, client, datos):
    como_admin(page, live_server, client)
    page.goto(live_server.url + reverse("usuarios:vinculos"))
    page.fill("#vinculos-q", "pablo")
    opciones = page.locator("#vinculos-est option")
    assert opciones.count() == 1
    assert opciones.first.inner_text() == "Pablo Díaz"
    page.fill("#vinculos-q", "nadie")
    assert page.locator("#vinculos-est option").first.inner_text() == "Ningún estudiante coincide"
    page.fill("#vinculos-q", "lucia")  # sin tilde también la encuentra
    page.click("text=Ver sus vínculos")
    assert page.locator(".barra__persona", has_text="Lucía Fernández").is_visible()


def test_vinculos_cambiar_familiar_y_guardar(live_server, page, client, datos):
    """El recorrido completo: quitar a Carmen, añadir a Javier y guardar."""
    como_admin(page, live_server, client)
    page.goto(live_server.url + reverse("usuarios:vinculos") + "?estudiante=A01")
    ir_a(page, "button[value=quitar]")
    page.click("button[value=quitar]")
    assert page.locator("text=Hay cambios sin guardar").is_visible()
    ir_a(page, "#id_nuevo_familiar")
    page.select_option("#id_nuevo_familiar", label="Javier Ortega Ramos")
    page.click("button[value=anadir]")
    ir_a(page, "button[value=guardar]")
    page.click("button[value=guardar]")
    assert "Vínculos de Lucía Fernández guardados." in page.content()
    ir_a(page, ".vinculos__persona")
    assert page.locator(".vinculos__persona", has_text="Javier Ortega Ramos").is_visible()


# --- HU-01-08 · Elegir mis estudiantes (Javi) ---


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_mis_estudiantes(live_server, page, client, datos, nombre):
    """B26 · Elegir mis estudiantes, tras guardar (con el aviso de «Guardado»)."""
    con_sesion(page, live_server, client, Usuario.objects.get(username="profesional"))
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(live_server.url + reverse("usuarios:mis_estudiantes"))
    revisar(page, nombre)
    ir_a(page, "input[name=elegidos][value=A02]")
    page.check("input[name=elegidos][value=A02]")
    page.click("text=Guardar")
    assert page.locator("[role=status]").is_visible()
    revisar(page, nombre)


# --- HU-01-09 · Agenda de un estudiante, solo consulta (Javi) ---


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_agenda_de_un_estudiante(live_server, page, client, datos, nombre):
    """B27 · Agenda de Lucía vista por Luis, con los pasos de una tarea abiertos."""
    con_sesion(page, live_server, client, Usuario.objects.get(username="profesional"))
    page.set_viewport_size(dict(zip(("width", "height"), RESOLUCIONES[nombre], strict=True)))
    page.goto(live_server.url + reverse("usuarios:agenda_estudiante", args=["A01"]))
    revisar(page, nombre)
    if page.locator("summary").count():
        page.locator("summary").first.click()
        revisar(page, nombre)


# --- HU-01-02 · Modificar un usuario ---


def url_editar(username):
    return reverse("usuarios:editar", args=[Usuario.objects.get(username=username).pk])


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_editar_cuenta_de_estudiante_y_de_adulto(live_server, page, client, datos, nombre):
    """B23 · Editar cuenta: un estudiante (clase y avatar) y un adulto (usuario y correo)."""
    como_admin(page, live_server, client)
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + url_editar("est-a01"))
    revisar(page, nombre)
    page.goto(live_server.url + url_editar("tutor2"))
    revisar(page, nombre)


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_editar_cuenta_con_error_y_contrasena_temporal(live_server, page, client, datos, nombre):
    """B23 con el nombre vacío y con la contraseña temporal a la vista; después, B15."""
    como_admin(page, live_server, client)
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + url_editar("tutor2"))
    page.fill("#id_nombre", "")
    # «Guardar cambios» está en el pie y sale en el último paso del formulario.
    guardar = page.get_by_role("button", name="Guardar cambios")
    for _ in range(6):
        if guardar.is_visible():
            break
        page.click("[data-paginador=bloques] [data-pag='1']")
        page.wait_for_timeout(150)
    guardar.click()
    assert page.locator("[role=alert]").is_visible()
    revisar(page, nombre)

    ir_a(page, "button[form=form-restablecer]")
    page.click("button[form=form-restablecer]")
    temporal = page.locator("#temporal")
    # El foco va al aviso de la contraseña temporal, que el lector lee entero.
    assert temporal.is_visible()
    assert page.evaluate("document.activeElement.classList.contains('temporal')")
    # Se lee entera: el campo es tan ancho como la contraseña.
    assert temporal.evaluate("e => e.scrollWidth <= e.clientWidth")
    revisar(page, nombre)

    # Pedro entra con la temporal y lo primero que ve es «Cambia tu contraseña» (B15).
    clave = temporal.input_value()
    page.context.clear_cookies()
    page.goto(live_server.url + reverse("usuarios:entrar"))
    page.fill("#id_username", "tutor2")
    page.fill("#id_password", clave)
    page.click("main form button[type=submit]")
    page.wait_for_url("**/cambiar-contrasena/")
    revisar(page, nombre)
    page.click("main form button[type=submit]")
    assert page.locator("[role=alert]").is_visible()
    revisar(page, nombre)


# --- HU-01-03 · Eliminar un usuario ---


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_eliminar_con_la_ventana_de_confirmacion(live_server, page, client, datos, nombre):
    """B24 · La ventana: el foco empieza en Cancelar, Escape la cierra sin borrar y devuelve
    el foco al botón, y Eliminar borra la cuenta."""
    como_admin(page, live_server, client)
    page.set_viewport_size(tamano(nombre))
    page.goto(live_server.url + url_editar("est-a01"))
    # Con las fuentes ya cargadas, paginar.js no vuelve a repartir los bloques después.
    page.evaluate("document.fonts.ready.then(() => true)")
    boton = "a[data-confirmar=eliminar-ventana]"
    ir_a(page, boton)
    page.click(boton)
    ventana = page.locator("#eliminar-ventana")
    ventana.wait_for(state="visible")
    page.wait_for_function("document.activeElement.textContent.trim() === 'Cancelar'")
    revisar(page, nombre)

    page.keyboard.press("Escape")
    ventana.wait_for(state="hidden")
    page.wait_for_function("document.activeElement.dataset.confirmar === 'eliminar-ventana'")
    assert Usuario.objects.filter(username="est-a01").exists()

    ir_a(page, boton)
    page.click(boton)
    ventana.wait_for(state="visible")
    ventana.get_by_role("button", name="Eliminar la cuenta de Lucía Fernández").click()
    page.wait_for_url("**/usuarios/")
    assert "Cuenta eliminada: Lucía Fernández." in page.content()
    assert not Usuario.objects.filter(username="est-a01").exists()


@pytest.mark.parametrize("nombre", RESOLUCIONES)
def test_eliminar_sin_poder_y_pagina_sin_javascript(live_server, page, client, datos, nombre):
    """B24 como página (sin JavaScript) y el aviso de un tutor con estudiantes (PA4)."""
    como_admin(page, live_server, client)
    page.set_viewport_size(tamano(nombre))
    page.goto(
        live_server.url
        + reverse("usuarios:eliminar", args=[Usuario.objects.get(username="est-a02").pk])
    )
    revisar(page, nombre)
    page.goto(
        live_server.url
        + reverse("usuarios:eliminar", args=[Usuario.objects.get(username="tutor").pk])
    )
    assert "No se puede eliminar" in page.content()
    revisar(page, nombre)
    page.goto(live_server.url + url_editar("tutor"))
    ir_a(page, "#eliminar-t")
    revisar(page, nombre)
