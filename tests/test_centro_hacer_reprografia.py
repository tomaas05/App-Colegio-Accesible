"""HU-05-02. Hacer un trabajo de reprografía (AGENDA-265).

Una o más pruebas por cada prueba de aceptación de Jira:

1. En la tarea veo las copias, el tipo de impresión y si se plastifica.
2. Veo el aula donde recoger y devolver el material.
3. Marco que no puedo completarlo y mi tutor recibe una alerta.
4. El estado pasa a en curso al empezar y a hecha al terminar.

La tarea «Reprografía» la pone el tutor (HU-05-01) y el estudiante la hace en la pantalla de
la tarea de la agenda (Tomás), que incluye centro/_en_la_tarea.html. «No puedo hacerla»,
«Empezar» y «Terminar» son los de cualquier tarea (HU-07-04, HU-02-03 y HU-02-04).

Datos de prueba: Lucía (A01, PTVAL 1, tutora Ana) tiene «Lavarse las manos» de 10:30 a
10:45 y «Regar las plantas» de 12:00 a 12:30. Su reprografía es de 11:00 a 11:30. El tutor
de PTVAL 2 (Pedro) no tiene nada que ver con ella.

Hoy es siempre el próximo miércoles a las 10:00, para no depender del día en que se pasan.
"""

from datetime import datetime, time, timedelta

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.agenda.models import Ejecucion, EstadoEjecucion
from apps.centro import reprografia, servicios
from apps.comun.models import Notificacion, TipoAviso
from apps.tareas.models import PlanB, Tarea
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db

LISTA_DATOS = 'role="list" aria-label="Tu trabajo de reprografía"'


def proximo_miercoles():
    hoy = timezone.localdate()
    return hoy + timedelta(days=(2 - hoy.weekday()) % 7)


MIERCOLES = proximo_miercoles()


def a_las(hora, minuto=0):
    return timezone.make_aware(datetime.combine(MIERCOLES, time(hora, minuto)))


@pytest.fixture(autouse=True)
def hoy_es_miercoles(monkeypatch):
    monkeypatch.setattr(servicios, "hoy", lambda: MIERCOLES)
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(10))


@pytest.fixture
def lucia(datos, client):
    """Lucía, con la sesión abierta en `client`."""
    estudiante = Estudiante.objects.select_related("usuario").get(codigo_estudiante="A01")
    client.force_login(estudiante.usuario)
    return estudiante


@pytest.fixture
def tutora(datos):
    """Ana, la tutora de Lucía, en su propio navegador."""
    navegador = Client()
    navegador.force_login(Usuario.objects.get(username="tutor"))
    return navegador


def poner_trabajo(estudiante, trabajos=("imprimir", "plastificar"), color=True, **cambios):
    datos = {
        "copias": 20,
        "trabajos": list(trabajos),
        "color": color,
        "aula": "Aula 3",
        **cambios,
    }
    return reprografia.crear(
        reprografia.Datos(estudiante, MIERCOLES, time(11), time(11, 30), **datos),
        Usuario.objects.get(username="tutor"),
    )


@pytest.fixture
def trabajo(lucia):
    return poner_trabajo(lucia)


def url(nombre, trabajo, *args):
    return reverse(f"agenda:{nombre}", args=[trabajo.asignacion_id, *args])


def pantalla(client, trabajo):
    respuesta = client.get(url("detalle", trabajo))
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def ejecucion(trabajo):
    return Ejecucion.objects.get(asignacion_id=trabajo.asignacion_id, fecha=MIERCOLES)


def estado_para_el_tutor(tutora):
    """Lo que dice la lista de reprografía del tutor (HU-05-01) del trabajo de Lucía."""
    pagina = tutora.get(reverse("centro:reprografia")).content.decode()
    return next(e for e in ("Sin empezar", "Empezada", "Hecha", "Sin hacer") if e in pagina)


def empezar(client, trabajo):
    return client.post(url("empezar", trabajo))


def hacer_los_pasos(client, trabajo, cuantos=3):
    pasos = list(trabajo.asignacion.tarea.pasos.order_by("orden"))
    assert len(pasos) == 3  # recoger, hacer el trabajo y repartir (HU-05-01)
    for paso in pasos[:cuantos]:
        client.post(url("paso_hecho", trabajo, paso.pk))


# --- 1. En la tarea veo las copias, el tipo de impresión y si se plastifica -------------


def test_pa1_antes_de_empezar_ve_las_copias_el_trabajo_y_el_color(client, trabajo):
    html = pantalla(client, trabajo)
    assert LISTA_DATOS in html
    assert "&nbsp;20 copias</span>" in html
    assert "&nbsp;Imprimir y plastificar, en color</span>" in html
    # En «Hacerla», junto a los pasos y antes de los botones de decidir.
    assert html.index('id="pasos"') < html.index(LISTA_DATOS) < html.index("No puedo hacerla")


def test_pa1_con_la_tarea_en_marcha_lo_sigue_viendo(client, trabajo):
    """Con la tarea empezada solo queda «Hacerla» (modo «pasos»): los datos van ahí."""
    empezar(client, trabajo)
    html = pantalla(client, trabajo)
    assert "ejec--pasos" in html and 'data-titulo="Qué es"' not in html
    assert LISTA_DATOS in html
    assert "&nbsp;20 copias</span>" in html
    assert "&nbsp;Imprimir y plastificar, en color</span>" in html


def test_pa1_fotocopiar_en_blanco_y_negro_y_una_copia(client, lucia):
    trabajo = poner_trabajo(lucia, ["fotocopiar"], False, copias=1)
    html = pantalla(client, trabajo)
    assert "&nbsp;1 copia</span>" in html
    assert "&nbsp;Fotocopiar, en blanco y negro</span>" in html


def test_pa1_si_solo_se_plastifica_no_dice_color(client, lucia):
    trabajo = poner_trabajo(lucia, ["plastificar"], True)
    html = pantalla(client, trabajo)
    assert "&nbsp;Plastificar</span>" in html
    assert "en color" not in html and "blanco y negro" not in html


def test_pa1_las_demas_tareas_no_lo_ensenan(client, trabajo, lucia):
    manos = lucia.asignaciones.get(tarea__nombre="Lavarse las manos")
    html = client.get(reverse("agenda:detalle", args=[manos.pk])).content.decode()
    assert LISTA_DATOS not in html


def test_pa1_escuchar_dice_lo_mismo_que_en_cualquier_tarea(client, trabajo, lucia):
    """El texto de «Escuchar» es el de la agenda (nombre, descripción y pasos): no cambia."""
    t = agenda.tarea_del_dia(lucia, trabajo.asignacion_id)
    assert f'data-texto="{t.texto_para_escuchar}"' in pantalla(client, trabajo)
    assert "20 copias" not in t.texto_para_escuchar and "Aula 3" not in t.texto_para_escuchar


def test_pa1_si_la_cambia_por_una_del_plan_b_ya_no_lo_ensena(client, trabajo):
    musica = Tarea.objects.get(nombre="Escuchar música")
    PlanB.objects.create(tarea=trabajo.asignacion.tarea, alternativa=musica, orden=1)
    client.post(url("no_puedo", trabajo))
    client.post(url("plan_b", trabajo), {"alternativa": musica.pk})
    html = pantalla(client, trabajo)
    assert "Escuchar música" in html
    assert LISTA_DATOS not in html


# --- 2. Veo el aula donde recoger y devolver el material ------------------------------


def test_pa2_ve_el_aula_antes_y_durante(client, trabajo):
    aula = '<span class="visualmente-oculto">Recoge y devuelve el material en: </span>Aula 3'
    assert aula in pantalla(client, trabajo)
    empezar(client, trabajo)
    assert aula in pantalla(client, trabajo)


def test_pa2_el_aula_se_ve_tal_cual_sin_html(client, lucia):
    trabajo = poner_trabajo(lucia, aula="<b>Aula</b> de PTVAL 1")
    html = pantalla(client, trabajo)
    assert "&lt;b&gt;Aula&lt;/b&gt; de PTVAL 1" in html and "<b>Aula</b>" not in html


# --- 3. Marco que no puedo completarlo y mi tutor recibe una alerta ---------------------


def test_pa3_no_puedo_avisa_a_su_tutor(client, trabajo, lucia, tutora):
    assert url("no_puedo", trabajo) in pantalla(client, trabajo)  # «No puedo hacerla»
    respuesta = client.post(url("no_puedo", trabajo))
    assert respuesta.status_code == 302 and respuesta.url == url("detalle", trabajo)

    e = ejecucion(trabajo)
    assert e.estado == EstadoEjecucion.NO_REALIZABLE and e.no_realizable_por == lucia.usuario
    aviso = Notificacion.objects.get(tipo=TipoAviso.PLAN_B)
    assert aviso.destinatario == Usuario.objects.get(username="tutor") == lucia.tutor
    assert aviso.tipo == TipoAviso.PLAN_B and aviso.tarea == trabajo.asignacion.tarea
    assert aviso.mensaje == "Lucía no ha podido hacer «Reprografía» y no tiene plan B."
    assert not Notificacion.objects.filter(destinatario__username="tutor2").exists()
    # La tutora lo ve también en su lista de trabajos (HU-05-01).
    assert estado_para_el_tutor(tutora) == "Sin hacer"
    assert "No se ha podido hacer." in pantalla(client, trabajo)


def test_pa3_tambien_con_la_tarea_en_marcha(client, trabajo, lucia):
    empezar(client, trabajo)
    hacer_los_pasos(client, trabajo, cuantos=1)
    assert url("no_puedo", trabajo) in pantalla(client, trabajo)
    client.post(url("no_puedo", trabajo))
    assert ejecucion(trabajo).estado == EstadoEjecucion.NO_REALIZABLE
    aviso = Notificacion.objects.get(destinatario=lucia.tutor, tipo=TipoAviso.PLAN_B)
    assert aviso.tarea == trabajo.asignacion.tarea


def test_pa3_sin_confirmar_no_avisa(client, trabajo):
    """El GET es la pregunta «¿No puedes hacerla?» (sin JavaScript): aún no cambia nada."""
    respuesta = client.get(url("no_puedo", trabajo))
    assert respuesta.status_code == 200 and "¿No puedes hacerla?" in respuesta.content.decode()
    assert not Ejecucion.objects.filter(asignacion_id=trabajo.asignacion_id).exists()
    assert not Notificacion.objects.filter(tipo=TipoAviso.PLAN_B).exists()


# --- 4. El estado pasa a en curso al empezar y a hecha al terminar ---------------------


def test_pa4_al_empezar_pasa_a_en_curso(client, trabajo, tutora):
    assert estado_para_el_tutor(tutora) == "Sin empezar"
    assert url("empezar", trabajo) in pantalla(client, trabajo)
    assert empezar(client, trabajo).url == url("detalle", trabajo)
    e = ejecucion(trabajo)
    assert e.estado == EstadoEjecucion.EN_CURSO and e.inicio_real == a_las(10)
    assert estado_para_el_tutor(tutora) == "Empezada"


def test_pa4_al_terminar_con_los_tres_pasos_pasa_a_hecha(client, trabajo, tutora, monkeypatch):
    empezar(client, trabajo)
    hacer_los_pasos(client, trabajo)
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(11, 20))
    assert url("terminar", trabajo) in pantalla(client, trabajo)  # «Terminar»
    respuesta = client.post(url("terminar", trabajo))
    # HU-06-01 (decisión 0010): antes del «¡Bravo!», «¿Cómo te has sentido?».
    assert respuesta.url == reverse("seguimiento:emocion_tarea", args=[trabajo.asignacion_id])
    e = ejecucion(trabajo)
    assert e.estado == EstadoEjecucion.HECHA and e.fin_real == a_las(11, 20)
    assert estado_para_el_tutor(tutora) == "Hecha"
    assert not Notificacion.objects.filter(tipo=TipoAviso.PLAN_B).exists()  # nadie


def test_pa4_sin_hacer_los_tres_pasos_no_se_termina(client, trabajo):
    empezar(client, trabajo)
    hacer_los_pasos(client, trabajo, cuantos=2)
    client.post(url("terminar", trabajo))
    assert ejecucion(trabajo).estado == EstadoEjecucion.EN_CURSO
    assert "Te falta 1 paso por hacer." in pantalla(client, trabajo)
