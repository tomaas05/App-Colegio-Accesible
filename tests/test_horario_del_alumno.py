"""El alumno rellena su horario del día (sesión con la profesora del 03/12, decisión 0009).

Reglas: la jornada es de 9:30 a 14:30; nada se solapa (ni con lo suyo ni con las tareas que le
pone un adulto, que mandan); solo se ofrecen las duraciones que caben; se cambia y se quita
(preguntando con botones que dicen lo que hacen); el alumno solo toca lo suyo de hoy y el tutor
lo ve, solo para mirar, desde el seguimiento. Las pruebas en navegador están en
tests/e2e/test_agenda_del_alumno.py.

Datos de prueba: Lucía (A01) tiene, dentro de la jornada, «Lavarse las manos» de 10:30 a 10:45
y «Regar las plantas» de 12:00 a 12:30. Su horario está vacío.
"""

from datetime import datetime, time, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.horario import del_alumno
from apps.horario import servicios as horario
from apps.horario.models import ActividadDelDia, Asignatura, TipoAsignatura
from apps.perfil.models import HorarioDelDia
from apps.tareas.models import Asignacion, ExcepcionAsignacion, Tarea, TipoExcepcion
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db

HOY = timezone.localdate()
# Un día lectivo (si las pruebas corren en fin de semana, el lunes que viene).
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)
MI_HORARIO = reverse("horario:mi_horario")


def a_las(hora, minuto=0, dia=DIA):
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


@pytest.fixture
def lucia(datos, client, monkeypatch):
    """Lucía, con sesión, un día lectivo a las 10:00 (también para la agenda y el seguimiento,
    que usan agenda.ahora: si no, en fin de semana el seguimiento sería el del sábado)."""
    monkeypatch.setattr(horario, "ahora", lambda: a_las(10, 0))
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(10, 0))
    est = Estudiante.objects.get(codigo_estudiante="A01")
    client.force_login(est.usuario)
    return est


def actividad(nombre="Recreo"):
    return Asignatura.objects.get(nombre=nombre)


def poner(est, inicio, minutos, nombre="Recreo", fecha=DIA):
    return del_alumno.poner(est, fecha, actividad(nombre), inicio, minutos)


def de(est):
    """Las actividades de un alumno (Mateo ya trae las suyas en los datos de prueba)."""
    return ActividadDelDia.objects.filter(estudiante=est)


def textos(opciones):
    return [d.texto for d in opciones]


# --- El catálogo -----------------------------------------------------------------------


def test_el_catalogo_tiene_asignaturas_y_actividades_del_colegio(datos):
    tipos = set(Asignatura.objects.values_list("tipo", flat=True))
    assert {TipoAsignatura.ASIGNATURA, TipoAsignatura.TALLER, TipoAsignatura.ACTIVIDAD} <= tipos
    for nombre in ("Recreo", "Logopedia", "Asamblea", "Almuerzo"):
        a = Asignatura.objects.get(nombre=nombre)
        assert a.imagen and a.descripcion_imagen  # con su pictograma


def test_el_catalogo_se_puede_cargar_otra_vez_sin_repetir(datos):
    from django.core.management import call_command

    antes = Asignatura.objects.count()
    call_command("cargar_actividades_colegio", verbosity=0)
    assert Asignatura.objects.count() == antes


# --- Huecos y duraciones -----------------------------------------------------------------


def test_con_el_horario_vacio_los_huecos_son_lo_que_dejan_las_tareas(lucia):
    huecos = [
        (b.inicio, b.fin) for b in del_alumno.bloques_del_dia(lucia, DIA) if b.tipo == "hueco"
    ]
    assert huecos == [
        (time(9, 30), time(10, 30)),
        (time(10, 45), time(12, 0)),
        (time(12, 30), time(14, 30)),
    ]


def test_las_duraciones_van_de_media_en_media_hora_hasta_la_siguiente(lucia):
    # De 9:30 a 10:30 («Lavarse las manos»): media hora o una hora.
    assert textos(del_alumno.duraciones(lucia, DIA, time(9, 30))) == ["30 minutos", "1 hora"]


def test_si_sobra_un_trozo_se_ofrece_hasta_la_hora_de_la_siguiente(lucia):
    # De 10:45 a 12:00 («Regar las plantas»): 30 min, 1 h y «Hasta las 12:00».
    opciones = del_alumno.duraciones(lucia, DIA, time(10, 45))
    assert textos(opciones) == ["30 minutos", "1 hora", "Hasta las 12:00"]
    assert opciones[-1].minutos == 75 and opciones[-1].detalle == "1 hora y 15 minutos"


def test_ninguna_duracion_pasa_de_las_1430(lucia):
    opciones = del_alumno.duraciones(lucia, DIA, time(12, 30))
    assert textos(opciones) == ["30 minutos", "1 hora", "1 hora y media", "2 horas"]
    assert max(d.fin for d in opciones) == time(14, 30)
    assert del_alumno.duraciones(lucia, DIA, time(14, 30)) == []


def test_las_duraciones_no_se_montan_sobre_otra_actividad(lucia):
    # Una suya de 13:30 a 14:30 (puesta antes y quitada la de 12:30, por ejemplo).
    ActividadDelDia.objects.create(
        estudiante=lucia,
        fecha=DIA,
        asignatura=actividad(),
        hora_inicio=time(13, 30),
        hora_fin=time(14, 30),
    )
    assert textos(del_alumno.duraciones(lucia, DIA, time(12, 30))) == ["30 minutos", "1 hora"]


def test_los_textos_de_las_duraciones():
    assert [del_alumno.texto_duracion(m) for m in (15, 30, 60, 90, 120, 150, 75)] == [
        "15 minutos",
        "30 minutos",
        "1 hora",
        "1 hora y media",
        "2 horas",
        "2 horas y media",
        "1 hora y 15 minutos",
    ]


# --- Poner: sin solapes y dentro de la jornada -------------------------------------------


def test_poner_una_actividad_en_un_hueco(lucia):
    a = poner(lucia, time(9, 30), 60)
    assert (a.hora_inicio, a.hora_fin, a.fecha) == (time(9, 30), time(10, 30), DIA)
    huecos = [b.inicio for b in del_alumno.bloques_del_dia(lucia, DIA) if b.tipo == "hueco"]
    assert time(9, 30) not in huecos


def test_no_se_puede_poner_encima_de_una_tarea_del_tutor(lucia):
    with pytest.raises(horario.ErrorDeHorario, match="Lavarse las manos"):
        poner(lucia, time(9, 30), 90)  # hasta las 11:00, encima de las 10:30
    assert not de(lucia).exists()


def test_no_se_puede_poner_encima_de_otra_actividad_suya(lucia):
    poner(lucia, time(12, 30), 60)
    with pytest.raises(horario.ErrorDeHorario):
        poner(lucia, time(12, 30), 30)  # ese hueco ya no existe
    assert de(lucia).count() == 1


def test_no_se_puede_pasar_de_las_1430(lucia):
    poner(lucia, time(12, 30), 60)
    with pytest.raises(horario.ErrorDeHorario, match="14:30"):
        poner(lucia, time(13, 30), 90)


def test_solo_se_empieza_donde_empieza_un_hueco(lucia):
    with pytest.raises(horario.ErrorDeHorario, match="no está libre"):
        poner(lucia, time(10, 0), 30)  # 10:00 está dentro del hueco de 9:30


def test_la_base_de_datos_tampoco_deja_salirse_de_la_jornada(lucia):
    with pytest.raises(IntegrityError), transaction.atomic():
        ActividadDelDia.objects.create(
            estudiante=lucia,
            fecha=DIA,
            asignatura=actividad(),
            hora_inicio=time(14, 0),
            hora_fin=time(15, 0),
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        ActividadDelDia.objects.create(
            estudiante=lucia,
            fecha=DIA,
            asignatura=actividad(),
            hora_inicio=time(9, 0),
            hora_fin=time(10, 0),
        )


# --- Las tareas del tutor mandan (decisión 0009) -----------------------------------------


def nueva_tarea_del_tutor(est, inicio, fin):
    tarea = Tarea.objects.get(nombre="Escuchar música")
    return Asignacion.objects.create(
        tarea=tarea,
        estudiante=est,
        asignado_por=Usuario.objects.get(username="tutor"),
        hora_inicio=inicio,
        hora_fin=fin,
        dias_semana=[DIA.isoweekday()],
        vigencia_desde=DIA,
        vigencia_hasta=DIA,
    )


def test_una_tarea_puesta_despues_parte_la_actividad_sin_solaparse(lucia):
    poner(lucia, time(12, 30), 120, "Plástica")  # 12:30 a 14:30
    nueva_tarea_del_tutor(lucia, time(13, 0), time(13, 30))
    bloques = [(b.tipo, b.nombre, b.inicio, b.fin) for b in del_alumno.bloques_del_dia(lucia, DIA)][
        -3:
    ]
    assert bloques == [
        ("actividad", "Plástica", time(12, 30), time(13, 0)),
        ("tarea", "Escuchar música", time(13, 0), time(13, 30)),
        ("actividad", "Plástica", time(13, 30), time(14, 30)),
    ]
    todos = del_alumno.bloques_del_dia(lucia, DIA)
    for a, b in zip(todos, todos[1:], strict=False):
        assert a.fin <= b.inicio  # nada se monta


def test_si_cancelan_esa_tarea_la_actividad_vuelve_entera(lucia):
    poner(lucia, time(12, 30), 120, "Plástica")
    asignacion = nueva_tarea_del_tutor(lucia, time(13, 0), time(13, 30))
    ExcepcionAsignacion.objects.create(
        asignacion=asignacion,
        fecha=DIA,
        tipo=TipoExcepcion.CANCELADA,
        creada_por=Usuario.objects.get(username="tutor"),
    )
    plastica = [b for b in del_alumno.bloques_del_dia(lucia, DIA) if b.nombre == "Plástica"]
    assert [(b.inicio, b.fin, b.partida) for b in plastica] == [(time(12, 30), time(14, 30), False)]


def test_las_tareas_fuera_de_la_jornada_no_salen_en_mi_horario(lucia):
    nombres = [b.nombre for b in del_alumno.bloques_del_dia(lucia, DIA)]
    assert "Preparar la mochila" not in nombres  # de 9:00 a 9:15
    assert "Leer un cuento" not in nombres  # a las 17:00
    assert "Lavarse las manos" in nombres and "Regar las plantas" in nombres


# --- Las pantallas del alumno -------------------------------------------------------------


def test_mi_horario_de_hoy_ensena_los_huecos_para_poner_algo(client, lucia):
    html = client.get(MI_HORARIO).content.decode()
    for inicio in ("09:30", "10:45", "12:30"):
        assert f"{reverse('horario:poner')}?inicio={inicio}" in html
    assert "Poner algo" in html
    assert "Lavarse las manos" in html and "Tarea" in html  # la tarea, con su marca


def test_poner_algo_paso_a_paso(client, lucia):
    catalogo = client.get(reverse("horario:poner"), {"inicio": "09:30"}).content.decode()
    assert "Recreo" in catalogo and "Matemáticas" in catalogo
    recreo = actividad()
    tiempos = client.get(
        reverse("horario:poner_tiempo"), {"inicio": "09:30", "actividad": recreo.pk}
    ).content.decode()
    assert "30 minutos" in tiempos and "1 hora" in tiempos and "1 hora y media" not in tiempos
    respuesta = client.post(
        reverse("horario:poner_tiempo"),
        {"inicio": "09:30", "actividad": recreo.pk, "minutos": 60},
    )
    puesta = de(lucia).get()
    assert respuesta.status_code == 302
    assert respuesta["Location"] == f"{MI_HORARIO}?puesta={puesta.pk}"
    html = client.get(respuesta["Location"]).content.decode()
    assert "Puesta: Recreo, de 09:30 a 10:30." in html
    assert reverse("horario:actividad", args=[puesta.pk]) in html


def test_el_buscador_del_catalogo_no_mira_tildes(client, lucia):
    html = client.get(reverse("horario:poner"), {"inicio": "09:30", "q": "musica"}).content
    html = html.decode()
    assert "Música" in html and "Recreo" not in html


def test_el_buscador_esta_a_la_vista_y_no_pierde_el_hueco(client, lucia):
    """Petición del 03/12: a la vista (sin plegar), una sola palabra «Buscar» y fácil."""
    url = reverse("horario:poner")
    html = client.get(url, {"inicio": "09:30"}).content.decode()
    buscador = html.split('role="search"')[1].split("</form>")[0]
    assert "<details" not in html.split("<main")[1]  # nada que desplegar
    # Solo se ve una vez «Buscar», en el botón; la caja se llama «Nombre de la actividad».
    assert buscador.count("Buscar</") == 1 and "Buscar</button>" in buscador
    assert "Nombre de la actividad</label>" in buscador
    assert 'name="inicio" value="09:30"' in buscador  # al buscar, sigue en el mismo hueco
    assert "Ver todas" not in buscador
    # Con algo buscado: «Ver todas» vuelve a la lista entera del mismo hueco.
    html = client.get(url, {"inicio": "09:30", "q": "musica"}).content.decode()
    assert f'href="{url}?inicio=09:30"' in html and "Ver todas" in html
    assert "1 actividad para «musica»." in html
    # Si no hay ninguna, se dice y se puede volver a verlas todas.
    html = client.get(url, {"inicio": "09:30", "q": "zzz"}).content.decode()
    assert "No hay ninguna que se llame «zzz»." in html and "Ver todas" in html


def test_si_se_monta_no_se_guarda_y_se_dice_por_que(client, lucia):
    respuesta = client.post(
        reverse("horario:poner_tiempo"),
        {"inicio": "09:30", "actividad": actividad().pk, "minutos": 90},
    )
    assert respuesta.status_code == 400
    assert "Lavarse las manos" in respuesta.content.decode()
    assert not de(lucia).exists()


def test_si_pasa_de_las_1430_no_se_guarda(client, lucia):
    respuesta = client.post(
        reverse("horario:poner_tiempo"),
        {"inicio": "12:30", "actividad": actividad().pk, "minutos": 150},
    )
    assert respuesta.status_code == 400
    assert "14:30" in respuesta.content.decode()


def test_un_hueco_que_no_existe_vuelve_a_mi_horario(client, lucia):
    assert client.get(reverse("horario:poner"), {"inicio": "10:00"})["Location"] == MI_HORARIO
    assert client.get(reverse("horario:poner"), {"inicio": "18:00"})["Location"] == MI_HORARIO


def test_cambiar_el_tiempo_solo_ofrece_lo_que_cabe(client, lucia):
    a = poner(lucia, time(12, 30), 60)
    url = reverse("horario:cambiar_tiempo", args=[a.pk])
    html = client.get(url).content.decode()
    assert "2 horas" in html and "2 horas y media" not in html
    assert "(el que tiene ahora)" in html
    assert client.post(url, {"minutos": 120}).status_code == 302
    a.refresh_from_db()
    assert a.hora_fin == time(14, 30)
    assert client.post(url, {"minutos": 150}).status_code == 400


def test_cambiar_por_otra_actividad_a_las_mismas_horas(client, lucia):
    a = poner(lucia, time(9, 30), 60)
    url = reverse("horario:cambiar_actividad", args=[a.pk])
    lista = client.get(url).content.decode().split('id="actividades"')[1]
    assert "Recreo" not in lista and "Biblioteca" in lista
    respuesta = client.post(url, {"actividad": actividad("Biblioteca").pk})
    assert respuesta.status_code == 302
    a.refresh_from_db()
    assert (a.asignatura.nombre, a.hora_inicio, a.hora_fin) == (
        "Biblioteca",
        time(9, 30),
        time(10, 30),
    )


def test_quitar_pregunta_con_botones_que_dicen_lo_que_hacen(client, lucia):
    a = poner(lucia, time(9, 30), 60, "Música")
    for url in (
        reverse("horario:actividad", args=[a.pk]),
        reverse("horario:quitar_actividad", args=[a.pk]),
    ):
        html = client.get(url).content.decode()
        assert "Quitar Música" in html and "Dejarla" in html
        assert ">Sí<" not in html and ">No<" not in html
    respuesta = client.post(reverse("horario:quitar_actividad", args=[a.pk]))
    assert respuesta.status_code == 302 and not de(lucia).exists()
    assert "Quitada: Música." in client.get(MI_HORARIO).content.decode()


# --- Permisos -----------------------------------------------------------------------------


def test_un_alumno_no_toca_las_actividades_de_otro(client, lucia):
    de_mateo = de(Estudiante.objects.get(codigo_estudiante="A02")).first()  # datos de prueba
    for nombre in ("actividad", "cambiar_tiempo", "cambiar_actividad", "quitar_actividad"):
        assert client.get(reverse(f"horario:{nombre}", args=[de_mateo.pk])).status_code == 404
    assert client.post(reverse("horario:quitar_actividad", args=[de_mateo.pk])).status_code == 404
    assert ActividadDelDia.objects.filter(pk=de_mateo.pk).exists()


def test_lo_de_otro_dia_no_se_cambia(client, lucia):
    ayer = DIA - timedelta(days=1)
    vieja = poner(lucia, time(9, 30), 60, fecha=ayer)
    assert client.get(reverse("horario:actividad", args=[vieja.pk])).status_code == 404
    assert client.post(reverse("horario:quitar_actividad", args=[vieja.pk])).status_code == 404


def test_un_adulto_no_entra_en_las_pantallas_del_alumno(client, datos):
    client.force_login(Usuario.objects.get(username="tutor"))
    respuesta = client.get(reverse("horario:poner"), {"inicio": "09:30"})
    assert respuesta.status_code in (302, 403)


def test_si_el_tutor_pone_el_horario_de_clase_no_se_rellena(client, lucia):
    lucia.perfil.horario_del_dia = HorarioDelDia.CLASE
    lucia.perfil.save()
    html = client.get(MI_HORARIO).content.decode()
    assert "Poner algo" not in html
    assert client.get(reverse("horario:poner"), {"inicio": "09:30"}).status_code == 403


def test_en_fin_de_semana_no_se_rellena(client, lucia, monkeypatch):
    sabado = DIA + timedelta(days=(5 - DIA.weekday()))
    monkeypatch.setattr(horario, "ahora", lambda: a_las(10, 0, sabado))
    assert client.get(reverse("horario:poner"), {"inicio": "09:30"}).status_code == 404


def test_un_dia_que_ya_ha_pasado_solo_se_mira(client, lucia, monkeypatch):
    # Hace falta un día lectivo antes en la misma semana: si DIA es lunes, hoy es el martes.
    hoy = DIA if DIA.weekday() > 0 else DIA + timedelta(days=1)
    monkeypatch.setattr(horario, "ahora", lambda: a_las(10, 0, hoy))
    ayer = hoy - timedelta(days=1)
    poner(lucia, time(9, 30), 60, "Biblioteca", fecha=ayer)
    html = client.get(MI_HORARIO, {"dia": ayer.isoweekday()}).content.decode()
    assert "Biblioteca" in html
    assert "Poner algo" not in html and reverse("horario:poner") not in html


def test_un_dia_que_aun_no_ha_llegado_se_rellena_ese_dia(client, lucia, monkeypatch):
    # Hace falta un día lectivo después en la misma semana: si DIA es viernes, hoy es el jueves.
    hoy = DIA if DIA.weekday() < 4 else DIA - timedelta(days=1)
    monkeypatch.setattr(horario, "ahora", lambda: a_las(10, 0, hoy))
    html = client.get(MI_HORARIO, {"dia": hoy.isoweekday() + 1}).content.decode()
    assert "Aún no ha llegado" in html and "Poner algo" not in html


# --- El tutor lo ve en el seguimiento -----------------------------------------------------


def entrar(client, usuario):
    client.force_login(Usuario.objects.get(username=usuario))
    return client


def test_el_tutor_ve_el_horario_de_su_alumno(client, lucia):
    poner(lucia, time(9, 30), 60, "Logopedia", fecha=DIA)
    html = entrar(client, "tutor").get(reverse("horario:del_alumno", args=["A01"]))
    html = html.content.decode()
    assert "Logopedia" in html and "La ha puesto Lucía" in html
    assert "Lavarse las manos" in html and "Sin rellenar" in html
    seguimiento = client.get(reverse("seguimiento:hoy")).content.decode()
    assert reverse("horario:del_alumno", args=["A01"]) in seguimiento
    assert "1 actividad" in seguimiento


def test_otro_tutor_o_un_familiar_no_lo_ven(client, lucia):
    url = reverse("horario:del_alumno", args=["A01"])
    assert entrar(client, "tutor2").get(url).status_code == 404
    assert entrar(client, "familiar").get(url).status_code == 403


def test_el_profesional_solo_ve_a_los_que_atiende(client, lucia):
    entrar(client, "profesional")
    assert client.get(reverse("horario:del_alumno", args=["A01"])).status_code == 200
    assert client.get(reverse("horario:del_alumno", args=["A02"])).status_code == 404


# --- El ajuste del tutor ------------------------------------------------------------------


def test_por_defecto_el_alumno_rellena_su_horario(datos):
    assert Estudiante.objects.get(codigo_estudiante="A01").perfil.rellena_su_horario


def test_el_tutor_lo_cambia_en_el_perfil_visual_y_el_alumno_no(client, datos):
    from apps.perfil.models import CATEGORIAS_PERFIL

    html = entrar(client, "tutor").get(reverse("perfil:editar", args=["A01"])).content.decode()
    assert 'name="horario_del_dia" value="alumno"' in html
    assert 'name="horario_del_dia" value="clase"' in html
    assert "horario" not in CATEGORIAS_PERFIL  # no sale en «Mi pantalla»
