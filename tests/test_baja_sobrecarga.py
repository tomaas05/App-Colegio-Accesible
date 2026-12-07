"""HU-04-04. Activar el modo de baja sobrecarga sensorial (AGENDA-245).

Una prueba por cada prueba de aceptación de Jira (PA1 a PA4) y comprobación de autonomía
en «Mi pantalla» (HU-04-05).
"""

from datetime import datetime, time
from pathlib import Path

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios
from apps.horario import servicios as horario_servicios
from apps.perfil.models import (
    AJUSTES_DEL_TUTOR,
    CATEGORIAS_PERFIL,
    AlcanceAgenda,
    MaxTarjetas,
    Paleta,
    TamanoBotones,
    TamanoLetra,
    Tema,
    TipoLetra,
)
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db


def a_las(hora, minuto=0, segundo=0):
    return timezone.make_aware(datetime.combine(timezone.localdate(), time(hora, minuto, segundo)))


def url_editar(codigo="A01"):
    return reverse("perfil:editar", args=[codigo])


def datos_form(**cambios):
    base = {
        "tema": Tema.CLARO,
        "paleta": Paleta.ESTANDAR,
        "tipo_letra": TipoLetra.NUNITO,
        "tamano_letra": TamanoLetra.MEDIANA,
        "tamano_botones": TamanoBotones.NORMAL,
        "alcance_agenda": AlcanceAgenda.DIA,
        "max_tarjetas": MaxTarjetas.CUATRO,
        "sonidos_activos": True,
        "baja_sobrecarga_sensorial": False,
        "usa_lector_pantalla": False,
    }
    base.update(cambios)
    return base


# --- PA1: con el modo activado, el estudiante ve una tarea por pantalla ---


def test_pa1_con_baja_sobrecarga_ve_una_tarea_por_pantalla(client, datos, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))
    monkeypatch.setattr(horario_servicios, "ahora", lambda: a_las(10, 35))

    tutor = Usuario.objects.get(username="tutor")
    client.force_login(tutor)
    respuesta = client.post(
        url_editar("A01"),
        datos_form(max_tarjetas=MaxTarjetas.CUATRO, baja_sobrecarga_sensorial=True),
    )
    assert respuesta.status_code == 302

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    assert lucia.perfil.baja_sobrecarga_sensorial is True
    assert lucia.perfil.max_tarjetas_efectivo == 1
    # El valor original de max_tarjetas se conserva en base de datos para cuando se apague (PA3).
    assert lucia.perfil.max_tarjetas == 4

    agenda = servicios.agenda_del_dia(lucia, a_las(10, 35))
    assert len(agenda.visibles) == 1
    assert agenda.visibles[0].tarea.nombre == "Lavarse las manos"
    # Tampoco muestra el aviso inferior de siguiente tarea en la misma pantalla (11:55 → 12:00).
    assert servicios.agenda_del_dia(lucia, a_las(11, 55)).aviso is None

    client.force_login(lucia.usuario)
    html_agenda = client.get(reverse("agenda:dia")).content.decode()
    assert 'data-max="1"' in html_agenda
    assert "data-baja-sobrecarga" in html_agenda

    # En modo «actual y siguiente» también muestra como mucho una tarjeta por pantalla.
    lucia.perfil.alcance_agenda = AlcanceAgenda.ACTUAL_SIGUIENTE
    lucia.perfil.save(update_fields=["alcance_agenda"])
    agenda_sig = servicios.agenda_del_dia(lucia, a_las(10, 35))
    assert len(agenda_sig.visibles) == 1
    assert 'data-max="1"' in client.get(reverse("agenda:dia")).content.decode()


# --- PA2: no hay sonidos ni animaciones ---


def test_pa2_con_baja_sobrecarga_no_hay_sonidos_ni_animaciones(client, datos, monkeypatch):
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    perfil = lucia.perfil
    perfil.sonidos_activos = True
    perfil.aviso_antes_de_empezar = True
    perfil.baja_sobrecarga_sensorial = True
    perfil.save()

    client.force_login(lucia.usuario)

    # 1. Sin sonido en el aviso previo de 5 minutos antes de «Regar las plantas» (12:00).
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(11, 56))
    aviso_previo = client.get(reverse("agenda:aviso_previo"))
    assert aviso_previo.status_code == 200
    assert "data-aviso-previo-audio" not in aviso_previo.content.decode()

    # 2. Sin sonido en los avisos de poco tiempo del temporizador (12:25 → quedan 5 min).
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 25))
    servicios.empezar(lucia, regar.pk, a_las(12, 5))
    html_tarea = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()
    assert "data-baja-sobrecarga" in html_tarea
    assert 'data-sonido-activo="false"' in html_tarea
    assert "data-temporizador-audio" not in html_tarea

    # 3. Sin animaciones ni transiciones en CSS cuando <html> lleva data-baja-sobrecarga.
    base_css = Path("static/css/base.css").read_text(encoding="utf-8")
    agenda_css = Path("static/css/agenda.css").read_text(encoding="utf-8")
    assert "[data-baja-sobrecarga] *" in base_css
    assert "animation: none !important;" in base_css
    assert "transition: none !important;" in base_css
    assert "html:not([data-baja-sobrecarga]) .bravo__dibujo" in agenda_css


# --- PA3: al desactivar el modo, vuelve la pantalla normal ---


def test_pa3_al_desactivar_el_modo_vuelve_la_pantalla_normal(client, datos, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(12, 25))

    tutor = Usuario.objects.get(username="tutor")
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar.pk, a_las(12, 5))

    # Primero el tutor activa el modo conservando max_tarjetas=4 y sonidos_activos=True.
    client.force_login(tutor)
    client.post(
        url_editar("A01"),
        datos_form(
            max_tarjetas=MaxTarjetas.CUATRO,
            sonidos_activos=True,
            baja_sobrecarga_sensorial=True,
        ),
    )

    # Después lo desactiva: vuelven las 4 tarjetas, los sonidos y se quita data-baja-sobrecarga.
    client.post(
        url_editar("A01"),
        datos_form(
            max_tarjetas=MaxTarjetas.CUATRO,
            sonidos_activos=True,
            baja_sobrecarga_sensorial=False,
        ),
    )

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    assert lucia.perfil.baja_sobrecarga_sensorial is False
    assert lucia.perfil.max_tarjetas_efectivo == 4

    agenda = servicios.agenda_del_dia(lucia, a_las(10, 35))
    assert len(agenda.visibles) == 4

    client.force_login(lucia.usuario)
    html_agenda = client.get(reverse("agenda:dia")).content.decode()
    assert 'data-max="4"' in html_agenda
    assert "data-baja-sobrecarga" not in html_agenda

    html_tarea = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()
    assert 'data-sonido-activo="true"' in html_tarea
    assert "data-temporizador-audio" in html_tarea


# --- PA4: el modo afecta solo a ese estudiante ---


def test_pa4_el_modo_afecta_solo_a_ese_estudiante(client, datos, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))

    client.force_login(Usuario.objects.get(username="tutor"))
    client.post(url_editar("A01"), datos_form(baja_sobrecarga_sensorial=True))

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    hugo = Estudiante.objects.get(codigo_estudiante="A04")

    assert lucia.perfil.baja_sobrecarga_sensorial is True
    assert hugo.perfil.baja_sobrecarga_sensorial is False
    assert hugo.perfil.max_tarjetas_efectivo == 3

    client.force_login(lucia.usuario)
    html_lucia = client.get(reverse("agenda:dia")).content.decode()
    assert 'data-max="1"' in html_lucia
    assert "data-baja-sobrecarga" in html_lucia

    client.force_login(hugo.usuario)
    html_hugo = client.get(reverse("agenda:dia")).content.decode()
    assert 'data-max="3"' in html_hugo
    assert "data-baja-sobrecarga" not in html_hugo


# --- Su propia tarjeta en el perfil, y solo la cambia el tutor (HU-04-05) ---


def test_baja_sobrecarga_tiene_tarjeta_propia_y_solo_la_cambia_el_tutor(client, datos):
    assert "baja_sobrecarga" not in CATEGORIAS_PERFIL
    assert AJUSTES_DEL_TUTOR["baja_sobrecarga"][1] == ["baja_sobrecarga_sensorial"]

    client.force_login(Usuario.objects.get(username="tutor"))
    html_tutor = client.get(url_editar("A01")).content.decode()
    assert 'data-abrir="baja_sobrecarga"' in html_tutor
    assert 'data-panel="baja_sobrecarga"' in html_tutor
    assert 'name="puede_cambiar" value="baja_sobrecarga"' not in html_tutor

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    lucia.perfil.puede_cambiar = ["baja_sobrecarga", "tema"]
    lucia.perfil.save(update_fields=["puede_cambiar"])

    client.force_login(lucia.usuario)
    mi_pantalla = reverse("perfil:mi_pantalla")
    assert "?categoria=baja_sobrecarga" not in client.get(mi_pantalla).content.decode()

    respuesta = client.post(
        mi_pantalla,
        {
            "categoria": "baja_sobrecarga",
            "campo": "baja_sobrecarga_sensorial",
            "valor": "1",
        },
    )
    assert respuesta.status_code == 403
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.baja_sobrecarga_sensorial is False
