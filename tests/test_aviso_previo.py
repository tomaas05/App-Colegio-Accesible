"""«En 5 minutos: <tarea>» (la profesora, 03/12; decisión 0009, C).

Un aviso tranquilo 5 minutos antes de que empiece una tarea, en todas las pantallas del
alumno (también dentro de otra tarea). Solo de las pendientes, nunca dos veces, nunca de la
que tiene abierta, y solo si el tutor no lo ha quitado del perfil. Suena solo con «Sonidos de
aviso» y sin «Baja sobrecarga sensorial».

Datos de prueba: Lucía tiene «Lavarse las manos» de 10:30 a 10:45.
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.agenda.models import EstadoEjecucion
from apps.agenda.views import SESION_AVISOS_PREVIOS
from apps.perfil.models import Paleta
from apps.tareas.models import ExcepcionAsignacion, TipoExcepcion
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db

HOY = timezone.localdate()
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)
AVISO = reverse("agenda:aviso_previo")


def a_las(hora, minuto=0, segundo=0):
    return timezone.make_aware(datetime.combine(DIA, time(hora, minuto, segundo)))


@pytest.fixture
def lucia(datos, client, monkeypatch):
    """Lucía, con sesión, a las 10:25 (las manos, a las 10:30)."""
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(10, 25))
    est = Estudiante.objects.get(codigo_estudiante="A01")
    client.force_login(est.usuario)
    return est


def manos(est):
    return est.asignaciones.get(tarea__nombre__icontains="manos")


def nombre_de(t):
    return t.tarea.nombre if t else None


# --- La regla -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("hora", "avisa"),
    [
        ((10, 24, 59), False),  # 5 minutos y 1 segundo antes: aún no
        ((10, 25), True),  # 5 minutos antes
        ((10, 27, 30), True),
        ((10, 29, 59), True),
        ((10, 30), False),  # ya es su hora: no es un aviso «antes»
    ],
)
def test_solo_avisa_en_los_5_minutos_de_antes(lucia, hora, avisa):
    t = agenda.tarea_que_va_a_empezar(lucia, a_las(*hora))
    assert nombre_de(t) == ("Lavarse las manos" if avisa else None)


def test_los_minutos_se_redondean_hacia_arriba(lucia):
    assert agenda.minutos_para_empezar(agenda.tarea_que_va_a_empezar(lucia, a_las(10, 25))) == 5
    t = agenda.tarea_que_va_a_empezar(lucia, a_las(10, 25, 30))
    assert agenda.minutos_para_empezar(t) == 5
    assert agenda.minutos_para_empezar(agenda.tarea_que_va_a_empezar(lucia, a_las(10, 28))) == 2
    t = agenda.tarea_que_va_a_empezar(lucia, a_las(10, 29, 30))
    assert agenda.minutos_para_empezar(t) == 1


def test_no_avisa_de_una_tarea_ya_empezada(lucia):
    agenda.empezar(lucia, manos(lucia).pk, a_las(10, 20))  # se puede empezar antes de su hora
    assert agenda.tarea_que_va_a_empezar(lucia, a_las(10, 26)) is None


def test_no_avisa_de_una_tarea_cancelada(lucia):
    ExcepcionAsignacion.objects.create(
        asignacion=manos(lucia),
        fecha=DIA,
        tipo=TipoExcepcion.CANCELADA,
        creada_por=Usuario.objects.get(username="tutor"),
    )
    assert agenda.tarea_que_va_a_empezar(lucia, a_las(10, 26)) is None


def test_no_avisa_dos_veces_ni_de_la_que_tiene_abierta(lucia):
    t = agenda.tarea_que_va_a_empezar(lucia, a_las(10, 26))
    clave = agenda.clave_aviso_previo(t)
    assert clave == f"{manos(lucia).pk}:{DIA.isoformat()}"
    assert agenda.tarea_que_va_a_empezar(lucia, a_las(10, 27), ya_avisadas=[clave]) is None
    assert agenda.tarea_que_va_a_empezar(lucia, a_las(10, 27), abierta=manos(lucia).pk) is None


# --- La vista -----------------------------------------------------------------------------


def test_cinco_minutos_antes_llega_la_ventana(client, lucia):
    respuesta = client.get(AVISO)
    html = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert "<dialog" in html and "data-aviso-previo" in html
    assert "En 5 minutos:</span> Lavarse las manos" in html
    assert "Empieza a las 10:30." in html
    assert "Entendido" in html
    assert manos(lucia).tarea.imagen.url in html  # con su pictograma
    assert "Sí" not in html and ">No<" not in html


def test_nunca_sale_dos_veces(client, lucia, monkeypatch):
    assert client.get(AVISO).status_code == 200
    assert client.get(AVISO).status_code == 204  # al recargar o en otra pantalla
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(10, 28))
    assert client.get(AVISO).status_code == 204  # ni un rato después
    assert client.session[SESION_AVISOS_PREVIOS] == [f"{manos(lucia).pk}:{DIA.isoformat()}"]


def test_la_sesion_solo_guarda_los_avisos_de_hoy(client, lucia):
    sesion = client.session
    sesion[SESION_AVISOS_PREVIOS] = ["1:2020-01-01", "2:2020-01-02"]
    sesion.save()
    assert client.get(AVISO).status_code == 200
    assert client.session[SESION_AVISOS_PREVIOS] == [f"{manos(lucia).pk}:{DIA.isoformat()}"]


def test_sin_nada_que_avisar_responde_204(client, lucia, monkeypatch):
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(11, 0))
    respuesta = client.get(AVISO)
    assert respuesta.status_code == 204 and respuesta.content == b""
    assert SESION_AVISOS_PREVIOS not in client.session


def test_no_avisa_de_la_tarea_que_tiene_abierta(client, lucia):
    assert client.get(AVISO, {"abierta": manos(lucia).pk}).status_code == 204
    assert client.get(AVISO, {"abierta": "x"}).status_code == 200  # un valor raro no rompe


def test_si_el_tutor_lo_quita_no_hay_aviso(client, lucia):
    lucia.perfil.aviso_antes_de_empezar = False
    lucia.perfil.save()
    assert client.get(AVISO).status_code == 204
    # Ni siquiera se pregunta: base.html no pide el aviso ni carga su JavaScript.
    html = client.get(reverse("agenda:dia")).content.decode()
    assert 'id="aviso-previo"' not in html and "aviso_previo.js" not in html


def test_todas_las_pantallas_del_alumno_lo_piden(client, lucia):
    for url in [
        reverse("horario:inicio"),
        reverse("agenda:dia"),
        reverse("horario:mi_horario"),
        reverse("perfil:mi_pantalla"),
    ]:
        html = client.get(url).content.decode()
        assert f'hx-get="{AVISO}"' in html, url
        assert 'hx-trigger="load, every 30s"' in html and "aviso_previo.js" in html


def test_dentro_de_una_tarea_lo_pide_diciendo_cual_tiene_abierta(client, lucia):
    regar = lucia.asignaciones.get(tarea__nombre__icontains="regar")
    html = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()
    assert f'hx-get="{AVISO}?abierta={regar.pk}"' in html
    # Dentro de «Regar las plantas» se avisa de «Lavarse las manos».
    assert "Lavarse las manos" in client.get(AVISO, {"abierta": regar.pk}).content.decode()


@pytest.mark.parametrize(
    ("sonidos", "baja_sobrecarga", "suena"),
    [(True, False, True), (False, False, False), (True, True, False), (False, True, False)],
)
def test_suena_solo_con_sonidos_y_sin_baja_sobrecarga(
    client, lucia, sonidos, baja_sobrecarga, suena
):
    perfil = lucia.perfil
    perfil.sonidos_activos = sonidos
    perfil.baja_sobrecarga_sensorial = baja_sobrecarga
    perfil.paleta = Paleta.ESTANDAR
    perfil.save()
    html = client.get(AVISO).content.decode()
    assert ("data-aviso-previo-audio" in html) is suena
    assert "En 5 minutos:" in html  # se ve igual


def test_con_la_paleta_suave_tampoco_suena(client, lucia):
    lucia.perfil.paleta = Paleta.SUAVE
    lucia.perfil.save()
    assert "data-aviso-previo-audio" not in client.get(AVISO).content.decode()


def test_un_adulto_no_lo_pide(client, datos):
    client.force_login(Usuario.objects.get(username="tutor"))
    assert client.get(AVISO).status_code == 403
    assert 'id="aviso-previo"' not in client.get(reverse("seguimiento:hoy")).content.decode()


def test_el_estado_pendiente_es_el_de_las_tareas_sin_empezar(lucia):
    t = agenda.tarea_que_va_a_empezar(lucia, a_las(10, 26))
    assert t.estado == EstadoEjecucion.PENDIENTE and t.ejecucion is None


# --- «Mi pantalla» (si el tutor deja cambiar el temporizador) --------------------------------


def test_el_alumno_lo_cambia_en_mi_pantalla_si_se_le_permite(client, lucia):
    mi_pantalla = reverse("perfil:mi_pantalla")
    lucia.perfil.puede_cambiar = ["temporizador"]
    lucia.perfil.save()
    html = client.get(mi_pantalla, {"categoria": "temporizador"}).content.decode()
    assert "Aviso 5 minutos antes de una tarea" in html
    datos_post = {"categoria": "temporizador", "campo": "aviso_antes_de_empezar", "valor": "0"}
    assert client.post(mi_pantalla, datos_post).status_code == 302
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.aviso_antes_de_empezar is False
    assert client.get(AVISO).status_code == 204


def test_sin_permiso_no_lo_cambia(client, lucia):
    lucia.perfil.puede_cambiar = ["tema"]
    lucia.perfil.save()
    datos_post = {"categoria": "temporizador", "campo": "aviso_antes_de_empezar", "valor": "0"}
    assert client.post(reverse("perfil:mi_pantalla"), datos_post).status_code == 403
    lucia.perfil.refresh_from_db()
    assert lucia.perfil.aviso_antes_de_empezar is True
