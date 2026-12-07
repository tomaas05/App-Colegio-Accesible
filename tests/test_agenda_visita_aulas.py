"""HU-05-08. Consultar las aulas de mi visita (boceto B65). Dueño: Tomás.

Una o más pruebas por cada prueba de aceptación de Jira, más los permisos:

1. Veo las aulas de mi visita en orden.
2. Abro un aula y veo su nombre y su descripción.
3. Si una visita no tiene aulas, no aparece en mi agenda.

La visita la crea el administrador (HU-05-07, Javi) con `visitas.crear_visita`. Se crea un
jueves desde el miércoles anterior y se consulta ese jueves a las 10:00. Lucía (A01) es la
embajadora; Mateo (A02), un compañero que no lo es.
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.centro import servicios, visitas
from apps.centro.models import AulaVisita
from apps.tareas.models import Asignacion
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db


def proximo_miercoles():
    hoy = timezone.localdate()
    return hoy + timedelta(days=(2 - hoy.weekday()) % 7)


MIERCOLES = proximo_miercoles()
JUEVES = MIERCOLES + timedelta(days=1)


def a_las(dia, hora, minuto=0):
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


@pytest.fixture(autouse=True)
def hoy_es_jueves(monkeypatch):
    # La visita se crea «el miércoles» (no se crean visitas en el pasado) y se mira el jueves.
    monkeypatch.setattr(servicios, "hoy", lambda: MIERCOLES)
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(JUEVES, 10))


def est(codigo):
    return Estudiante.objects.select_related("usuario").get(codigo_estudiante=codigo)


@pytest.fixture
def lucia(datos):
    return est("A01")


@pytest.fixture
def mateo(datos):
    return est("A02")


@pytest.fixture
def aulas(db):
    """Tres aulas en el orden del recorrido: Biblioteca, Huerto y Taller de cocina."""
    return [
        visitas.crear_aula("Biblioteca", "Aquí leemos cuentos y buscamos libros."),
        visitas.crear_aula("Huerto", "Plantamos tomates, lechugas y flores."),
        visitas.crear_aula("Taller de cocina", "Preparamos recetas sencillas."),
    ]


@pytest.fixture
def visita(datos, aulas, lucia):
    """Visita del jueves de 11:00 a 11:45 con las tres aulas, elegidas desordenadas."""
    admin = Usuario.objects.get(username="admin")
    return visitas.crear_visita(
        visitas.Datos(JUEVES, time(11), time(11, 45), [aulas[2], aulas[0], aulas[1]], [lucia]),
        admin,
    )


@pytest.fixture
def tarea(visita):
    """La asignación de la tarea «Visita guiada» en la agenda de Lucía."""
    return Asignacion.objects.get(embajador_visita__visita=visita)


@pytest.fixture
def entra(client, lucia):
    client.force_login(lucia.usuario)
    return client


def html(respuesta):
    return respuesta.content.decode()


def url_aulas(tarea):
    return reverse("agenda:visita_aulas", args=[tarea.pk])


def url_aula(tarea, aula):
    return reverse("agenda:visita_aula", args=[tarea.pk, aula.pk])


# --- Desde la tarea «Visita guiada» --------------------------------------------------------


def test_la_tarea_de_la_visita_lleva_a_las_aulas(entra, tarea):
    pagina = html(entra.get(reverse("agenda:detalle", args=[tarea.pk])))
    assert "Ver las aulas" in pagina
    assert url_aulas(tarea) in pagina


def test_las_demas_tareas_no_llevan_a_las_aulas(entra, tarea, lucia):
    otra = next(
        t
        for t in agenda.agenda_del_dia(lucia, a_las(JUEVES, 10)).tareas
        if t.asignacion.pk != tarea.pk
    )
    pagina = html(entra.get(reverse("agenda:detalle", args=[otra.asignacion.pk])))
    assert "Ver las aulas" not in pagina


def test_con_la_visita_en_marcha_tambien_lleva_a_las_aulas(entra, tarea, monkeypatch):
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(JUEVES, 11, 5))
    entra.post(reverse("agenda:empezar", args=[tarea.pk]))
    pagina = html(entra.get(reverse("agenda:detalle", args=[tarea.pk])))
    assert "Ver las aulas" in pagina


# --- 1. Veo las aulas de mi visita en orden ------------------------------------------------


def test_pa1_veo_las_aulas_en_el_orden_del_recorrido(entra, tarea):
    respuesta = entra.get(url_aulas(tarea))
    assert respuesta.status_code == 200
    pagina = html(respuesta)
    posiciones = [pagina.index(n) for n in ("Biblioteca", "Huerto", "Taller de cocina")]
    assert posiciones == sorted(posiciones)


def test_pa1_cada_aula_lleva_su_numero_y_abre_su_descripcion(entra, tarea, aulas):
    pagina = html(entra.get(url_aulas(tarea)))
    for numero, aula in enumerate(aulas, start=1):
        assert url_aula(tarea, aula) in pagina
        assert f'aula-visita__numero">{numero}<' in pagina


def test_pa1_sigue_el_orden_si_el_administrador_lo_cambia(entra, tarea, aulas):
    visitas.cambiar_aula(aulas[2], aulas[2].nombre, aulas[2].descripcion, orden=1)
    pagina = html(entra.get(url_aulas(tarea)))
    assert pagina.index("Taller de cocina") < pagina.index("Biblioteca")


def test_pa1_solo_las_aulas_de_su_visita(entra, tarea):
    visitas.crear_aula("Gimnasio", "Jugamos con pelotas y aros.")
    assert "Gimnasio" not in html(entra.get(url_aulas(tarea)))


def test_pa1_las_aulas_se_pueden_pasar_sin_desplazarse(entra, tarea):
    pagina = html(entra.get(url_aulas(tarea)))
    assert 'id="aulas-visita"' in pagina
    assert "data-paginar" in pagina
    assert 'data-pag-de="aulas-visita"' in pagina  # flechas a los lados (decisión 0008)


def test_pa1_volver_lleva_a_la_tarea(entra, tarea):
    assert reverse("agenda:detalle", args=[tarea.pk]) in html(entra.get(url_aulas(tarea)))


# --- 2. Abro un aula y veo su nombre y su descripción --------------------------------------


def test_pa2_abro_un_aula_y_veo_su_nombre_y_su_descripcion(entra, tarea, aulas):
    respuesta = entra.get(url_aula(tarea, aulas[1]))
    assert respuesta.status_code == 200
    pagina = html(respuesta)
    assert "<h1" in pagina and "Huerto</h1>" in pagina
    assert "Plantamos tomates, lechugas y flores." in pagina
    assert "Aula 2 de 3" in pagina


def test_pa2_se_puede_escuchar_y_no_suena_sola(entra, tarea, aulas):
    pagina = html(entra.get(url_aula(tarea, aulas[0])))
    assert 'data-texto="Biblioteca. Aquí leemos cuentos y buscamos libros."' in pagina
    # Oculto hasta que el JavaScript sabe que hay voz, y solo suena al pulsarlo.
    assert "data-escuchar" in pagina and "hidden" in pagina
    assert "autoplay" not in pagina


def test_pa2_con_lector_de_pantalla_no_pone_su_propia_voz(entra, tarea, aulas, lucia):
    lucia.perfil.usa_lector_pantalla = True
    lucia.perfil.save()
    pagina = html(entra.get(url_aula(tarea, aulas[0])))
    assert "data-escuchar" not in pagina
    assert "Aquí leemos cuentos y buscamos libros." in pagina


def test_pa2_volver_lleva_a_las_aulas(entra, tarea, aulas):
    assert url_aulas(tarea) in html(entra.get(url_aula(tarea, aulas[0])))


def test_pa2_el_texto_del_aula_se_ve_tal_cual_sin_html(entra, tarea, aulas):
    visitas.cambiar_aula(aulas[0], "Biblioteca", "<b>Libros</b> y cuentos")
    pagina = html(entra.get(url_aula(tarea, aulas[0])))
    assert "&lt;b&gt;Libros&lt;/b&gt; y cuentos" in pagina
    assert "<b>Libros</b>" not in pagina


def test_pa2_un_aula_que_no_es_de_su_visita_no_se_abre(entra, tarea):
    otra = visitas.crear_aula("Gimnasio", "Jugamos con pelotas y aros.")
    assert entra.get(url_aula(tarea, otra)).status_code == 404


# --- 3. Si una visita no tiene aulas, no aparece en mi agenda -----------------------------


def test_pa3_una_visita_sin_aulas_no_aparece_en_mi_agenda(lucia, tarea):
    nombres = [t.tarea.nombre for t in agenda.agenda_del_dia(lucia, a_las(JUEVES, 10)).tareas]
    assert "Visita guiada" in nombres
    # Al crearla se exigen aulas (HU-05-07), pero se pueden borrar desde /admin/.
    AulaVisita.objects.all().delete()
    nombres = [t.tarea.nombre for t in agenda.agenda_del_dia(lucia, a_las(JUEVES, 10)).tareas]
    assert "Visita guiada" not in nombres


def test_pa3_sin_aulas_tampoco_se_abren_sus_pantallas(entra, tarea):
    AulaVisita.objects.all().delete()
    assert entra.get(url_aulas(tarea)).status_code == 404
    assert entra.get(reverse("agenda:detalle", args=[tarea.pk])).status_code == 404


def test_pa3_las_demas_tareas_siguen_en_la_agenda(lucia, tarea):
    antes = len(agenda.agenda_del_dia(lucia, a_las(JUEVES, 10)).tareas)
    AulaVisita.objects.all().delete()
    assert len(agenda.agenda_del_dia(lucia, a_las(JUEVES, 10)).tareas) == antes - 1


# --- Permisos -----------------------------------------------------------------------------


def test_otro_estudiante_no_ve_las_aulas_de_mi_visita(client, tarea, aulas, mateo):
    client.force_login(mateo.usuario)
    assert client.get(url_aulas(tarea)).status_code == 404
    assert client.get(url_aula(tarea, aulas[0])).status_code == 404


def test_una_tarea_que_no_es_una_visita_no_tiene_aulas(entra, tarea, lucia):
    otra = Asignacion.objects.filter(estudiante=lucia).exclude(pk=tarea.pk).first()
    assert entra.get(reverse("agenda:visita_aulas", args=[otra.pk])).status_code == 404


def test_otro_dia_no_se_abren(entra, tarea, monkeypatch):
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(MIERCOLES, 10))
    assert entra.get(url_aulas(tarea)).status_code == 404


def test_si_quitan_la_visita_ya_no_se_abren(entra, tarea, visita):
    visitas.quitar_visita(visita)
    assert entra.get(url_aulas(tarea)).status_code == 404


def test_un_adulto_no_entra(client, tarea, datos):
    client.force_login(Usuario.objects.get(username="tutor"))
    respuesta = client.get(url_aulas(tarea))
    assert respuesta.status_code in (302, 403, 404)
