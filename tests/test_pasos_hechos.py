"""Los pasos hechos se siguen viendo junto al de ahora (la profesora, 03/12; decisión 0009, B).

Dentro de una tarea en marcha, una tira con el pictograma de cada paso: los hechos con ✓, el de
ahora destacado y los que faltan atenuados, con «Te faltan N» para cuando no cabe entera. Lo
que se lee: «Paso 2 de 4. Ya has hecho: …». Que quepa sin desplazarse (3, 5 o más pasos y el
peor perfil) se comprueba en tests/e2e/test_agenda_del_alumno.py.

Datos de prueba: «Preparar la mochila», de Lucía, a las 9:00, con 4 pasos.
"""

import re
from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.usuarios.models import Estudiante

pytestmark = pytest.mark.django_db

HOY = timezone.localdate()
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)
PASOS = ["Coger la agenda", "Meter el estuche", "Meter el almuerzo", "Cerrar la mochila"]


def a_las(hora, minuto=0):
    return timezone.make_aware(datetime.combine(DIA, time(hora, minuto)))


@pytest.fixture
def mochila(datos, client, monkeypatch):
    """Lucía, a las 9:05, con «Preparar la mochila» empezada. Devuelve (alumna, asignación)."""
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(9, 5))
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    asignacion = lucia.asignaciones.get(tarea__nombre="Preparar la mochila")
    client.force_login(lucia.usuario)
    return lucia, asignacion


def hacer(lucia, asignacion, cuantos):
    for paso in asignacion.tarea.pasos.order_by("orden")[:cuantos]:
        agenda.marcar_paso_hecho(lucia, asignacion.pk, paso.pk, a_las(9, 5))


def tira(client, asignacion):
    html = client.get(reverse("agenda:detalle", args=[asignacion.pk])).content.decode()
    # De la tira hasta la lista de pasos (la tira va en la cabecera o, con todos hechos, justo
    # debajo; las dos, antes de la lista).
    return html, html[html.index('class="pasos__tira') : html.index('id="lista-pasos"')]


def clases(trozo):
    return re.findall(r'class="pasos__tira-paso ([^"]*)"', trozo)


def test_con_dos_hechos_se_ven_con_su_marca_junto_al_de_ahora(client, mochila):
    lucia, asignacion = mochila
    agenda.empezar(lucia, asignacion.pk, a_las(9, 2))
    hacer(lucia, asignacion, 2)
    html, trozo = tira(client, asignacion)
    assert clases(trozo) == [
        "pasos__tira-paso--hecho",
        "pasos__tira-paso--hecho pasos__tira-paso--ultimo",
        "pasos__tira-paso--actual",
        "pasos__tira-paso--falta",
    ]
    assert trozo.count('class="pasos__tira-marca"') == 2  # ✓ en los dos hechos
    assert 'aria-hidden="true"' in trozo  # la tira es un adorno: se lee el texto
    assert "Te faltan 2" in trozo
    assert "Paso 3 de 4" in html
    assert "Ya has hecho: Coger la agenda, Meter el estuche." in html


def test_cada_paso_de_la_tira_lleva_su_pictograma(client, mochila):
    lucia, asignacion = mochila
    agenda.empezar(lucia, asignacion.pk, a_las(9, 2))
    _, trozo = tira(client, asignacion)
    for paso in asignacion.tarea.pasos.all():
        assert paso.imagen.url in trozo


def test_antes_de_empezar_todos_faltan_y_no_hay_hechos(client, mochila):
    _, asignacion = mochila
    html, trozo = tira(client, asignacion)
    assert clases(trozo) == ["pasos__tira-paso--falta"] * 4
    assert "Ya has hecho" not in html


def test_con_todos_hechos_no_falta_ninguno(client, mochila):
    lucia, asignacion = mochila
    agenda.empezar(lucia, asignacion.pk, a_las(9, 2))
    hacer(lucia, asignacion, 4)
    html, trozo = tira(client, asignacion)
    assert all("pasos__tira-paso--hecho" in c for c in clases(trozo))
    assert "Te faltan" not in trozo
    assert "Todos los pasos hechos" in html


def test_con_todos_hechos_los_pasos_se_ven_en_grande_en_el_sitio_del_paso(client, mochila):
    """Manu, 04/12: con todos hechos, el sitio del paso de ahora se quedaba vacío y la tira,
    pequeña, en una esquina. Ahora va debajo de la cabecera, grande y con su ✓ cada uno."""
    lucia, asignacion = mochila
    agenda.empezar(lucia, asignacion.pk, a_las(9, 2))
    hacer(lucia, asignacion, 4)
    html, trozo = tira(client, asignacion)
    completa = 'class="pasos__tira pasos__tira--completa"'
    cabecera = html[html.index('class="pasos__cabecera"') : html.index(completa)]
    assert "pasos__tira" not in cabecera  # ya no está en la cabecera
    assert trozo.startswith(completa)
    assert "data-tira-pasos" not in trozo  # no se acorta: se ven todos
    assert trozo.count('class="pasos__tira-marca"') == 4
    for paso in asignacion.tarea.pasos.all():
        assert paso.imagen.url in trozo


def test_mientras_quedan_pasos_la_tira_va_en_la_cabecera(client, mochila):
    lucia, asignacion = mochila
    agenda.empezar(lucia, asignacion.pk, a_las(9, 2))
    hacer(lucia, asignacion, 1)
    html, _ = tira(client, asignacion)
    cabecera = html[html.index('class="pasos__cabecera"') : html.index('id="lista-pasos"')]
    assert 'class="pasos__tira" data-tira-pasos' in cabecera
    assert "pasos__tira--completa" not in html


def test_al_marcar_un_paso_la_respuesta_trae_la_tira_al_dia(client, mochila):
    """Con HTMX se cambia #pasos entero: la tira llega ya con el paso nuevo hecho."""
    lucia, asignacion = mochila
    agenda.empezar(lucia, asignacion.pk, a_las(9, 2))
    primero = asignacion.tarea.pasos.order_by("orden").first()
    respuesta = client.post(
        reverse("agenda:paso_hecho", args=[asignacion.pk, primero.pk]),
        HTTP_HX_REQUEST="true",
        follow=True,  # HTMX sigue la redirección a la tarea y se queda con #pasos
    )
    html = respuesta.content.decode()
    assert "pasos__tira-paso--hecho pasos__tira-paso--ultimo" in html
    assert "Ya has hecho: Coger la agenda." in html


def test_los_pasos_hechos_y_el_ultimo(mochila):
    lucia, asignacion = mochila
    agenda.empezar(lucia, asignacion.pk, a_las(9, 2))
    hacer(lucia, asignacion, 3)
    t = agenda.tarea_del_dia(lucia, asignacion.pk, a_las(9, 5))
    assert [p.paso.descripcion for p in t.pasos_hechos] == PASOS[:3]
    assert t.ultimo_paso_hecho.paso.descripcion == "Meter el almuerzo"
    assert t.paso_actual.paso.descripcion == "Cerrar la mochila"
