"""HU-04-05. Marcar qué preferencias puede cambiar un estudiante (AGENDA-250).

Se adelantó en la visita al colegio (decisión 0008: `Perfil.puede_cambiar` y «Mi pantalla»).
Aquí se cierra: el temporizador son tres categorías, como en el boceto B55 (tipo, verlo o
esconderlo, y sonidos), y los avisos y la baja sobrecarga sensorial quedan solo para el tutor.

Cada PA, de punta a punta: el tutor marca en su pantalla, el alumno lo cambia en «Mi pantalla»
y se ve en su agenda. El día va fijo (nunca el de hoy).
"""

import importlib
from datetime import datetime, time, timedelta

import pytest
from django.apps import apps as django_apps
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios
from apps.perfil.forms import PerfilVisualForm
from apps.perfil.models import (
    AJUSTES_DEL_TUTOR,
    CATEGORIAS_PERFIL,
    TEMPORIZADOR_AHORA,
    Perfil,
    Tema,
    TipoTemporizador,
)
from apps.usuarios.models import Estudiante, ImagenAcceso, Usuario

pytestmark = pytest.mark.django_db

HOY = timezone.localdate()
DIA = next(HOY + timedelta(days=n) for n in range(1, 8) if (HOY + timedelta(days=n)).weekday() < 5)
MI_PANTALLA = reverse("perfil:mi_pantalla")
TEMPORIZADOR = ["tipo_temporizador", "mostrar_temporizador", "sonidos"]
SOLO_TUTOR = [
    "aviso_5_min",
    "aviso_1_min",
    "aviso_antes_de_empezar",
    "baja_sobrecarga_sensorial",
    "horario_del_dia",
]


def a_las(hora, minuto=0):
    return timezone.make_aware(datetime.combine(DIA, time(hora, minuto)))


@pytest.fixture
def lucia(datos, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 5))
    return Estudiante.objects.get(codigo_estudiante="A01")


def url_editar(codigo="A01"):
    return reverse("perfil:editar", args=[codigo])


def lo_que_envia_el_navegador(perfil, **cambios):
    """El formulario del tutor tal como lo envía el navegador: cada opción con su valor y las
    casillas, solo si están marcadas. `cambios` pisa lo que hay guardado."""
    datos = {}
    for campo in PerfilVisualForm.Meta.fields:
        # «Qué tareas ve» se enseña con lo que ve de verdad (sin «Mi semana», «Todo el día»).
        guardado = perfil.alcance_efectivo if campo == "alcance_agenda" else getattr(perfil, campo)
        valor = cambios.get(campo, guardado)
        if campo == "puede_cambiar":
            datos[campo] = list(valor)
        elif isinstance(valor, bool):
            if valor:
                datos[campo] = "on"
        else:
            datos[campo] = str(valor)
    return datos


def el_tutor_guarda(client, estudiante, **cambios):
    """El tutor abre el perfil (con lo que hay guardado ahora), cambia algo y guarda."""
    estudiante.perfil.refresh_from_db()
    client.force_login(Usuario.objects.get(username="tutor"))
    respuesta = client.post(url_editar(), lo_que_envia_el_navegador(estudiante.perfil, **cambios))
    assert respuesta.status_code == 302, respuesta.content.decode()[:500]
    client.post(reverse("usuarios:salir"))
    estudiante.perfil.refresh_from_db()
    return estudiante.perfil


def entra_por_sus_imagenes(client, codigo="A01"):
    """Como en el colegio: avatar y dos imágenes (perro y sol en los datos de prueba)."""
    ids = [ImagenAcceso.objects.get(descripcion_imagen=p).pk for p in ("perro", "sol")]
    respuesta = client.post(reverse("usuarios:entrar_estudiante", args=[codigo]), {"imagenes": ids})
    assert respuesta.status_code == 302


def cambia_en_mi_pantalla(client, categoria, campo, valor):
    return client.post(MI_PANTALLA, {"categoria": categoria, "campo": campo, "valor": valor})


def en_curso(estudiante, nombre="Regar las plantas"):
    """La tarea, empezada a las 12:05 (Regar: de 12:00 a 12:30), y su pantalla."""
    asignacion = estudiante.asignaciones.get(tarea__nombre=nombre, vigencia_hasta__isnull=True)
    servicios.empezar(estudiante, asignacion.pk)
    return reverse("agenda:detalle", args=[asignacion.pk])


# --- Las categorías ------------------------------------------------------------------------


def test_el_temporizador_son_tres_categorias_como_en_b55():
    assert "temporizador" not in CATEGORIAS_PERFIL
    assert TEMPORIZADOR_AHORA == TEMPORIZADOR
    assert [CATEGORIAS_PERFIL[c][0] for c in TEMPORIZADOR] == [
        "Tipo de temporizador",
        "Mostrar u ocultar el temporizador",
        "Sonidos",
    ]


def test_los_avisos_y_la_baja_sobrecarga_son_solo_del_tutor():
    permitibles = {campo for _, campos in CATEGORIAS_PERFIL.values() for campo in campos}
    del_tutor = {campo for _, campos in AJUSTES_DEL_TUTOR.values() for campo in campos}
    assert set(SOLO_TUTOR) == del_tutor
    assert not permitibles & del_tutor


def test_cada_categoria_tiene_su_campo_su_panel_su_tarjeta_y_su_paginador(client, lucia):
    """Para que una preferencia nueva (la posición de los botones de HU-04-06, por ejemplo)
    se añada sin rehacer nada: si falta una de las cuatro piezas, o sobra, esta prueba lo
    dice."""
    client.force_login(Usuario.objects.get(username="tutor"))
    html = client.get(url_editar()).content.decode()
    for clave, (_, campos) in {**CATEGORIAS_PERFIL, **AJUSTES_DEL_TUTOR}.items():
        for campo in campos:
            assert campo in PerfilVisualForm.Meta.fields, (clave, campo)
            assert f'name="{campo}"' in html, (clave, campo)
        # Una sola vez: al fusionar otra rama que añada la misma categoría, git puede dejar
        # los dos paneles sin avisar de ningún conflicto.
        assert html.count(f'data-abrir="{clave}"') == 1, clave
        assert html.count(f'data-panel="{clave}"') == 1, clave
        if clave != "lector":  # una sola casilla: cabe siempre
            assert f'data-paginador="opciones-{clave}"' in html, clave
        con_casilla = f'name="puede_cambiar" value="{clave}"' in html
        assert con_casilla is (clave in CATEGORIAS_PERFIL), clave


def test_las_tarjetas_del_tutor_dicen_que_es_solo_suyo(client, lucia):
    client.force_login(Usuario.objects.get(username="tutor"))
    html = client.get(url_editar()).content.decode()
    for clave in AJUSTES_DEL_TUTOR:
        tarjeta = html[html.index(f'data-abrir="{clave}"') :]
        tarjeta = tarjeta[: tarjeta.index("</button>")]
        assert "Solo el tutor" in tarjeta and "data-permiso-si hidden" in tarjeta, clave
    avisos = html[html.index('data-abrir="avisos"') :]
    assert "3 de 3 activados" in avisos[: avisos.index("</button>")]


def test_permitir_todo_no_incluye_lo_del_tutor(client, lucia):
    client.force_login(Usuario.objects.get(username="tutor"))
    datos = lo_que_envia_el_navegador(lucia.perfil)
    datos["permisos"] = "todos"
    client.post(url_editar(), datos)
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.puede_cambiar == list(CATEGORIAS_PERFIL)
    assert not set(lucia.perfil.puede_cambiar) & set(AJUSTES_DEL_TUTOR)


# --- PA1: marco que puede cambiar el tamaño de letra y puede cambiarlo ------------------------


def test_pa1_marco_el_tamano_de_letra_y_lo_cambia(client, lucia):
    assert lucia.perfil.tamano_letra == 28  # Grande, en los datos de prueba
    el_tutor_guarda(client, lucia, puede_cambiar=["tamano_letra"])

    entra_por_sus_imagenes(client)
    assert 'href="?categoria=tamano_letra"' in client.get(MI_PANTALLA).content.decode()
    respuesta = cambia_en_mi_pantalla(client, "tamano_letra", "tamano_letra", "32")
    assert respuesta.status_code == 302

    lucia.perfil.refresh_from_db()
    assert lucia.perfil.tamano_letra == 32
    html = client.get(reverse("agenda:dia")).content.decode()
    assert 'data-letra="32"' in html and "data-letra-grande" in html


# --- PA2: marco que puede cambiar el tipo de temporizador y puede cambiarlo -------------------


def test_pa2_marco_el_tipo_de_temporizador_y_lo_cambia(client, lucia):
    assert lucia.perfil.tipo_temporizador == TipoTemporizador.RADIAL
    el_tutor_guarda(client, lucia, puede_cambiar=["tipo_temporizador"])

    entra_por_sus_imagenes(client)
    html = client.get(MI_PANTALLA, {"categoria": "tipo_temporizador"}).content.decode()
    for valor in TipoTemporizador.values:
        assert f'name="valor" value="{valor}"' in html
    respuesta = cambia_en_mi_pantalla(client, "tipo_temporizador", "tipo_temporizador", "numerico")
    assert respuesta.status_code == 302

    # En su agenda: la tarea en marcha cuenta el tiempo en números.
    html = client.get(en_curso(lucia)).content.decode()
    assert 'data-tipo="numerico"' in html and "data-temporizador-reloj" in html


def test_pa2_mostrar_u_ocultar_y_sonidos_tambien_se_cambian(client, lucia):
    el_tutor_guarda(client, lucia, puede_cambiar=["mostrar_temporizador", "sonidos"])
    entra_por_sus_imagenes(client)
    for categoria, campo in [
        ("mostrar_temporizador", "temporizador_visible"),
        ("mostrar_temporizador", "puede_ocultar_temporizador"),
        ("sonidos", "sonidos_activos"),
    ]:
        assert cambia_en_mi_pantalla(client, categoria, campo, "0").status_code == 302, campo

    html = client.get(en_curso(lucia)).content.decode()
    cuerpo = html[html.index('id="temporizador-cuerpo"') :]
    assert cuerpo[: cuerpo.index(">")].endswith("hidden")  # escondido al abrir la tarea
    assert "data-ocultar-temporizador" not in html  # sin botón para enseñarlo
    assert 'data-sonido-activo="false"' in html


# --- PA3: una preferencia no marcada no la puede cambiar el estudiante ------------------------


def test_pa3_lo_no_marcado_no_sale_en_mi_pantalla(client, lucia):
    el_tutor_guarda(client, lucia, puede_cambiar=["tamano_letra", "tipo_temporizador"])
    entra_por_sus_imagenes(client)
    html = client.get(MI_PANTALLA).content.decode()
    enlaces = {c for c in CATEGORIAS_PERFIL if f'href="?categoria={c}"' in html}
    assert enlaces == {"tamano_letra", "tipo_temporizador"}
    for texto in ["Avisos", "Baja sobrecarga", "Aviso cuando", "Tema", "Sonidos"]:
        assert texto not in html.split("<main", 1)[1], texto


def test_pa3_lo_no_marcado_da_403_aunque_se_envie_a_mano(client, lucia):
    el_tutor_guarda(client, lucia, puede_cambiar=["tamano_letra"])
    entra_por_sus_imagenes(client)
    antes = Perfil.objects.filter(pk=lucia.pk).values().get()

    intentos = [
        ("tema", "tema", "oscuro"),  # categoría no marcada
        ("tipo_temporizador", "tipo_temporizador", "lineal"),
        ("tamano_letra", "tema", "oscuro"),  # un campo de otra categoría
        ("temporizador", "tipo_temporizador", "lineal"),  # la categoría antigua
        ("avisos", "aviso_5_min", "0"),  # lo del tutor
        ("baja_sobrecarga", "baja_sobrecarga_sensorial", "1"),
        ("tamano_letra", "puede_cambiar", "tema"),  # darse permiso
    ]
    for categoria, campo, valor in intentos:
        respuesta = cambia_en_mi_pantalla(client, categoria, campo, valor)
        assert respuesta.status_code == 403, (categoria, campo)
    assert client.get(MI_PANTALLA, {"categoria": "tema"}).status_code == 403
    assert Perfil.objects.filter(pk=lucia.pk).values().get() == antes


@pytest.mark.parametrize("campo", SOLO_TUTOR)
def test_pa3_lo_del_tutor_da_403_aunque_tenga_todo_permitido(client, lucia, campo):
    lucia.perfil.puede_cambiar = list(CATEGORIAS_PERFIL)
    lucia.perfil.save()
    entra_por_sus_imagenes(client)
    antes = getattr(lucia.perfil, campo)
    for categoria in CATEGORIAS_PERFIL:
        valor = "0" if isinstance(antes, bool) else "clase"
        assert cambia_en_mi_pantalla(client, categoria, campo, valor).status_code == 403
    lucia.perfil.refresh_from_db()
    assert getattr(lucia.perfil, campo) == antes


def test_pa3_una_opcion_que_no_existe_da_400(client, lucia):
    el_tutor_guarda(client, lucia, puede_cambiar=["tipo_temporizador", "sonidos"])
    entra_por_sus_imagenes(client)
    for categoria, campo, valor in [
        ("tipo_temporizador", "tipo_temporizador", "reloj_de_arena"),
        ("sonidos", "sonidos_activos", "quizas"),
    ]:
        assert cambia_en_mi_pantalla(client, categoria, campo, valor).status_code == 400
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.tipo_temporizador == TipoTemporizador.RADIAL
    assert lucia.perfil.sonidos_activos is True


def test_pa3_un_adulto_no_cambia_nada_por_mi_pantalla(client, lucia):
    for usuario in ["tutor", "familiar", "profesional", "admin"]:
        client.force_login(Usuario.objects.get(username=usuario))
        respuesta = cambia_en_mi_pantalla(client, "tema", "tema", "oscuro")
        assert respuesta.status_code in (302, 403), usuario
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.tema == Tema.CLARO


def test_pa3_otro_estudiante_no_entra_en_el_perfil_del_tutor(client, lucia):
    entra_por_sus_imagenes(client)
    respuesta = client.post(url_editar(), lo_que_envia_el_navegador(lucia.perfil, tema="oscuro"))
    assert respuesta.status_code in (302, 403)
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.tema == Tema.CLARO


# --- PA4: las no marcadas se mantienen igual cuando vuelve a entrar ---------------------------


def test_pa4_lo_no_marcado_se_mantiene_al_volver_a_entrar(client, lucia):
    el_tutor_guarda(client, lucia, puede_cambiar=["tamano_letra"], tema=Tema.OSCURO)

    # Lucía cambia lo suyo y sale; el tutor, mientras, cambia algo que ella no puede tocar.
    entra_por_sus_imagenes(client)
    assert cambia_en_mi_pantalla(client, "tamano_letra", "tamano_letra", "20").status_code == 302
    client.post(reverse("usuarios:salir"))  # reunión del 10/12: solo «Salir» cierra su sesión
    assert client.get(reverse("agenda:dia")).status_code == 302

    el_tutor_guarda(client, lucia, tipo_temporizador=TipoTemporizador.LINEAL, aviso_1_min=False)

    entra_por_sus_imagenes(client)
    html = client.get(reverse("agenda:dia")).content.decode()
    assert 'data-tema="oscuro"' in html  # lo del tutor
    assert 'data-letra="20"' in html  # lo que cambió ella
    perfil = Perfil.objects.get(pk=lucia.pk)
    assert perfil.tipo_temporizador == TipoTemporizador.LINEAL and perfil.aviso_1_min is False
    assert perfil.puede_cambiar == ["tamano_letra"]
    html = client.get(en_curso(lucia)).content.decode()
    assert 'data-tipo="lineal"' in html and 'data-aviso-1="false"' in html


# --- La migración de datos (perfil 0012) -------------------------------------------------------


MIGRACION = importlib.import_module("apps.perfil.migrations.0012_dividir_permiso_temporizador")


@pytest.mark.parametrize(
    ("antes", "despues"),
    [
        (["tema", "temporizador", "lector"], ["tema", *TEMPORIZADOR, "lector"]),
        (["temporizador"], TEMPORIZADOR),
        (["tema", "paleta"], ["tema", "paleta"]),  # sin el temporizador, igual
        ([], []),
        (["temporizador", "sonidos"], TEMPORIZADOR),  # sin repetir
    ],
)
def test_la_migracion_da_las_tres_claves_a_quien_tenia_el_temporizador(antes, despues):
    assert MIGRACION._dividir(list(antes)) == despues


@pytest.mark.parametrize(
    ("antes", "despues"),
    [
        (["tema", *TEMPORIZADOR, "lector"], ["tema", "temporizador", "lector"]),
        (["sonidos"], ["temporizador"]),
        (["tema"], ["tema"]),
    ],
)
def test_la_migracion_se_puede_deshacer(antes, despues):
    assert MIGRACION._juntar(list(antes)) == despues


@pytest.mark.django_db(transaction=True)
def test_la_migracion_cambia_los_perfiles_guardados():
    """De punta a punta: se vuelve a la 0011, se guardan perfiles con el permiso antiguo y se
    migra hacia delante y hacia atrás."""
    from django.core.management import call_command

    call_command("cargar_datos_prueba", verbosity=0)
    ejecutor = MigrationExecutor(connection)
    ejecutor.migrate([("perfil", "0011_horario_del_dia_y_aviso_previo")])
    viejos = ejecutor.loader.project_state(
        ("perfil", "0011_horario_del_dia_y_aviso_previo")
    ).apps.get_model("perfil", "Perfil")
    viejos.objects.filter(estudiante__codigo_estudiante="A01").update(
        puede_cambiar=["tema", "temporizador"]
    )
    viejos.objects.filter(estudiante__codigo_estudiante="A04").update(puede_cambiar=["paleta"])

    ejecutor = MigrationExecutor(connection)
    ejecutor.loader.build_graph()
    ejecutor.migrate([("perfil", "0012_dividir_permiso_temporizador")])
    # Solo se pide puede_cambiar: en 0012 aún no existen las columnas de migraciones posteriores.
    perfiles = django_apps.get_model("perfil", "Perfil").objects.only("puede_cambiar")
    lucia = perfiles.get(estudiante__codigo_estudiante="A01")
    assert lucia.puede_cambiar == ["tema", *TEMPORIZADOR]
    assert lucia.categorias_permitidas() == ["tema", *TEMPORIZADOR]
    assert perfiles.get(estudiante__codigo_estudiante="A04").puede_cambiar == ["paleta"]

    ejecutor = MigrationExecutor(connection)
    ejecutor.migrate([("perfil", "0011_horario_del_dia_y_aviso_previo")])
    assert perfiles.get(estudiante__codigo_estudiante="A01").puede_cambiar == [
        "tema",
        "temporizador",
    ]
    ejecutor = MigrationExecutor(connection)
    ejecutor.loader.build_graph()
    ejecutor.migrate(ejecutor.loader.graph.leaf_nodes())  # deja la base como estaba
