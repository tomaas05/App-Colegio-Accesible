"""HU-07-05 · Recibir un aviso de un cambio en mi agenda (AGENDA-102).

Como estudiante, quiero recibir un aviso cuando cambie algo de mi agenda, para no
encontrarme el cambio sin saberlo.

- PA1: si cambia una tarea, veo un aviso antes de que llegue el cambio, en la pantalla en la
  que esté (no solo al abrir «Tareas de hoy»).
- PA2: el aviso dice qué cambia y qué haré en su lugar.
- PA3: una sola frase y un pictograma.
- PA4: queda registrado que he visto el aviso.

El cambio de aula queda fuera (decisión del equipo). El lado del adulto es HU-03-04 y HU-03-05.
Datos de prueba: Lucía (A01) tiene todos los días mochila 9:00–9:15, manos 10:30–10:45,
regar 12:00–12:30 y cuento 17:00–17:30.
"""

import re
from datetime import date, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import avisos_cambio
from apps.comun.models import Notificacion, TipoAviso, avisar
from apps.perfil.models import Perfil, PosicionBotones
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db

VENTANA = reverse("agenda:aviso_cambio")


@pytest.fixture
def lucia(datos):
    return Estudiante.objects.get(codigo_estudiante="A01")


def entrar(client, usuario):
    client.force_login(Usuario.objects.get(username=usuario))
    return client


def de(estudiante, nombre):
    return estudiante.asignaciones.get(tarea__nombre=nombre)


def html(respuesta):
    return respuesta.content.decode()


def manana():
    return timezone.localdate() + timedelta(days=1)


def cambiar_regar(client, lucia):
    """La tutora pasa «Regar las plantas» de 12:00 a 12:45 todos los días."""
    regar = de(lucia, "Regar las plantas")
    entrar(client, "tutor").post(
        reverse("tareas:editar_asignacion", args=[regar.pk]),
        {
            "alcance": "serie",
            "hora_inicio": "12:45",
            "hora_fin": "13:15",
            "dias_semana": [str(d) for d in regar.dias_semana],
            "vigencia_desde": regar.vigencia_desde.isoformat(),
            "vigencia_hasta": regar.vigencia_hasta.isoformat() if regar.vigencia_hasta else "",
        },
    )
    return regar


# --- PA1: en cualquier pantalla del alumno ----------------------------------------------


@pytest.mark.parametrize("pantalla", ["inicio", "mi horario", "una tarea"])
def test_las_pantallas_del_alumno_piden_el_aviso(client, lucia, pantalla):
    url = {
        "inicio": reverse("horario:inicio"),
        "mi horario": reverse("horario:mi_horario"),
        "una tarea": reverse("agenda:detalle", args=[de(lucia, "Regar las plantas").pk]),
    }[pantalla]
    respuesta = entrar(client, "est-a01").get(url)
    assert respuesta.status_code == 200
    assert f'id="aviso-cambio" class="aviso-previo-zona" hx-get="{VENTANA}?volver=' in html(
        respuesta
    )
    assert "js/aviso_cambio.js" in html(respuesta)


def test_tareas_de_hoy_no_lo_pide_porque_ya_lo_ensena_como_pagina(client, lucia):
    entrar(client, "est-a01")
    assert 'id="aviso-cambio"' not in html(client.get(reverse("agenda:dia")))
    avisar(lucia.usuario, "Algo ha cambiado.", tipo=TipoAviso.CAMBIO)
    pagina = html(client.get(reverse("agenda:dia")))
    assert "Algo ha cambiado." in pagina and 'id="aviso-cambio"' not in pagina


def test_un_adulto_no_lo_pide(client, datos):
    pagina = html(entrar(client, "tutor").get(reverse("usuarios:panel"), follow=True))
    assert 'id="aviso-cambio"' not in pagina and "aviso_cambio.js" not in pagina
    assert entrar(client, "tutor").get(VENTANA).status_code == 403


def test_sin_avisos_no_hay_ventana(client, lucia):
    assert entrar(client, "est-a01").get(VENTANA).status_code == 204


def test_si_le_cambian_una_tarea_le_sale_la_ventana_en_la_pantalla_en_la_que_este(client, lucia):
    regar = cambiar_regar(client, lucia)
    respuesta = entrar(client, "est-a01").get(VENTANA, {"volver": "/horario/semana/"})
    assert respuesta.status_code == 200
    ventana = html(respuesta)
    assert "<dialog" in ventana and "data-aviso-cambio" in ventana
    assert "Tarea cambiada" in ventana
    # PA2 y PA3: el pictograma de la tarea y una frase con lo que cambia y cómo queda.
    assert regar.tarea.imagen.url in ventana
    assert "«Regar las plantas» cambia: ahora es de 12:45 a 13:15, todos los días." in ventana
    # «Entendido» lo apunta y vuelve a esa misma pantalla.
    aviso = Notificacion.objects.get(destinatario=lucia.usuario)
    assert reverse("agenda:aviso_visto", args=[aviso.pk]) in ventana
    assert 'name="volver" value="/horario/semana/"' in ventana
    assert "data-entendido" in ventana and "Entendido" in ventana


def test_el_aviso_llega_antes_que_el_cambio(client, lucia):
    """PA1: cancelar la tarea de mañana avisa hoy."""
    regar = de(lucia, "Regar las plantas")
    entrar(client, "tutor").post(
        reverse("tareas:confirmar_cancelacion", args=[regar.pk]),
        {"alcance": "dia", "fecha": manana()},
    )
    aviso = Notificacion.objects.get(destinatario=lucia.usuario)
    assert timezone.localtime(aviso.fecha_creacion).date() < manana()
    assert "Tarea cancelada" in html(entrar(client, "est-a01").get(VENTANA))


def test_los_avisos_salen_de_uno_en_uno(client, lucia):
    primero = avisar(lucia.usuario, "Primero.")
    avisar(lucia.usuario, "Segundo.")
    avisar(lucia.usuario, "Tercero.")
    entrar(client, "est-a01")
    ventana = html(client.get(VENTANA))
    assert "Primero." in ventana and "Segundo." not in ventana
    assert "Tienes 2 avisos más." in ventana
    client.post(reverse("agenda:aviso_visto", args=[primero.pk]), {"volver": "/horario/semana/"})
    ventana = html(client.get(VENTANA))
    assert "Segundo." in ventana and "Tienes otro aviso." in ventana


# --- PA4: queda registrado que lo ha visto ----------------------------------------------


def test_entendido_lo_apunta_y_vuelve_a_la_misma_pantalla(client, lucia):
    aviso = avisar(lucia.usuario, "Algo ha cambiado.")
    respuesta = entrar(client, "est-a01").post(
        reverse("agenda:aviso_visto", args=[aviso.pk]), {"volver": "/horario/semana/?p=2"}
    )
    assert respuesta.status_code == 302 and respuesta.url == "/horario/semana/?p=2"
    aviso.refresh_from_db()
    assert aviso.leida and aviso.vista_el is not None
    assert client.get(VENTANA).status_code == 204


@pytest.mark.parametrize(
    "volver", ["https://otro.example/", "//otro.example/", "javascript:alert(1)", "horario"]
)
def test_no_vuelve_a_otra_web(client, lucia, volver):
    aviso = avisar(lucia.usuario, "Algo ha cambiado.")
    respuesta = entrar(client, "est-a01").post(
        reverse("agenda:aviso_visto", args=[aviso.pk]), {"volver": volver}
    )
    assert respuesta.url == reverse("agenda:dia")


def test_verlo_sin_pulsar_entendido_no_lo_apunta(client, lucia):
    aviso = avisar(lucia.usuario, "Algo ha cambiado.")
    entrar(client, "est-a01").get(VENTANA)
    aviso.refresh_from_db()
    assert not aviso.leida and aviso.vista_el is None


# --- PA2 y PA3: una frase que dice qué cambia y qué hará ---------------------------------


def una_frase(texto):
    """Termina en punto y no tiene otro punto que cierre frase."""
    return texto.endswith(".") and not re.search(r"[.!?]\s", texto[:-1])


def test_cambio_de_un_dia(lucia):
    regar = de(lucia, "Regar las plantas")
    texto = avisos_cambio.cambio_un_dia(regar.tarea, date(2026, 12, 9), time(13), time(13, 30))
    assert una_frase(texto) and "«Regar las plantas»" in texto
    assert "será de 13:00 a 13:30" in texto


def test_cancelar_un_dia_dice_lo_que_tiene_despues(lucia):
    regar = de(lucia, "Regar las plantas")
    texto = avisos_cambio.cancelada_un_dia(lucia, regar, manana(), time(12))
    assert una_frase(texto) and "se cancela" in texto
    assert "después tienes «Leer un cuento» a las 17:00" in texto


def test_cancelar_la_ultima_del_dia_dice_que_ese_rato_esta_libre(lucia):
    mesa = de(lucia, "Poner la mesa")
    texto = avisos_cambio.cancelada_un_dia(lucia, mesa, manana(), time(20))
    assert una_frase(texto) and texto.endswith("ese rato lo tienes libre.")


def test_cancelar_la_serie(lucia):
    texto = avisos_cambio.cancelada_serie(de(lucia, "Regar las plantas").tarea)
    assert texto == "«Regar las plantas» se cancela: ya no la tienes que hacer."


def test_no_se_puede(lucia):
    tarea = de(lucia, "Regar las plantas").tarea
    con = avisos_cambio.no_se_puede(tarea, "Llueve", con_plan_b=True)
    sin = avisos_cambio.no_se_puede(tarea, "Llueve", con_plan_b=False)
    assert una_frase(con) and con.endswith("(llueve): elige otra cosa.")
    assert una_frase(sin) and sin.endswith(": llueve.")


# --- HU-04-06: con los botones arriba, «Entendido» va antes ------------------------------


def test_con_los_botones_arriba_entendido_va_antes_que_la_frase(client, lucia):
    Perfil.objects.filter(estudiante=lucia).update(posicion_botones=PosicionBotones.ARRIBA)
    avisar(lucia.usuario, "Algo ha cambiado.")
    ventana = html(entrar(client, "est-a01").get(VENTANA))
    assert ventana.index("data-entendido") < ventana.index("Algo ha cambiado.")
