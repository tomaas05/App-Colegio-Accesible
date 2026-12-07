"""HU-04-03. Oír el nombre de un botón o de una tarea (AGENDA-240).

Pruebas sin navegador de marcado, estructura del motor de voz y pruebas de aceptación (PA1 a PA4).
Las pruebas en navegador real están en tests/e2e/test_escuchar_elementos.py.
"""

from datetime import datetime, time
from pathlib import Path

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios
from apps.horario import servicios as horario_servicios
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db


def a_las(hora, minuto=0):
    return timezone.make_aware(datetime.combine(timezone.localdate(), time(hora, minuto)))


# --- PA1 y PA2: el estudiante dispone del modo «Escuchar» para botones y tareas ---


def test_pa1_pa2_pantallas_del_estudiante_ofrecen_modo_escuchar_para_botones_y_tareas(
    client, datos, monkeypatch
):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))
    monkeypatch.setattr(horario_servicios, "ahora", lambda: a_las(10, 35))

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    client.force_login(lucia.usuario)

    for url in (
        reverse("horario:inicio"),
        reverse("horario:mi_horario"),
        reverse("agenda:dia"),
    ):
        html = client.get(url).content.decode()
        assert "data-modo-voz" in html
        assert 'aria-pressed="false"' in html
        assert "js/voz.js" in html

    # En la agenda cada tarjeta expone su nombre limpio en .tarjeta__nombre para leerlo (PA2).
    html_agenda = client.get(reverse("agenda:dia")).content.decode()
    assert '<span class="tarjeta__nombre">Lavarse las manos</span>' in html_agenda


# --- PA3: el nombre se lee con la voz del dispositivo (Web Speech API) ---


def test_pa3_voz_js_usa_speech_synthesis_del_dispositivo():
    js = Path("static/js/voz.js").read_text(encoding="utf-8")
    assert "window.speechSynthesis" in js
    assert "SpeechSynthesisUtterance" in js
    assert "sintesis.speak(" in js
    assert "nombreDe(" in js


# --- PA4: con el modo de baja sobrecarga sensorial activado, nada suena por sí solo ---


def test_pa4_con_baja_sobrecarga_sensorial_nada_suena_por_si_solo(client, datos, monkeypatch):
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 35))

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    lucia.perfil.baja_sobrecarga_sensorial = True
    lucia.perfil.save(update_fields=["baja_sobrecarga_sensorial"])

    client.force_login(lucia.usuario)
    html = client.get(reverse("agenda:dia")).content.decode()

    # El botón empieza desactivado y oculto hasta validar soporte, sin autoplay en la página.
    assert 'data-modo-voz aria-pressed="false" hidden' in html
    assert "autoplay" not in html


# --- RNF4.1.5: con lector de pantalla o para adultos no se ofrece voz propia ---


def test_con_lector_de_pantalla_no_se_ofrece_modo_voz(client, datos):
    sofia = Estudiante.objects.get(codigo_estudiante="A03")  # usa_lector_pantalla = True
    client.force_login(sofia.usuario)
    html = client.get(reverse("agenda:dia")).content.decode()
    assert "data-modo-voz" not in html
    assert "js/voz.js" not in html


def test_en_pantallas_de_adulto_no_sale_modo_voz(client, datos):
    client.force_login(Usuario.objects.get(username="tutor"))
    html = client.get(reverse("usuarios:panel")).content.decode()
    assert "data-modo-voz" not in html
    assert "js/voz.js" not in html
