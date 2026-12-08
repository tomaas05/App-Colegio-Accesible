"""HU-07-06. Elegir el tipo de temporizador y de aviso (AGENDA-107).

Una prueba por cada prueba de aceptación de Jira (PA1 a PA4), aviso previo de 5 minutos,
baja sobrecarga / lector de pantalla y «Mi pantalla» (HU-04-05).
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios
from apps.perfil.forms import PerfilVisualForm
from apps.perfil.models import (
    CATEGORIAS_PERFIL,
    TipoAvisoTiempo,
    TipoTemporizador,
)
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db

HOY = timezone.localdate()
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)


def a_las(hora, minuto=0, segundo=0):
    return timezone.make_aware(datetime.combine(DIA, time(hora, minuto, segundo)))


def url_editar(codigo="A01"):
    return reverse("perfil:editar", args=[codigo])


def datos_form(perfil, **cambios):
    """El formulario del tutor tal como lo envía el navegador."""
    datos = {}
    for campo in PerfilVisualForm.Meta.fields:
        if campo == "alcance_agenda":
            guardado = perfil.alcance_efectivo
        elif campo == "posicion_botones":
            guardado = perfil.posicion_efectiva
        else:
            guardado = getattr(perfil, campo)
        valor = cambios.get(campo, guardado)
        if campo == "puede_cambiar":
            datos[campo] = list(valor)
        elif isinstance(valor, bool):
            if valor:
                datos[campo] = "on"
        else:
            datos[campo] = str(valor)
    return datos


# --- PA1: elijo un tipo de temporizador para un estudiante y se aplica a sus tareas ---


@pytest.mark.parametrize(
    "tipo, marca_esperada",
    [
        (TipoTemporizador.LINEAL, "data-temporizador-relleno"),
        (TipoTemporizador.RADIAL, "temporizador-radial-svg"),
        (TipoTemporizador.NUMERICO, "temporizador-numerico"),
    ],
)
def test_pa1_elijo_tipo_temporizador_y_se_aplica_a_sus_tareas(
    client, datos, monkeypatch, tipo, marca_esperada
):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 10))
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    client.force_login(Usuario.objects.get(username="tutor"))
    respuesta = client.post(url_editar("A01"), datos_form(lucia.perfil, tipo_temporizador=tipo))
    assert respuesta.status_code == 302

    lucia.perfil.refresh_from_db()
    assert lucia.perfil.tipo_temporizador == tipo

    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar.pk, a_las(12, 5))

    client.force_login(lucia.usuario)
    html = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()
    assert f'data-tipo="{tipo}"' in html
    assert marca_esperada in html


# --- PA2: elijo un tipo de aviso para ese estudiante y se aplica ---


@pytest.mark.parametrize(
    "tipo_aviso, sonido_esperado, voz_esperada",
    [
        (TipoAvisoTiempo.VISUAL_SONIDO, True, False),
        (TipoAvisoTiempo.VISUAL, False, False),
        (TipoAvisoTiempo.VISUAL_VOZ, False, True),
    ],
)
def test_pa2_elijo_tipo_aviso_y_se_aplica_en_tarea_y_aviso_previo(
    client, datos, monkeypatch, tipo_aviso, sonido_esperado, voz_esperada
):
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    client.force_login(Usuario.objects.get(username="tutor"))
    respuesta = client.post(url_editar("A01"), datos_form(lucia.perfil, tipo_aviso=tipo_aviso))
    assert respuesta.status_code == 302

    lucia.perfil.refresh_from_db()
    assert lucia.perfil.tipo_aviso == tipo_aviso

    client.force_login(lucia.usuario)

    # 1. Aviso previo 5 min antes de «Regar las plantas» (11:56 → empieza a las 12:00).
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(11, 56))
    html_previo = client.get(reverse("agenda:aviso_previo")).content.decode()
    assert f'data-tipo-aviso="{tipo_aviso}"' in html_previo
    assert ("data-aviso-previo-audio" in html_previo) is sonido_esperado
    assert ('data-voz-aviso="En 4 minutos: Regar las plantas"' in html_previo) is voz_esperada

    # 2. Aviso de poco tiempo dentro de la tarea en marcha (12:25 → quedan 5 min).
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 25))
    servicios.empezar(lucia, regar.pk, a_las(12, 5))
    html_tarea = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()

    assert f'data-tipo-aviso="{tipo_aviso}"' in html_tarea
    assert f'data-sonido-activo="{str(sonido_esperado).lower()}"' in html_tarea
    assert f'data-voz-aviso="{str(voz_esperada).lower()}"' in html_tarea
    assert ("data-temporizador-audio" in html_tarea) is sonido_esperado


def test_pa2_visual_voz_respeta_baja_sobrecarga_y_lector_de_pantalla(client, datos, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 25))
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar.pk, a_las(12, 5))

    lucia.perfil.tipo_aviso = TipoAvisoTiempo.VISUAL_VOZ
    lucia.perfil.baja_sobrecarga_sensorial = True
    lucia.perfil.save()
    client.force_login(lucia.usuario)
    html_sobrecarga = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()
    assert 'data-voz-aviso="false"' in html_sobrecarga

    lucia.perfil.baja_sobrecarga_sensorial = False
    lucia.perfil.usa_lector_pantalla = True
    lucia.perfil.save()
    html_lector = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()
    assert 'data-voz-aviso="false"' in html_lector


# --- PA3: un estudiante sin elección usa el tipo por defecto ---


def test_pa3_estudiante_sin_eleccion_usa_el_tipo_por_defecto(client, datos, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 25))
    # Hugo (A04) tiene el perfil recién creado con todos los valores por defecto.
    hugo = Estudiante.objects.get(codigo_estudiante="A04")
    assert hugo.perfil.tipo_temporizador == TipoTemporizador.LINEAL
    assert hugo.perfil.tipo_aviso == TipoAvisoTiempo.VISUAL_SONIDO

    regar = hugo.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(hugo, regar.pk, a_las(12, 5))

    client.force_login(hugo.usuario)
    html = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()
    assert 'data-tipo="lineal"' in html
    assert 'data-tipo-aviso="visual_sonido"' in html
    assert 'data-sonido-activo="true"' in html


# --- PA4: el cambio afecta solo a ese estudiante ---


def test_pa4_el_cambio_afecta_solo_a_ese_estudiante(client, datos, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 25))
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    client.force_login(Usuario.objects.get(username="tutor"))
    client.post(
        url_editar("A01"),
        datos_form(
            lucia.perfil,
            tipo_temporizador=TipoTemporizador.RADIAL,
            tipo_aviso=TipoAvisoTiempo.VISUAL,
        ),
    )

    lucia.perfil.refresh_from_db()
    hugo = Estudiante.objects.get(codigo_estudiante="A04")

    assert lucia.perfil.tipo_temporizador == TipoTemporizador.RADIAL
    assert lucia.perfil.tipo_aviso == TipoAvisoTiempo.VISUAL
    assert hugo.perfil.tipo_temporizador == TipoTemporizador.LINEAL
    assert hugo.perfil.tipo_aviso == TipoAvisoTiempo.VISUAL_SONIDO

    regar_lucia = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    regar_hugo = hugo.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar_lucia.pk, a_las(12, 5))
    servicios.empezar(hugo, regar_hugo.pk, a_las(12, 5))

    client.force_login(lucia.usuario)
    html_lucia = client.get(reverse("agenda:detalle", args=[regar_lucia.pk])).content.decode()
    assert 'data-tipo="radial"' in html_lucia
    assert 'data-tipo-aviso="visual"' in html_lucia
    assert 'data-sonido-activo="false"' in html_lucia

    client.force_login(hugo.usuario)
    html_hugo = client.get(reverse("agenda:detalle", args=[regar_hugo.pk])).content.decode()
    assert 'data-tipo="lineal"' in html_hugo
    assert 'data-tipo-aviso="visual_sonido"' in html_hugo
    assert 'data-sonido-activo="true"' in html_hugo


# --- Integración con «Mi pantalla» (HU-04-05) ---


def test_mi_pantalla_permite_elegir_tipo_de_aviso_si_el_tutor_lo_autoriza(client, datos):
    assert CATEGORIAS_PERFIL["tipo_aviso"] == ("Tipo de aviso", ["tipo_aviso"])
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    lucia.perfil.puede_cambiar = ["tipo_aviso"]
    lucia.perfil.save(update_fields=["puede_cambiar"])

    client.force_login(lucia.usuario)
    mi_pantalla = reverse("perfil:mi_pantalla")
    html = client.get(mi_pantalla, {"categoria": "tipo_aviso"}).content.decode()
    assert "Tipo de aviso" in html
    assert "Solo visual" in html and "Visual y voz" in html

    respuesta = client.post(
        mi_pantalla,
        {"categoria": "tipo_aviso", "campo": "tipo_aviso", "valor": "visual_voz"},
    )
    assert respuesta.status_code == 302
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.tipo_aviso == TipoAvisoTiempo.VISUAL_VOZ

    # Sin permiso en puede_cambiar, el estudiante no puede modificarlo.
    lucia.perfil.puede_cambiar = []
    lucia.perfil.save(update_fields=["puede_cambiar"])
    bloqueado = client.post(
        mi_pantalla,
        {"categoria": "tipo_aviso", "campo": "tipo_aviso", "valor": "visual"},
    )
    assert bloqueado.status_code == 403
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.tipo_aviso == TipoAvisoTiempo.VISUAL_VOZ
