"""Reunión del 10/12 · Las pantallas nuevas en el navegador: axe, sin desplazamiento y encuadre
en los 6 tamaños (decisiones 0005 y 0007). Las del estudiante, también con el peor perfil."""

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.tareas.models import PermisoOcio
from apps.usuarios.models import Clase, Estudiante, Usuario

from . import ayudas

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]

TAMANOS = pytest.mark.parametrize("tamano", ayudas.RESOLUCIONES)


def entrar(page, live_server, client, usuario):
    ayudas.con_sesion(page, live_server, client, Usuario.objects.get(username=usuario))


def abrir(page, live_server, ruta, tamano):
    ancho, alto = ayudas.RESOLUCIONES[tamano]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(live_server.url + ruta)


def revisar_todas_las_partes(page, lista, letra=False):
    """Revisa cada página de una lista paginada, pasando con «Siguiente»."""
    siguiente = page.locator(f"[data-paginador='{lista}'] [data-pag='1']")
    fallos = []
    for n in range(40):
        ayudas.sin_errores_axe(page)
        fallos += [f"parte {n + 1}: {p}" for p in ayudas.problemas_de_encuadre(page, letra)]
        if not siguiente.is_visible() or siguiente.is_disabled():
            break
        siguiente.click()
    assert not fallos, "\n".join(fallos)


# --- Clases (administrador) ---------------------------------------------------------


@TAMANOS
def test_lista_de_clases(live_server, page, client, datos, tamano):
    entrar(page, live_server, client, "admin")
    abrir(page, live_server, reverse("usuarios:lista_clases"), tamano)
    ayudas.revisar(page)


@TAMANOS
@pytest.mark.parametrize("cual", ["nueva", "con-estudiantes", "vacia"])
def test_formulario_de_clase(live_server, page, client, datos, tamano, cual):
    entrar(page, live_server, client, "admin")
    if cual == "nueva":
        ruta = reverse("usuarios:crear_clase")
    elif cual == "vacia":
        vacia = Clase.objects.create(nombre="PTVAL 3", curso_escolar="2026-2027")
        ruta = reverse("usuarios:editar_clase", args=[vacia.pk])
    else:
        ruta = reverse("usuarios:editar_clase", args=[Clase.objects.get(nombre="PTVAL 1").pk])
    abrir(page, live_server, ruta, tamano)
    revisar_todas_las_partes(page, "bloques")


@TAMANOS
def test_eliminar_clase(live_server, page, client, datos, tamano):
    entrar(page, live_server, client, "admin")
    vacia = Clase.objects.create(nombre="PTVAL 3", curso_escolar="2026-2027")
    abrir(page, live_server, reverse("usuarios:eliminar_clase", args=[vacia.pk]), tamano)
    ayudas.revisar(page)


# --- Editar cuenta: tutor y familiar ------------------------------------------------


@TAMANOS
def test_editar_cuenta_con_tutor_y_familiar(live_server, page, client, datos, tamano):
    entrar(page, live_server, client, "admin")
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    ruta = reverse("usuarios:editar", args=[lucia.usuario_id])
    abrir(page, live_server, ruta + "?parte=vinculos", tamano)
    for campo in ("#id_tutor", "#id_familiar"):
        ayudas.ir_a(page, campo)
        ayudas.revisar(page)


# --- Asignar: lo que ya tiene -------------------------------------------------------


@TAMANOS
def test_asignar_ensena_lo_que_ya_tiene(live_server, page, client, datos, tamano):
    entrar(page, live_server, client, "tutor")
    abrir(page, live_server, reverse("tareas:asignar_tarea"), tamano)
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    casilla = f"input[name='estudiantes'][value='{lucia.pk}']"
    ayudas.ir_a(page, casilla)
    page.locator(casilla).check()
    for dia in range(1, 6):
        ayudas.ir_a(page, f"input[name='dias_semana'][value='{dia}']")
        page.locator(f"input[name='dias_semana'][value='{dia}']").check()
    ayudas.ir_a(page, "input[name='hora_inicio']")
    page.locator("input[name='hora_inicio']").fill("09:05")
    page.locator("input[name='hora_fin']").fill("09:10")
    page.locator("input[name='hora_fin']").blur()
    page.locator(".ya-tiene__aviso").wait_for()
    ayudas.revisar(page)
    # Todas las tareas que ya tiene se alcanzan, y ninguna se corta por abajo.
    assert page.locator(".ya-tiene__caja.sin-encaje").count() == 0
    revisar_todas_las_partes(page, "ya-tiene-lista")
    # Al girar la tableta o cambiar la ventana se vuelve a repartir sin desplazarse.
    for ancho, alto in ((1024, 768), (360, 640)):
        page.set_viewport_size({"width": ancho, "height": alto})
        page.wait_for_timeout(300)
        ayudas.revisar(page)


# --- Ocio del estudiante ------------------------------------------------------------


@TAMANOS
@pytest.mark.parametrize("codigo", ["A04", ayudas.PEOR_PERFIL])
def test_crear_tarea_de_ocio(live_server, page, client, datos, tamano, codigo):
    estudiante = Estudiante.objects.select_related("usuario").get(codigo_estudiante=codigo)
    PermisoOcio.objects.update_or_create(estudiante=estudiante, defaults={"permitido": True})
    ayudas.con_sesion(page, live_server, client, estudiante.usuario)
    abrir(page, live_server, reverse("tareas:crear_tarea_ocio"), tamano)
    assert page.locator(f"input[name='fecha'][value='{timezone.localdate()}']").count() == 1
    revisar_todas_las_partes(page, "bloques", codigo == ayudas.PEOR_PERFIL)
