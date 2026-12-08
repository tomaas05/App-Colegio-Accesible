"""HU-04-06. Cambiar la posición de botones y menús. Dueño: Tomás.

Una o más pruebas por cada prueba de aceptación de Jira:

1. Muevo un botón a otra posición y el estudiante lo ve allí.
2. El cambio solo afecta a ese estudiante.
3. Vuelvo a la disposición por defecto.
4. La posición se mantiene cuando el estudiante vuelve a entrar.

Se ofrece «arriba» o «abajo» (lo más sencillo para los alumnos); «izquierda» y «derecha», que
ya estaban en el modelo, cuentan como arriba y abajo. La zona de botones de cada pantalla va
antes o después del contenido en el HTML ({% zona_botones %}), no recolocada con CSS: así lo
que se ve y lo que recorre el pulsador van en el mismo orden. Con «abajo», el HTML es el de
siempre. Para pasar las pruebas de navegador con los botones arriba:
DESPEGA_POSICION_BOTONES=arriba pytest -m e2e.
"""

import pathlib
import re

import pytest
from django.template import Context, Template
from django.urls import reverse

from apps.agenda import servicios
from apps.perfil.forms import PerfilVisualForm
from apps.perfil.models import CATEGORIAS_PERFIL, POSICIONES_OFRECIDAS, Perfil, PosicionBotones
from apps.usuarios.models import Estudiante

from .test_permisos_preferencias import (
    MI_PANTALLA,
    a_las,
    cambia_en_mi_pantalla,
    el_tutor_guarda,
    en_curso,
    entra_por_sus_imagenes,
    lucia,  # noqa: F401  (fixture)
)

pytestmark = pytest.mark.django_db

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def html(respuesta):
    return respuesta.content.decode()


def orden(pagina, *trozos):
    """Las posiciones de cada trozo en la página (falla si alguno no está)."""
    posiciones = []
    for trozo in trozos:
        assert trozo in pagina, trozo
        posiciones.append(pagina.index(trozo))
    return posiciones


def mochila_en_curso(estudiante, monkeypatch):
    """«Preparar la mochila» (4 pasos, de 9:00 a 9:15), empezada a las 9:05: su pantalla."""
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(9, 5))
    return en_curso(estudiante, "Preparar la mochila")


def botones_antes_que_los_pasos(pagina):
    """En la tarea en curso: ¿la zona de Terminar / No puedo va antes que los pasos?"""
    zona, pasos = orden(pagina, 'class="zona-botones"', 'class="pasos-zona"')
    return zona < pasos


# --- La etiqueta {% zona_botones %} --------------------------------------------------------

PLANTILLA = Template(
    "{% load botones %}{% zona_botones %}[contenido]{% botones %}[botones]{% endzona_botones %}"
)


@pytest.mark.parametrize(
    ("posicion", "esperado"),
    [
        (PosicionBotones.ABAJO, "[contenido][botones]"),
        (PosicionBotones.ARRIBA, "[botones][contenido]"),
        (PosicionBotones.IZQUIERDA, "[botones][contenido]"),  # cuenta como arriba
        (PosicionBotones.DERECHA, "[contenido][botones]"),  # cuenta como abajo
    ],
)
def test_la_etiqueta_pone_los_botones_antes_o_despues(posicion, esperado):
    perfil = Perfil(posicion_botones=posicion)
    assert PLANTILLA.render(Context({"perfil_activo": perfil})) == esperado


def test_sin_estudiante_los_botones_van_abajo():
    """Un adulto (sin perfil_activo) ve el HTML de siempre."""
    assert PLANTILLA.render(Context({})) == "[contenido][botones]"


def test_todas_las_pantallas_del_alumno_con_botones_marcan_su_zona():
    """Cada pantalla del estudiante con botones de acción los marca, para que se muevan."""
    plantillas = [
        "apps/agenda/templates/agenda/tarea.html",
        "apps/agenda/templates/agenda/_confirmar.html",
        "apps/agenda/templates/agenda/confirmar.html",
        "apps/agenda/templates/agenda/dia.html",
        "apps/agenda/templates/agenda/plan_b.html",
        "apps/agenda/templates/agenda/bravo.html",
        "apps/agenda/templates/agenda/aviso_cambio.html",
        "apps/agenda/templates/agenda/_aviso_cambio.html",
        "apps/centro/templates/centro/comedor_hoy.html",
        "apps/centro/templates/centro/comedor_clase.html",
        "apps/centro/templates/centro/menu_hoy.html",
        "apps/centro/templates/centro/menu_clase.html",
        "apps/horario/templates/horario/inicio.html",
        "apps/horario/templates/horario/mi_horario.html",
        "apps/horario/templates/horario/actividad.html",
        "apps/horario/templates/horario/_quitar.html",
        "apps/seguimiento/templates/seguimiento/como_me_siento.html",
        # HU-03-09 (Úrsula): las pantallas de ocio del alumno.
        "apps/tareas/templates/tareas/mis_tareas_ocio.html",
        "apps/tareas/templates/tareas/crear_tarea_ocio.html",
        "apps/tareas/templates/tareas/confirmar_eliminar_ocio.html",
    ]
    for ruta in plantillas:
        texto = (RAIZ / ruta).read_text()
        assert "{% zona_botones %}" in texto and "{% endzona_botones %}" in texto, ruta


def test_las_inclusiones_con_only_reciben_el_perfil():
    """Un {% include … only %} no ve perfil_activo: hay que pasárselo."""
    for ruta in (
        "apps/horario/templates/horario/actividad.html",
        "apps/horario/templates/horario/quitar.html",
    ):
        texto = (RAIZ / ruta).read_text()
        for inclusion in re.findall(r'\{% include "horario/_quitar.html"[^%]*%\}', texto):
            assert "perfil_activo=perfil_activo" in inclusion, ruta


# --- En el perfil ---------------------------------------------------------------------------


def test_es_una_categoria_que_se_puede_permitir():
    assert CATEGORIAS_PERFIL["posicion_botones"] == (
        "Posición de los botones",
        ["posicion_botones"],
    )


def test_al_tutor_solo_se_le_ofrece_arriba_o_abajo(client, lucia):  # noqa: F811
    assert [
        v for v, _ in PerfilVisualForm(instance=lucia.perfil).fields["posicion_botones"].choices
    ] == [
        "abajo",
        "arriba",
    ]
    assert [v for v, _ in POSICIONES_OFRECIDAS] == ["abajo", "arriba"]
    client.force_login(lucia.tutor)
    pagina = html(client.get(reverse("perfil:editar", args=["A01"])))
    assert 'data-abrir="posicion_botones"' in pagina
    assert 'name="posicion_botones" value="arriba"' in pagina
    assert 'name="posicion_botones" value="izquierda"' not in pagina
    assert "muestra-posicion" in pagina


def test_izquierda_y_derecha_se_ven_como_arriba_y_abajo(client, lucia):  # noqa: F811
    lucia.perfil.posicion_botones = PosicionBotones.IZQUIERDA
    lucia.perfil.save()
    assert lucia.perfil.posicion_efectiva == "arriba"
    form = PerfilVisualForm(instance=lucia.perfil)
    assert form.initial["posicion_botones"] == "arriba"
    lucia.perfil.posicion_botones = PosicionBotones.DERECHA
    assert lucia.perfil.posicion_efectiva == "abajo"


def test_guardar_otra_cosa_no_cambia_la_posicion(client, lucia):  # noqa: F811
    lucia.perfil.posicion_botones = PosicionBotones.ARRIBA
    lucia.perfil.save()
    perfil = el_tutor_guarda(client, lucia, tamano_letra=28)
    assert perfil.posicion_botones == "arriba"


# --- PA1. Muevo un botón a otra posición y el estudiante lo ve allí ------------------------


def test_pa1_por_defecto_los_botones_van_abajo(client, lucia, monkeypatch):  # noqa: F811
    assert lucia.perfil.posicion_botones == "abajo"
    entra_por_sus_imagenes(client)
    pagina = html(client.get(mochila_en_curso(lucia, monkeypatch)))
    assert 'data-posicion-botones="abajo"' in pagina
    assert not botones_antes_que_los_pasos(pagina)


def test_pa1_el_tutor_los_pone_arriba_y_el_estudiante_los_ve_arriba(client, lucia, monkeypatch):  # noqa: F811
    el_tutor_guarda(client, lucia, posicion_botones="arriba")
    entra_por_sus_imagenes(client)
    pagina = html(client.get(mochila_en_curso(lucia, monkeypatch)))
    assert 'data-posicion-botones="arriba"' in pagina
    assert botones_antes_que_los_pasos(pagina)
    # También el paso entre «Qué es» y «Hacerla», y el pie de «Tareas de hoy».
    paginador, partes = orden(pagina, 'data-paginador="partes"', 'id="partes"')
    assert paginador < partes
    dia = html(client.get(reverse("agenda:dia")))
    pie, lista = orden(dia, 'class="pie pie--agenda"', 'class="con-flechas"')
    assert pie < lista


def test_pa1_el_estudiante_con_permiso_lo_cambia_en_mi_pantalla(client, lucia, monkeypatch):  # noqa: F811
    lucia.perfil.puede_cambiar = ["posicion_botones"]
    lucia.perfil.save()
    entra_por_sus_imagenes(client)
    pagina = html(client.get(MI_PANTALLA + "?categoria=posicion_botones"))
    assert "Arriba" in pagina and "Abajo" in pagina and "Izquierda" not in pagina
    assert (
        cambia_en_mi_pantalla(client, "posicion_botones", "posicion_botones", "arriba").status_code
        == 302
    )
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.posicion_botones == "arriba"
    assert botones_antes_que_los_pasos(html(client.get(mochila_en_curso(lucia, monkeypatch))))


def test_pa1_sin_permiso_el_estudiante_no_la_cambia(client, lucia):  # noqa: F811
    lucia.perfil.puede_cambiar = ["tamano_letra"]
    lucia.perfil.save()
    entra_por_sus_imagenes(client)
    respuesta = cambia_en_mi_pantalla(client, "posicion_botones", "posicion_botones", "arriba")
    assert respuesta.status_code == 403
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.posicion_botones == "abajo"


def test_pa1_en_mi_pantalla_no_se_puede_mandar_izquierda(client, lucia):  # noqa: F811
    lucia.perfil.puede_cambiar = ["posicion_botones"]
    lucia.perfil.save()
    entra_por_sus_imagenes(client)
    respuesta = cambia_en_mi_pantalla(client, "posicion_botones", "posicion_botones", "izquierda")
    assert respuesta.status_code == 400


# --- PA2. El cambio solo afecta a ese estudiante -------------------------------------------


def test_pa2_solo_cambia_para_ese_estudiante(client, lucia):  # noqa: F811
    el_tutor_guarda(client, lucia, posicion_botones="arriba")
    mateo = Estudiante.objects.get(codigo_estudiante="A02")
    assert mateo.perfil.posicion_botones == "abajo"
    client.force_login(mateo.usuario)
    assert 'data-posicion-botones="abajo"' in html(client.get(reverse("agenda:dia")))


def test_pa2_un_adulto_ve_sus_pantallas_como_siempre(client, lucia):  # noqa: F811
    el_tutor_guarda(client, lucia, posicion_botones="arriba")
    client.force_login(lucia.tutor)
    assert "data-posicion-botones" not in html(client.get(reverse("usuarios:panel")))


# --- PA3. Vuelvo a la disposición por defecto ----------------------------------------------


def test_pa3_vuelvo_a_abajo_y_todo_queda_como_antes(client, lucia, monkeypatch):  # noqa: F811
    entra_por_sus_imagenes(client)
    url = mochila_en_curso(lucia, monkeypatch)
    client.get(url)
    antes = html(client.get(url))
    client.post(reverse("usuarios:salir"))
    el_tutor_guarda(client, lucia, posicion_botones="arriba")
    perfil = el_tutor_guarda(client, lucia, posicion_botones="abajo")
    assert perfil.posicion_botones == "abajo"
    entra_por_sus_imagenes(client)
    client.get(url)  # se lleva el «Guardado» del tutor, que se queda en la cookie de mensajes
    despues = html(client.get(url))
    assert not botones_antes_que_los_pasos(despues)
    # Con «abajo», el HTML de la tarea es el de antes (sin contar el token CSRF).
    quita_token = re.compile(r"[A-Za-z0-9]{64}")  # el token CSRF cambia en cada sesión
    assert quita_token.sub("", antes) == quita_token.sub("", despues)


# --- PA4. La posición se mantiene cuando el estudiante vuelve a entrar ---------------------


def test_pa4_se_mantiene_al_volver_a_entrar(client, lucia):  # noqa: F811
    el_tutor_guarda(client, lucia, posicion_botones="arriba")
    entra_por_sus_imagenes(client)
    client.post(reverse("usuarios:salir"))
    entra_por_sus_imagenes(client)
    assert 'data-posicion-botones="arriba"' in html(client.get(reverse("agenda:dia")))
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.posicion_botones == "arriba"
