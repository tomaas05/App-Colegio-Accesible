"""HU-06-01 · Expresar cómo me siento (AGENDA-58). Decisión 0010.

Una prueba por cada prueba de aceptación de Jira:
  PA1. Al terminar una actividad puedo elegir una carita o un pictograma.
  PA2. Al terminar el día puedo elegir una carita o un pictograma.
  PA3. Mi elección queda guardada con la fecha y la actividad.
  PA4. Puedo no responder y seguir con mi agenda.
  PA5. La interfaz no emite alertas negativas ni penaliza si decide omitir la respuesta.

Datos de prueba: Lucía (A01) y Hugo (A04), de PTVAL 1 (tutora Ana). Mochila 9:00–9:15 (4
pasos), manos 10:30–10:45 (3 pasos), regar 12:00–12:30 (plan B: «Escuchar música» y «Leer un
cuento») y cuento 17:00–17:30; Lucía, además, «Poner la mesa» 20:00–20:20 (casa). Luis
(profesional) atiende a los dos y Carmen es la familiar de Lucía. Nunca se usa la fecha real:
`DIA` es un día lectivo y las horas se fijan con monkeypatch.
"""

from datetime import datetime, time, timedelta

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.agenda.models import Ejecucion, EstadoEjecucion
from apps.comun.models import Notificacion
from apps.horario import servicios as horario
from apps.seguimiento import emociones
from apps.seguimiento.models import Emocion, EmocionDia, EmocionTarea
from apps.tareas.models import Tarea
from apps.usuarios import bajas
from apps.usuarios.models import Estudiante, Usuario

pytestmark = [pytest.mark.django_db, pytest.mark.pregunta_del_dia]


def proximo_lectivo(dia):
    while dia.weekday() >= 5:
        dia += timedelta(days=1)
    return dia


# Un día lectivo a partir de mañana: lejos del día de los datos de ejemplo (el anterior a hoy).
DIA = proximo_lectivo(timezone.localdate() + timedelta(days=1))


def a_las(hora, minuto=0, dia=None):
    return timezone.make_aware(datetime.combine(dia or DIA, time(hora, minuto)))


@pytest.fixture
def hora(monkeypatch):
    """Fija la hora de la agenda y la del inicio (las dos pantallas de hoy)."""

    def fijar(h, m=0, dia=None):
        momento = a_las(h, m, dia)
        monkeypatch.setattr(agenda, "ahora", lambda: momento)
        monkeypatch.setattr(horario, "ahora", lambda: momento)
        return momento

    return fijar


def estudiante(codigo):
    return Estudiante.objects.select_related("usuario").get(codigo_estudiante=codigo)


@pytest.fixture
def lucia(datos, client):
    e = estudiante("A01")
    client.force_login(e.usuario)
    return e


@pytest.fixture
def hugo(datos, client):
    e = estudiante("A04")
    client.force_login(e.usuario)
    return e


def de(e, nombre):
    return e.asignaciones.get(tarea__nombre=nombre, vigencia_hasta__isnull=True)


def hacer(e, nombre, h, m=1):
    """Empieza la tarea a las h:m, hace sus pasos y la termina (sin pasar por las vistas)."""
    asignacion = de(e, nombre)
    agenda.empezar(e, asignacion.pk, a_las(h, m))
    t = agenda.tarea_del_dia(e, asignacion.pk, a_las(h, m))
    for p in t.pasos:
        agenda.marcar_paso_hecho(e, asignacion.pk, p.paso.pk, a_las(h, m))
    agenda.terminar(e, asignacion.pk, a_las(h, m + 1))
    return asignacion


def terminar(client, e, nombre, h, m=1):
    """Lo mismo, pero terminando con el botón «He terminado» (POST a la agenda)."""
    asignacion = de(e, nombre)
    agenda.empezar(e, asignacion.pk, a_las(h, m))
    t = agenda.tarea_del_dia(e, asignacion.pk, a_las(h, m))
    for p in t.pasos:
        agenda.marcar_paso_hecho(e, asignacion.pk, p.paso.pk, a_las(h, m))
    return asignacion, client.post(reverse("agenda:terminar", args=[asignacion.pk]))


def url_tarea(asignacion):
    return reverse("seguimiento:emocion_tarea", args=[asignacion.pk])


URL_DIA = reverse("seguimiento:emocion_dia")


def ejecucion(asignacion, dia=None):
    return Ejecucion.objects.get(asignacion=asignacion, fecha=dia or DIA)


def sin_lo_de_despues(e, *nombres):
    """Quita tareas de su agenda para que la que se prueba sea la última del día."""
    for nombre in nombres:
        de(e, nombre).delete()


# --- PA1 · Al terminar una actividad, B09 ----------------------------------------------


def test_pa1_al_terminar_sale_como_te_has_sentido(client, lucia, hora):
    hora(10, 33)
    manos, respuesta = terminar(client, lucia, "Lavarse las manos", 10, 31)
    assert respuesta["Location"] == url_tarea(manos)
    html = client.get(url_tarea(manos)).content.decode()
    assert '<h1 id="titulo">¿Cómo te has sentido?</h1>' in html
    assert "Lavarse las manos" in html  # de qué actividad
    # Tres caras con su pictograma de ARASAAC y su palabra, y «No responder».
    for valor, texto in Emocion.choices:
        assert f'name="emocion" value="{valor}"' in html
        assert f"img/pictogramas/{valor}.png" in html and f">{texto}</span>" in html
    assert ">No responder</button>" in html


def test_pa1_elegir_una_cara_la_guarda_y_sigue_al_bravo(client, lucia, hora):
    hora(10, 33)
    manos, _ = terminar(client, lucia, "Lavarse las manos", 10, 31)
    respuesta = client.post(url_tarea(manos), {"emocion": "bien"})
    assert respuesta["Location"] == reverse("agenda:bravo", args=[manos.pk])
    assert ejecucion(manos).emocion.emocion == Emocion.BIEN
    assert "¡Bravo!" in client.get(respuesta["Location"]).content.decode()


def test_pa1_tambien_con_una_actividad_del_plan_b(client, lucia, hora):
    regar = de(lucia, "Regar las plantas")
    musica = Tarea.objects.get(nombre="Escuchar música")
    agenda.no_puedo(lucia, regar.pk, por=lucia.usuario, ahora_=a_las(12, 2))
    agenda.elegir_plan_b(lucia, regar.pk, musica.pk, ahora_=a_las(12, 3))
    hora(12, 6)
    _, respuesta = terminar(client, lucia, "Regar las plantas", 12, 4)
    assert respuesta["Location"] == url_tarea(regar)
    html = client.get(url_tarea(regar)).content.decode()
    assert "Escuchar música" in html and "Regar las plantas" not in html
    client.post(url_tarea(regar), {"emocion": "regular"})
    guardada = EmocionTarea.objects.get(ejecucion__asignacion=regar)
    assert guardada.emocion == Emocion.REGULAR and guardada.actividad == musica


# --- PA2 · Al terminar el día ------------------------------------------------------------


def test_pa2_tras_la_ultima_tarea_sale_como_ha_ido_el_dia(client, hugo, hora):
    hora(17, 3)
    cuento, _ = terminar(client, hugo, "Leer un cuento", 17, 1)
    respuesta = client.post(url_tarea(cuento), {"emocion": "bien"})
    assert respuesta["Location"] == f"{URL_DIA}?bravo={cuento.pk}"
    html = client.get(respuesta["Location"]).content.decode()
    assert '<h1 id="titulo">¿Cómo ha ido el día?</h1>' in html
    dias = ["lunes", "martes", "miércoles", "jueves", "viernes"]
    assert f"Hoy, {dias[DIA.weekday()]} {DIA.day} de " in html  # con la fecha
    respuesta = client.post(respuesta["Location"], {"emocion": "mal"})
    assert respuesta["Location"] == reverse("agenda:bravo", args=[cuento.pk])
    assert EmocionDia.objects.get(estudiante=hugo, fecha=DIA).emocion == Emocion.MAL


def test_pa2_tambien_tras_no_responder_a_la_ultima_tarea(client, hugo, hora):
    hora(17, 3)
    cuento, _ = terminar(client, hugo, "Leer un cuento", 17, 1)
    respuesta = client.post(url_tarea(cuento), {"emocion": emociones.NO_RESPONDER})
    assert respuesta["Location"] == f"{URL_DIA}?bravo={cuento.pk}"


def test_pa2_si_no_termino_la_ultima_sale_al_volver_a_sus_pantallas(client, hugo, hora):
    hora(18, 0)  # todas vencidas: ya no le queda nada por hacer
    respuesta = client.get(reverse("agenda:dia"))
    assert respuesta["Location"] == f"{URL_DIA}?volver=tareas"
    respuesta = client.get(reverse("horario:inicio"))
    assert respuesta["Location"] == URL_DIA
    # Mientras no conteste, sigue saliendo; al contestar, vuelve adonde iba.
    assert client.get(reverse("horario:inicio"))["Location"] == URL_DIA
    respuesta = client.post(f"{URL_DIA}?volver=tareas", {"emocion": "regular"})
    assert respuesta["Location"] == reverse("agenda:dia")
    assert client.get(reverse("agenda:dia")).status_code == 200
    assert client.get(reverse("horario:inicio")).status_code == 200


def test_pa2_mientras_le_queden_tareas_no_se_pregunta(client, hugo, hora):
    hora(12, 40)
    hacer(hugo, "Lavarse las manos", 10, 31)
    assert client.get(reverse("agenda:dia")).status_code == 200
    # Ni entrando a mano: vuelve al inicio sin preguntar.
    assert client.get(URL_DIA)["Location"] == reverse("horario:inicio")
    assert client.post(URL_DIA, {"emocion": "bien"})["Location"] == reverse("horario:inicio")
    assert not EmocionDia.objects.filter(fecha=DIA).exists()


def test_pa2_con_un_plan_b_por_elegir_el_dia_no_ha_acabado(hugo, hora):
    sin_lo_de_despues(hugo, "Leer un cuento")
    regar = de(hugo, "Regar las plantas")
    agenda.no_puedo(hugo, regar.pk, por=hugo.usuario, ahora_=a_las(12, 5))
    assert not emociones.dia_acabado(hugo, hora(12, 10))  # puede elegir otra cosa
    assert emociones.dia_acabado(hugo, hora(12, 31))  # ya no le da tiempo


@pytest.mark.parametrize("cuando", ["sabado", "sin_tareas"])
def test_pa2_los_fines_de_semana_y_los_dias_sin_tareas_no_se_pregunta(client, hugo, hora, cuando):
    if cuando == "sabado":
        hora(18, 0, dia=DIA + timedelta(days=5 - DIA.weekday()))
    else:
        hugo.asignaciones.all().delete()
        hora(18, 0)
    assert client.get(reverse("agenda:dia")).status_code == 200
    assert client.get(reverse("horario:inicio")).status_code == 200
    assert client.get(URL_DIA)["Location"] == reverse("horario:inicio")


# --- PA3 · Queda guardada con la fecha y la actividad -----------------------------------


def test_pa3_se_guarda_la_fecha_la_actividad_y_cuando(client, hugo, hora):
    momento = hora(17, 3)
    cuento, _ = terminar(client, hugo, "Leer un cuento", 17, 1)
    client.post(url_tarea(cuento), {"emocion": "regular"})
    client.post(f"{URL_DIA}?bravo={cuento.pk}", {"emocion": "bien"})
    de_la_tarea = EmocionTarea.objects.get(ejecucion__fecha=DIA)
    assert de_la_tarea.ejecucion.fecha == DIA and de_la_tarea.actividad.nombre == "Leer un cuento"
    assert de_la_tarea.registrada_el == momento
    del_dia = EmocionDia.objects.get(estudiante=hugo, fecha=DIA)
    assert del_dia.fecha == DIA and del_dia.emocion == Emocion.BIEN
    assert del_dia.registrada_el == momento


# --- PA4 y PA5 · No responder, sin alertas ni penalización ------------------------------


def test_pa4_no_responder_no_guarda_nada_ni_avisa_y_sigue(client, lucia, hora):
    hora(10, 33)
    avisos = Notificacion.objects.count()
    manos, _ = terminar(client, lucia, "Lavarse las manos", 10, 31)
    respuesta = client.post(url_tarea(manos), {"emocion": emociones.NO_RESPONDER})
    assert respuesta["Location"] == reverse("agenda:bravo", args=[manos.pk])
    assert not EmocionTarea.objects.filter(ejecucion__fecha=DIA).exists()
    assert Notificacion.objects.count() == avisos
    # Ya no se le vuelve a preguntar por esa tarea.
    assert client.get(url_tarea(manos))["Location"] == reverse("agenda:bravo", args=[manos.pk])


def test_pa4_no_responder_al_dia_no_guarda_nada_y_no_se_vuelve_a_preguntar(client, hugo, hora):
    hora(18, 0)
    avisos = Notificacion.objects.count()
    respuesta = client.post(f"{URL_DIA}?volver=tareas", {"emocion": emociones.NO_RESPONDER})
    assert respuesta["Location"] == reverse("agenda:dia")
    assert not EmocionDia.objects.filter(fecha=DIA).exists()
    assert Notificacion.objects.count() == avisos
    assert client.get(reverse("agenda:dia")).status_code == 200
    assert client.get(reverse("horario:inicio")).status_code == 200


def test_pa4_una_respuesta_que_no_es_una_cara_es_como_no_responder(client, lucia, hora):
    hora(10, 33)
    manos, _ = terminar(client, lucia, "Lavarse las manos", 10, 31)
    respuesta = client.post(url_tarea(manos), {"emocion": "feliz"})
    assert respuesta["Location"] == reverse("agenda:bravo", args=[manos.pk])
    assert not EmocionTarea.objects.filter(ejecucion__fecha=DIA).exists()


def test_pa5_sin_preguntas_de_seguro_ni_avisos_en_la_pantalla(client, lucia, hora):
    hora(10, 33)
    manos, _ = terminar(client, lucia, "Lavarse las manos", 10, 31)
    html = client.get(url_tarea(manos)).content.decode()
    contenido = html.split('<main id="contenido"', 1)[1].split("</main>", 1)[0]
    for prohibido in ("¿Seguro", "<dialog", 'role="alert"', "error", "aviso"):
        assert prohibido not in contenido
    # Como en el boceto, sin botón de volver: «No responder» es la salida.
    assert "volver-picto" not in contenido


# --- Seguridad: lo de otro, dos veces, adultos ------------------------------------------


def test_no_se_contesta_por_la_tarea_de_otro(client, lucia, hora):
    hora(10, 33)
    mateo = estudiante("A02")
    manos_de_mateo = hacer(mateo, "Lavarse las manos", 10, 31)
    assert client.get(url_tarea(manos_de_mateo)).status_code == 404
    assert client.post(url_tarea(manos_de_mateo), {"emocion": "mal"}).status_code == 404
    assert not EmocionTarea.objects.filter(ejecucion__fecha=DIA).exists()
    assert client.get(reverse("seguimiento:emocion_tarea", args=[999999])).status_code == 404


def test_una_tarea_sin_terminar_vuelve_a_la_tarea(client, lucia, hora):
    hora(10, 33)
    manos = de(lucia, "Lavarse las manos")
    respuesta = client.post(url_tarea(manos), {"emocion": "bien"})
    assert respuesta["Location"] == reverse("agenda:detalle", args=[manos.pk])
    assert not EmocionTarea.objects.filter(ejecucion__fecha=DIA).exists()


def test_cada_tarea_y_cada_dia_se_contestan_una_sola_vez(client, hugo, hora):
    hora(17, 3)
    cuento, _ = terminar(client, hugo, "Leer un cuento", 17, 1)
    client.post(url_tarea(cuento), {"emocion": "bien"})
    client.post(url_tarea(cuento), {"emocion": "mal"})
    assert EmocionTarea.objects.get(ejecucion__fecha=DIA).emocion == Emocion.BIEN
    client.post(URL_DIA, {"emocion": "regular"})
    respuesta = client.post(URL_DIA, {"emocion": "mal"})
    assert respuesta["Location"] == reverse("horario:inicio")
    assert EmocionDia.objects.get(fecha=DIA).emocion == Emocion.REGULAR
    assert client.get(URL_DIA)["Location"] == reverse("horario:inicio")


@pytest.mark.parametrize("usuario", ["admin", "tutor", "profesional", "familiar"])
def test_un_adulto_no_entra_en_estas_pantallas(client, datos, hora, usuario):
    hora(10, 33)
    client.force_login(Usuario.objects.get(username=usuario))
    manos = de(estudiante("A01"), "Lavarse las manos")
    assert client.get(url_tarea(manos)).status_code == 403
    assert client.post(url_tarea(manos), {"emocion": "bien"}).status_code == 403
    assert client.get(URL_DIA).status_code == 403
    assert client.post(URL_DIA, {"emocion": "bien"}).status_code == 403


def test_sin_sesion_lleva_a_la_entrada(client, datos):
    manos = de(estudiante("A01"), "Lavarse las manos")
    assert client.get(url_tarea(manos)).status_code == 302
    assert client.get(URL_DIA).status_code == 302
    assert not EmocionTarea.objects.filter(ejecucion__fecha=DIA).exists()


# --- Quién lo ve: el seguimiento de hoy y el día del familiar ---------------------------


def un_dia_contestado():
    """Hugo, en DIA: mochila Bien, manos sin contestar, regar con plan B (música) Regular
    y el día Mal; Lucía, mochila Mal."""
    lucia, hugo = estudiante("A01"), estudiante("A04")
    mochila = hacer(hugo, "Preparar la mochila", 9)
    hacer(hugo, "Lavarse las manos", 10, 31)
    regar = de(hugo, "Regar las plantas")
    agenda.no_puedo(hugo, regar.pk, por=hugo.usuario, ahora_=a_las(12, 1))
    agenda.elegir_plan_b(
        hugo, regar.pk, Tarea.objects.get(nombre="Escuchar música").pk, a_las(12, 2)
    )
    hacer(hugo, "Regar las plantas", 12, 3)
    hacer(hugo, "Leer un cuento", 17, 1)
    emociones.guardar_de_la_tarea(ejecucion(mochila), "bien", a_las(9, 3))
    emociones.guardar_de_la_tarea(ejecucion(regar), "regular", a_las(12, 5))
    EmocionDia.objects.create(estudiante=hugo, fecha=DIA, emocion="mal", registrada_el=a_las(17, 3))
    emociones.guardar_de_la_tarea(
        ejecucion(hacer(lucia, "Preparar la mochila", 9)), "mal", a_las(9, 3)
    )


def tarjeta(html, nombre):
    """La tarjeta de un estudiante en el seguimiento de hoy."""
    return html.split(nombre, 1)[1].split('<li class="seg-est', 1)[0]


@pytest.mark.parametrize("usuario", ["tutor", "profesional"])
def test_el_seguimiento_de_hoy_dice_como_se_ha_sentido(client, datos, hora, usuario):
    un_dia_contestado()
    hora(17, 40)
    client.force_login(Usuario.objects.get(username=usuario))
    html = client.get(reverse("seguimiento:hoy")).content.decode()
    hugo = tarjeta(html, "Hugo Romero")
    assert "Cómo se ha sentido" in hugo
    assert "el día, <b>mal</b>" in hugo  # plegado, a la vista
    assert "Preparar la mochila: <b>Bien</b>" in hugo
    assert "Lavarse las manos: <b>Sin contestar</b>" in hugo
    assert "Escuchar música: <b>Regular</b>" in hugo  # la del plan B
    assert "Leer un cuento: <b>Sin contestar</b>" in hugo
    assert "img/pictogramas/mal.png" in hugo and "sentir-linea--sin" in hugo


def test_el_dia_sin_contestar_sale_cuando_ya_no_le_queda_nada(client, datos, hora):
    hacer(estudiante("A04"), "Preparar la mochila", 9)
    client.force_login(Usuario.objects.get(username="tutor"))
    hora(12, 40)  # aún le queda el cuento
    hugo = tarjeta(client.get(reverse("seguimiento:hoy")).content.decode(), "Hugo Romero")
    assert "Preparar la mochila: <b>Sin contestar</b>" in hugo and "el día," not in hugo
    hora(18, 0)
    hugo = tarjeta(client.get(reverse("seguimiento:hoy")).content.decode(), "Hugo Romero")
    assert "el día, <b>sin contestar</b>" in hugo


def test_cada_adulto_ve_solo_lo_de_los_suyos(client, datos, hora):
    un_dia_contestado()
    hora(17, 40)
    client.force_login(Usuario.objects.get(username="tutor2"))  # PTVAL 2
    html = client.get(reverse("seguimiento:hoy")).content.decode()
    assert "Hugo" not in html and "Lucía" not in html and "el día, <b>mal</b>" not in html
    # El profesional, solo a los que atiende (Lucía y Hugo): Mateo no sale.
    client.force_login(Usuario.objects.get(username="profesional"))
    html = client.get(reverse("seguimiento:hoy")).content.decode()
    assert "Lucía" in html and "Hugo" in html and "Mateo" not in html
    # Un familiar no ve el seguimiento ni el día de quien no es suyo.
    client.force_login(Usuario.objects.get(username="familiar2"))
    assert client.get(reverse("seguimiento:hoy")).status_code == 403
    assert client.get(reverse("seguimiento:dia", args=["A01"])).status_code == 404


def test_el_familiar_ve_como_se_ha_sentido_en_su_dia(client, datos):
    """Con los datos de ejemplo: el último día lectivo, Lucía dijo «Bien» en la mochila, no
    contestó en «Regar las plantas» y el día fue «Regular»."""
    anterior = EmocionDia.objects.get(estudiante__codigo_estudiante="A01").fecha
    client.force_login(Usuario.objects.get(username="familiar"))
    url = reverse("seguimiento:dia", args=["A01"]) + f"?dia={anterior.isoformat()}"
    html = client.get(url).content.decode()
    parte = html.split('id="dia-sentir-t"', 1)[1].split("</section>", 1)[0]
    assert ">Cómo se ha sentido</h2>" in parte
    assert "El día: <b>Regular</b>" in parte
    assert "Preparar la mochila: <b>Bien</b>" in parte
    assert "Regar las plantas: <b>Sin contestar</b>" in parte
    # Un día sin nada, con su frase (sin «Sin contestar» inventados).
    sabado = DIA + timedelta(days=5 - DIA.weekday())
    html = client.get(reverse("seguimiento:dia", args=["A01"]) + f"?dia={sabado}").content.decode()
    parte = html.split('id="dia-sentir-t"', 1)[1].split("</section>", 1)[0]
    assert "Los sábados y los domingos no se le pregunta." in parte


# --- Al eliminar al estudiante se borran sus emociones ---------------------------------


def test_al_eliminar_al_estudiante_se_borran_sus_emociones(datos):
    hugo = estudiante("A04")
    assert EmocionTarea.objects.filter(ejecucion__asignacion__estudiante=hugo).count() == 2
    assert EmocionDia.objects.filter(estudiante=hugo).count() == 1
    baja = bajas.baja_de(hugo.usuario, Usuario.objects.get(username="admin"))
    assert "sus emociones: 3 veces ha dicho cómo se sentía" in baja.se_borra
    bajas.eliminar(hugo.usuario)
    assert not EmocionTarea.objects.filter(ejecucion__asignacion__estudiante_id=hugo.pk).exists()
    assert not EmocionDia.objects.filter(estudiante_id=hugo.pk).exists()
    # Las de Lucía siguen.
    assert EmocionDia.objects.filter(estudiante__codigo_estudiante="A01").exists()


# --- Datos de prueba -------------------------------------------------------------------


def test_datos_de_ejemplo_del_ultimo_dia_lectivo(datos):
    anterior = timezone.localdate() - timedelta(days=1)
    while anterior.weekday() >= 5:
        anterior -= timedelta(days=1)
    lucia, hugo = estudiante("A01"), estudiante("A04")
    assert EmocionDia.objects.get(estudiante=lucia).fecha == anterior
    assert EmocionDia.objects.get(estudiante=hugo, fecha=anterior).emocion == Emocion.BIEN
    sentir = emociones.de_un_dia(hugo, anterior, timezone.localdate())
    assert [(r.que, r.texto) for r in sentir.tareas] == [
        ("Preparar la mochila", "Bien"),
        ("Lavarse las manos", "Sin contestar"),
        ("Escuchar música", "Regular"),  # hecha con plan B
    ]


def test_datos_de_hoy_con_tarea_ahora(datos):
    call_command("cargar_datos_prueba", "--tarea-ahora", verbosity=0)
    hoy = timezone.localdate()
    hugo = estudiante("A04")
    hechas = EmocionTarea.objects.filter(ejecucion__fecha=hoy)
    assert hechas.filter(ejecucion__asignacion__estudiante=hugo).count() == 2
    assert hechas.filter(ejecucion__asignacion__estudiante__codigo_estudiante="A01").count() == 1
    assert not EmocionDia.objects.filter(fecha=hoy).exists()  # aún les quedan tareas
    sin_contestar = Ejecucion.objects.filter(
        fecha=hoy, asignacion__estudiante=hugo, estado=EstadoEjecucion.HECHA, emocion__isnull=True
    )
    assert sin_contestar.count() == 1
