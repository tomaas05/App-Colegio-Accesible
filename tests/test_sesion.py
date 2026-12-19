"""Reunión del 10/12 · Cuánto dura la sesión (apps/usuarios/sesion.py, decisión 0002).

- 1.1: al estudiante se le cerraba la sesión sola. Ahora dura hasta que pulsa «Salir» (o un
  mes sin usarla) y no se borra al cerrar el navegador.
- 1.2: el familiar, al pulsar «Día siguiente» en el día de Lucía, volvía a veces a «¿Cuál es
  tu clase?». La vista funcionaba: se perdía la sesión, porque la cookie caducaba al cerrar
  el navegador y el iPad y Android la borran solos. Ahora la del adulto dura 12 horas.

Ninguna prueba depende de la fecha ni de la hora reales: «hoy» se fija con `agenda.ahora`.
"""

import re
from datetime import date, datetime, timedelta
from html import unescape

import pytest
from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.usuarios import sesion
from apps.usuarios.models import ImagenAcceso, Usuario
from apps.usuarios.views import DIAS_CONSULTABLES

pytestmark = pytest.mark.django_db

UN_MES = 30 * 24 * 60 * 60
DOCE_HORAS = 12 * 60 * 60


def entrar_lucia(client):
    imagenes = [ImagenAcceso.objects.get(descripcion_imagen=p).pk for p in ("perro", "sol")]
    url = reverse("usuarios:entrar_estudiante", args=["A01"])
    respuesta = client.post(url, {"imagenes": imagenes})
    assert respuesta.status_code == 302
    return respuesta


def cookie_de_sesion(respuesta):
    return respuesta.cookies[settings.SESSION_COOKIE_NAME]


# --- 1.1 · Estudiante: solo sale con «Salir» ---------------------------------------


def test_la_sesion_del_estudiante_dura_un_mes_y_no_caduca_al_cerrar_el_navegador(client, datos):
    respuesta = entrar_lucia(client)
    assert client.session.get_expiry_age() == UN_MES
    assert client.session.get_expire_at_browser_close() is False
    # La cookie lleva fecha de caducidad: el navegador la guarda aunque se cierre.
    assert int(cookie_de_sesion(respuesta)["max-age"]) == UN_MES


def test_cada_dia_que_la_usa_el_mes_vuelve_a_empezar(client, datos, monkeypatch):
    entrar_lucia(client)
    manana = timezone.localdate() + timedelta(days=1)
    monkeypatch.setattr(sesion.timezone, "localdate", lambda: manana)
    respuesta = client.get(reverse("horario:inicio"))
    assert client.session[sesion.CLAVE_RENOVADA] == manana.isoformat()
    assert int(cookie_de_sesion(respuesta)["max-age"]) == UN_MES
    # El mismo día no se vuelve a escribir la sesión.
    assert settings.SESSION_COOKIE_NAME not in client.get(reverse("horario:inicio")).cookies


def test_salir_cierra_la_sesion_del_estudiante_y_puede_entrar_otro(client, datos):
    entrar_lucia(client)
    client.post(reverse("usuarios:salir"))
    assert client.session.get("_auth_user_id") is None
    assert client.get(reverse("inicio")).status_code == 200  # la portada, para el siguiente


def test_el_estudiante_que_abre_la_portada_sigue_dentro(client, datos):
    entrar_lucia(client)
    respuesta = client.get(reverse("inicio"))
    assert respuesta["Location"] == reverse("horario:inicio")
    assert client.get(reverse("horario:inicio")).status_code == 200


def test_una_cuenta_desactivada_sale_aunque_le_quede_sesion(client, datos):
    """Con un mes de sesión, dar de baja la cuenta tiene que cortarla en el momento."""
    entrar_lucia(client)
    Usuario.objects.filter(estudiante__codigo_estudiante="A01").update(is_active=False)
    assert client.get(reverse("horario:inicio")).status_code == 302
    assert client.get(reverse("inicio")).status_code == 200  # la portada, no su semana


# --- Adultos: una jornada de 12 horas ------------------------------------------------


def test_la_sesion_del_adulto_dura_12_horas_aunque_cierre_el_navegador(client, datos):
    respuesta = client.post(
        reverse("usuarios:entrar"), {"username": "familiar", "password": "despega2026"}
    )
    assert respuesta.status_code == 302, "la contraseña de los datos de prueba ha cambiado"
    assert client.session.get_expiry_age() == DOCE_HORAS
    assert client.session.get_expire_at_browser_close() is False
    assert int(cookie_de_sesion(respuesta)["max-age"]) == DOCE_HORAS


# --- 1.2 · «Día anterior», «Hoy» y «Día siguiente» siempre funcionan ------------------


def _enlace(html, texto):
    """El href del enlace de «Cambiar de día» que contiene ese texto."""
    nav = html[html.index('aria-label="Cambiar de día"') :]
    for href, contenido in re.findall(r'<a [^>]*href="([^"]*)"[^>]*>(.*?)</a>', nav, re.S):
        if texto in contenido:
            return unescape(href)
    raise AssertionError(f"No está el enlace «{texto}»")


@pytest.mark.parametrize("sentido", ["Día siguiente", "Día anterior"])
def test_el_familiar_recorre_los_dias_sin_perder_la_sesion(client, datos, monkeypatch, sentido):
    """Pulsando el enlace de verdad, día tras día (con y sin tareas, fines de semana y días
    sin menú), siempre se queda en el día de Lucía con su sesión."""
    monkeypatch.setattr(agenda, "ahora", lambda: timezone.make_aware(datetime(2026, 12, 10, 10)))
    client.force_login(Usuario.objects.get(username="familiar"))
    base = reverse("seguimiento:dia", args=["A01"])
    url = base
    vistos = set()
    for _ in range(40):
        respuesta = client.get(url)
        assert respuesta.status_code == 200, url
        html = respuesta.content.decode()
        assert "Cambiar de día" in html
        url = base + _enlace(html, sentido)
        vistos.add(url)
    assert len(vistos) == 40  # cada pulsación lleva a un día distinto
    # «Hoy» vuelve al día de hoy.
    hoy = client.get(base + _enlace(client.get(url).content.decode(), "Hoy"))
    assert hoy.status_code == 200 and "(hoy)" in hoy.content.decode()


def test_un_dia_fuera_del_margen_o_mal_escrito_vuelve_a_hoy(client, datos, monkeypatch):
    monkeypatch.setattr(agenda, "ahora", lambda: timezone.make_aware(datetime(2026, 12, 10, 10)))
    client.force_login(Usuario.objects.get(username="familiar"))
    base = reverse("seguimiento:dia", args=["A01"])
    lejos = date(2026, 12, 10) + timedelta(days=DIAS_CONSULTABLES + 1)
    for dia in (lejos.isoformat(), "no-es-un-dia", ""):
        respuesta = client.get(f"{base}?dia={dia}")
        assert respuesta.status_code == 200 and "(hoy)" in respuesta.content.decode()
