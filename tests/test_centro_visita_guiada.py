"""HU-05-07. Crear una visita guiada con sus aulas y embajadores (AGENDA-291).

Una o más pruebas por cada prueba de aceptación de Jira, más los permisos, los choques de
horario y la API para la pantalla del embajador (HU-05-08, Tomás):

1. Creo una visita con fecha y hora de inicio.
2. Creo un aula de visita con nombre y descripción, y la modifico.
3. Una visita sin aulas no se guarda.
4. Asigno uno o más embajadores y la visita aparece en su agenda.
5. Una visita sin embajador se muestra como pendiente de asignar.

Datos de prueba: Lucía (A01) tiene cada día «Preparar la mochila» de 9:00 a 9:15, «Lavarse
las manos» de 10:30 a 10:45, «Regar las plantas» de 12:00 a 12:30 y «Leer un cuento» de 17:00
a 17:30. Las visitas son de 11:00 a 11:45 si no se dice otra cosa; Daniela (B01) tiene
«Lavarse las manos» de 11:00 a 11:15, así que con ella se usa otra hora (DANIELA). Las aulas
no están en los datos de prueba: las crea el fixture `aulas`.

Hoy es siempre el próximo miércoles a las 10:00, para no depender del día en que se pasan.
"""

from datetime import date, datetime, time, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.agenda.models import Ejecucion
from apps.centro import servicios, visitas
from apps.centro.models import (
    AulaVisita,
    EmbajadorVisita,
    TareaDelCentro,
    TipoTareaCentro,
    VisitaGuiada,
)
from apps.tareas.models import Asignacion
from apps.usuarios import bajas
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db

LISTA = reverse("centro:visitas")
NUEVA = reverse("centro:visita_nueva")
AULAS = reverse("centro:aulas_visita")
NUEVA_AULA = reverse("centro:aula_visita_nueva")
PENDIENTE = 'Pendiente<span class="centro__largo"> de asignar</span>'


def proximo_miercoles():
    hoy = timezone.localdate()
    return hoy + timedelta(days=(2 - hoy.weekday()) % 7)


MIERCOLES = proximo_miercoles()
JUEVES = MIERCOLES + timedelta(days=1)
VIERNES = MIERCOLES + timedelta(days=2)
SABADO = MIERCOLES + timedelta(days=3)


def a_las(dia, hora, minuto=0):
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


@pytest.fixture(autouse=True)
def hoy_es_miercoles(monkeypatch):
    monkeypatch.setattr(servicios, "hoy", lambda: MIERCOLES)
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(MIERCOLES, 10))


def est(codigo):
    return Estudiante.objects.select_related("usuario").get(codigo_estudiante=codigo)


@pytest.fixture
def lucia(datos):
    return est("A01")


@pytest.fixture
def mateo(datos):
    return est("A02")


@pytest.fixture
def daniela(datos):
    return est("B01")


@pytest.fixture
def admin(client, datos):
    usuario = Usuario.objects.get(username="admin")
    client.force_login(usuario)
    return usuario


@pytest.fixture
def aulas(db):
    """Tres aulas en el orden del recorrido: Biblioteca, Huerto y Taller de cocina."""
    return [
        visitas.crear_aula("Biblioteca", "Aquí leemos cuentos y buscamos libros."),
        visitas.crear_aula("Huerto", "Plantamos tomates, lechugas y flores."),
        visitas.crear_aula("Taller de cocina", "Preparamos recetas sencillas."),
    ]


def datos_form(aulas=(), embajadores=(), **cambios):
    datos = {
        "visita-dia": JUEVES.isoformat(),
        "visita-hora_inicio": "11:00",
        "visita-hora_fin": "11:45",
        "visita-aulas": [a.pk for a in aulas],
        "visita-embajadores": [e.pk for e in embajadores],
        "accion": "guardar",
    }
    datos.update({f"visita-{k}": v for k, v in cambios.items()})
    return {k: v for k, v in datos.items() if v is not None}


DANIELA = {"hora_inicio": "13:00", "hora_fin": "13:45"}


def crear(client, aulas, embajadores=(), **cambios):
    return client.post(NUEVA, datos_form(aulas, embajadores, **cambios))


def url_cambiar(visita):
    return reverse("centro:visita_cambiar", args=[visita.pk])


def nombres_en_agenda(estudiante, dia):
    return [t.tarea.nombre for t in agenda.agenda_del_dia(estudiante, a_las(dia, 8)).tareas]


def html(respuesta):
    return respuesta.content.decode()


def una_visita(admin, aulas, embajadores=(), fecha=JUEVES, inicio=time(11), fin=time(11, 45)):
    return visitas.crear_visita(
        visitas.Datos(fecha, inicio, fin, list(aulas), list(embajadores)), admin
    )


# --- 1. Creo una visita con fecha y hora de inicio --------------------------------------


def test_pa1_creo_una_visita_con_fecha_y_horas(client, admin, aulas):
    respuesta = crear(client, aulas[:2])
    assert respuesta.status_code == 302 and respuesta.url == LISTA
    visita = VisitaGuiada.objects.get()
    assert (visita.fecha, visita.hora_inicio, visita.hora_fin) == (JUEVES, time(11), time(11, 45))
    assert list(visita.aulas.all()) == aulas[:2]
    assert visita.creada_por == admin


def test_pa1_sale_en_la_lista_con_sus_datos_y_el_mensaje(client, admin, aulas):
    crear(client, aulas[:2])
    pagina = html(client.get(LISTA))
    assert "Visita guiada creada" in pagina
    assert servicios.texto_fecha(JUEVES).capitalize() in pagina
    assert "de 11:00 a 11:45" in pagina
    assert "Biblioteca, Huerto" in pagina
    assert url_cambiar(VisitaGuiada.objects.get()) in pagina


def test_pa1_la_lista_va_por_dia_y_hora_y_no_ensena_lo_pasado(admin, aulas):
    tarde = una_visita(admin, aulas, inicio=time(16), fin=time(17))
    pronto = una_visita(admin, aulas)
    otro_dia = una_visita(admin, aulas, fecha=VIERNES)
    pasada = una_visita(admin, aulas)
    VisitaGuiada.objects.filter(pk=pasada.pk).update(fecha=date(2020, 1, 1))  # miércoles
    assert [f.visita for f in visitas.lista()] == [pronto, tarde, otro_dia]


@pytest.mark.parametrize(
    "campo, mensaje",
    [
        ("dia", "Elige el día."),
        ("hora_inicio", "Pon la hora de inicio."),
        ("hora_fin", "Pon la hora de fin."),
    ],
)
def test_pa1_sin_dia_u_hora_no_se_guarda_y_dice_cual(client, admin, aulas, campo, mensaje):
    respuesta = crear(client, aulas, **{campo: None})
    assert respuesta.status_code == 400
    assert mensaje in html(respuesta) and "Revisa este dato" in html(respuesta)
    assert not VisitaGuiada.objects.exists()


def test_pa1_solo_de_lunes_a_viernes_y_no_en_el_pasado(client, admin, aulas):
    respuesta = crear(client, aulas, dia=SABADO.isoformat())
    assert respuesta.status_code == 400 and "Elige un día de lunes a viernes." in html(respuesta)
    ayer = MIERCOLES - timedelta(days=1)
    respuesta = crear(client, aulas, dia=ayer.isoformat())
    assert respuesta.status_code == 400 and "Ese día ya ha pasado." in html(respuesta)
    assert not VisitaGuiada.objects.exists()


def test_pa1_la_hora_de_fin_despues_de_la_de_inicio(client, admin, aulas):
    respuesta = crear(client, aulas, hora_inicio="11:45", hora_fin="11:00")
    assert respuesta.status_code == 400
    assert "La hora de fin tiene que ser después de la de inicio." in html(respuesta)


def test_pa1_hoy_si_pero_no_con_la_hora_ya_pasada(client, admin, aulas):
    respuesta = crear(client, aulas, dia=MIERCOLES.isoformat(), hora_inicio="9:00", hora_fin="9:30")
    assert respuesta.status_code == 400 and "hoy esa hora ya ha pasado" in html(respuesta)
    assert crear(client, aulas, dia=MIERCOLES.isoformat()).status_code == 302
    assert "(hoy)" in html(client.get(LISTA))


def test_pa1_la_base_de_datos_tambien_lo_impide(admin, aulas):
    visita = una_visita(admin, aulas)
    for cambios in ({"fecha": SABADO}, {"hora_fin": time(10)}):
        with pytest.raises(IntegrityError), transaction.atomic():
            VisitaGuiada.objects.filter(pk=visita.pk).update(**cambios)


# --- 2. Creo un aula con nombre y descripción, y la modifico ----------------------------


def test_pa2_creo_un_aula_y_sale_en_la_lista(client, admin):
    respuesta = client.post(
        NUEVA_AULA, {"aula-nombre": "Gimnasio", "aula-descripcion": "Jugamos con pelotas."}
    )
    assert respuesta.status_code == 302 and respuesta.url == AULAS
    aula = AulaVisita.objects.get()
    assert (aula.nombre, aula.descripcion, aula.orden) == ("Gimnasio", "Jugamos con pelotas.", 1)
    pagina = html(client.get(AULAS))
    assert "Aula creada: Gimnasio." in pagina
    assert "Jugamos con pelotas." in pagina
    assert reverse("centro:aula_visita_cambiar", args=[aula.pk]) in pagina


def test_pa2_sin_orden_va_la_ultima_y_con_orden_se_mete_en_su_puesto(client, admin, aulas):
    client.post(NUEVA_AULA, {"aula-nombre": "Gimnasio", "aula-descripcion": "Pelotas."})
    client.post(
        NUEVA_AULA, {"aula-nombre": "Entrada", "aula-descripcion": "La puerta.", "aula-orden": "1"}
    )
    # «Entrada» se mete la primera y las demás bajan un puesto.
    assert AulaVisita.objects.get(nombre="Gimnasio").orden == 5
    assert [a.nombre for a in AulaVisita.objects.all()] == [
        "Entrada",
        "Biblioteca",
        "Huerto",
        "Taller de cocina",
        "Gimnasio",
    ]


def test_pa2_modifico_un_aula(client, admin, aulas):
    url = reverse("centro:aula_visita_cambiar", args=[aulas[1].pk])
    pagina = html(client.get(url))
    assert 'value="Huerto"' in pagina and "Plantamos tomates" in pagina
    respuesta = client.post(
        url, {"aula-nombre": "Huerto escolar", "aula-descripcion": "Cada clase cuida su parte."}
    )
    assert respuesta.status_code == 302
    aulas[1].refresh_from_db()
    assert (aulas[1].nombre, aulas[1].descripcion, aulas[1].orden) == (
        "Huerto escolar",
        "Cada clase cuida su parte.",
        2,
    )
    assert "Aula modificada: Huerto escolar." in html(client.get(AULAS))


def test_pa2_las_visitas_ven_el_aula_ya_cambiada(admin, aulas):
    visita = una_visita(admin, aulas[:2])
    visitas.cambiar_aula(aulas[1], "Huerto escolar", "Otra descripción", 1)
    assert [a.nombre for a in visitas.aulas_de(visita)] == ["Huerto escolar", "Biblioteca"]


@pytest.mark.parametrize(
    "envio, mensaje",
    [
        ({"aula-descripcion": "Algo"}, "Escribe el nombre del aula."),
        ({"aula-nombre": "Gimnasio"}, "Escribe la descripción del aula."),
        ({"aula-nombre": "   ", "aula-descripcion": "Algo"}, "Escribe el nombre del aula."),
        (
            {"aula-nombre": "A" * 51, "aula-descripcion": "Algo"},
            "El nombre puede tener como mucho 50 caracteres (tiene 51).",
        ),
        (
            {"aula-nombre": "Gimnasio", "aula-descripcion": "A" * 301},
            "La descripción puede tener como mucho 300 caracteres (tiene 301).",
        ),
        (
            {"aula-nombre": "Gimnasio", "aula-descripcion": "Algo", "aula-orden": "0"},
            "Tiene que ser 1 o más.",
        ),
    ],
)
def test_pa2_si_falta_un_dato_no_se_guarda_y_dice_cual(client, admin, envio, mensaje):
    respuesta = client.post(NUEVA_AULA, envio)
    assert respuesta.status_code == 400 and mensaje in html(respuesta)
    assert not AulaVisita.objects.exists()


def test_pa2_los_limites_valen(client, admin):
    respuesta = client.post(NUEVA_AULA, {"aula-nombre": "A" * 50, "aula-descripcion": "B" * 300})
    assert respuesta.status_code == 302


def test_pa2_no_hay_dos_aulas_con_el_mismo_nombre(client, admin, aulas):
    respuesta = client.post(NUEVA_AULA, {"aula-nombre": "biblioteca", "aula-descripcion": "Otra"})
    assert respuesta.status_code == 400 and "Ya hay un aula con ese nombre." in html(respuesta)
    # Al modificar, la misma aula sí puede quedarse con su nombre.
    url = reverse("centro:aula_visita_cambiar", args=[aulas[0].pk])
    assert client.post(url, {"aula-nombre": "BIBLIOTECA", "aula-descripcion": "x"}).status_code == (
        302
    )
    respuesta = client.post(url, {"aula-nombre": "Huerto", "aula-descripcion": "x"})
    assert respuesta.status_code == 400
    with pytest.raises(servicios.ErrorDeCentro, match="ya hay un aula que se llama"):
        visitas.crear_aula("HUERTO", "Repetida")


def test_pa2_la_base_de_datos_tambien_lo_impide(aulas):
    for cambios in ({"nombre": ""}, {"descripcion": ""}, {"nombre": "HUERTO"}):
        with pytest.raises(IntegrityError), transaction.atomic():
            AulaVisita.objects.filter(pk=aulas[0].pk).update(**cambios)


def test_pa2_un_aula_que_no_existe_da_404(client, admin):
    assert client.get(reverse("centro:aula_visita_cambiar", args=[999])).status_code == 404


# --- 3. Una visita sin aulas no se guarda -----------------------------------------------


def test_pa3_sin_aulas_no_se_guarda(client, admin, aulas, lucia):
    respuesta = crear(client, [], [lucia])
    assert respuesta.status_code == 400 and "Elige al menos un aula." in html(respuesta)
    assert not VisitaGuiada.objects.exists()
    assert "Visita guiada" not in nombres_en_agenda(lucia, JUEVES)


def test_pa3_el_servicio_tampoco_la_guarda(admin, aulas):
    with pytest.raises(servicios.ErrorDeCentro, match="elige al menos un aula"):
        una_visita(admin, [])
    visita = una_visita(admin, aulas)
    with pytest.raises(servicios.ErrorDeCentro, match="elige al menos un aula"):
        visitas.cambiar_visita(visita, visitas.Datos(JUEVES, time(11), time(12), [], []), admin)
    assert visita.aulas.count() == 3


def test_las_casillas_van_en_bloques_cortos(client, admin, aulas):
    for n in range(4):
        visitas.crear_aula(f"Aula {n}", "Otra más")
    pagina = html(client.get(NUEVA))
    # 7 aulas: un bloque de 5 y otro que sigue. PTVAL 1 (6 estudiantes): 5 y 1.
    assert pagina.count('<legend class="visita__leyenda">Aulas de la visita') == 2
    assert "Aulas de la visita (sigue)" in pagina
    assert "Embajadores de PTVAL 1 (sigue)" in pagina
    assert "Embajadores de PTVAL 2 (sigue)" not in pagina


def test_pa3_sin_ninguna_aula_creada_lo_dice(client, admin):
    pagina = html(client.get(NUEVA))
    assert "Todavía no hay aulas de visita." in pagina and NUEVA_AULA in pagina


# --- 4. Asigno uno o más embajadores y la visita aparece en su agenda --------------------


def test_pa4_con_dos_embajadores_sale_en_la_agenda_de_los_dos(client, admin, aulas, lucia, mateo):
    respuesta = crear(client, aulas, [lucia, mateo])
    assert respuesta.status_code == 302
    visita = VisitaGuiada.objects.get()
    assert visita.embajadores.count() == 2
    for estudiante in (lucia, mateo):
        a = Asignacion.objects.get(estudiante=estudiante, embajador_visita__visita=visita)
        assert a.tarea.nombre == "Visita guiada" and a.asignado_por == admin
        assert (a.vigencia_desde, a.vigencia_hasta, a.dias_semana) == (JUEVES, JUEVES, [4])
        assert (a.hora_inicio, a.hora_fin) == (time(11), time(11, 45))
        assert "Visita guiada" in nombres_en_agenda(estudiante, JUEVES)
        assert "Visita guiada" not in nombres_en_agenda(estudiante, VIERNES)  # solo ese día
    pagina = html(client.get(LISTA))
    assert "Embajadores: Lucía Fernández y Mateo García." in pagina
    assert pagina.count("Sin empezar") == 2


def test_pa4_la_tarea_del_catalogo_se_crea_una_sola_vez_y_sin_pasos(admin, aulas, lucia, mateo):
    una_visita(admin, aulas, [lucia])
    una_visita(admin, aulas, [mateo], fecha=VIERNES)
    centro = TareaDelCentro.objects.get(tipo=TipoTareaCentro.VISITA)
    assert centro.tarea.nombre == "Visita guiada"
    assert centro.tarea.descripcion.startswith("Enseña el colegio")
    assert centro.tarea.imagen and not centro.tarea.pasos.exists()


def test_pa4_un_estudiante_repetido_cuenta_una_vez(admin, aulas, lucia):
    visita = una_visita(admin, aulas, [lucia, lucia])
    assert visita.embajadores.count() == 1


def test_pa4_no_se_guarda_si_choca_con_otra_tarea(client, admin, aulas, lucia, mateo):
    respuesta = crear(client, aulas, [mateo, lucia], hora_inicio="12:15", hora_fin="12:45")
    assert respuesta.status_code == 400
    assert "Lucía ya tiene «Regar las plantas» (de 12:00 a 12:30" in html(respuesta)
    # Nada a medias: ni la visita ni la tarea de Mateo.
    assert not VisitaGuiada.objects.exists()
    assert not EmbajadorVisita.objects.exists()
    assert "Visita guiada" not in nombres_en_agenda(mateo, JUEVES)


def test_pa4_dos_visitas_a_la_vez_chocan_para_el_mismo_embajador(client, admin, aulas, lucia):
    crear(client, aulas, [lucia])
    respuesta = crear(client, aulas, [lucia], hora_inicio="11:30", hora_fin="11:50")
    assert respuesta.status_code == 400 and "«Visita guiada»" in html(respuesta)
    assert VisitaGuiada.objects.count() == 1


def test_pa4_solo_se_eligen_estudiantes_activos(client, admin, aulas, lucia, daniela):
    usuario = daniela.usuario
    usuario.is_active = False
    usuario.save()
    assert "Daniela" not in html(client.get(NUEVA))
    respuesta = crear(client, aulas, [daniela], **DANIELA)
    assert respuesta.status_code == 400 and "Elige de la lista." in html(respuesta)
    with pytest.raises(servicios.ErrorDeCentro, match="ya no está activo"):
        una_visita(admin, aulas, [est("B01")])


def test_pa4_el_administrador_elige_de_cualquier_clase(client, admin, aulas, daniela):
    pagina = html(client.get(NUEVA))
    assert "Embajadores de PTVAL 1" in pagina and "Embajadores de PTVAL 2" in pagina
    assert "Daniela Torres" in pagina.split("Embajadores de PTVAL 2", 1)[1]
    assert crear(client, aulas, [daniela], **DANIELA).status_code == 302
    assert "Visita guiada" in nombres_en_agenda(daniela, JUEVES)


def test_pa4_anado_y_quito_embajadores_al_cambiarla(client, admin, aulas, lucia, mateo):
    visita = una_visita(admin, aulas, [lucia])
    vieja = Asignacion.objects.get(embajador_visita__visita=visita)
    respuesta = client.post(url_cambiar(visita), datos_form(aulas, [mateo]))
    assert respuesta.status_code == 302
    assert not Asignacion.objects.filter(pk=vieja.pk).exists()
    assert "Visita guiada" not in nombres_en_agenda(lucia, JUEVES)
    assert "Visita guiada" in nombres_en_agenda(mateo, JUEVES)
    assert "Visita guiada cambiada" in html(client.get(LISTA))


def test_pa4_cambiar_el_dia_y_las_horas_mueve_su_tarea(client, admin, aulas, lucia):
    visita = una_visita(admin, aulas, [lucia])
    a = Asignacion.objects.get(embajador_visita__visita=visita)
    Ejecucion.objects.create(asignacion=a, fecha=JUEVES)  # preparada, sin tocar
    client.post(
        url_cambiar(visita),
        datos_form(
            aulas[:1], [lucia], dia=VIERNES.isoformat(), hora_inicio="13:00", hora_fin="13:45"
        ),
    )
    a.refresh_from_db()
    assert (a.vigencia_desde, a.vigencia_hasta, a.dias_semana) == (VIERNES, VIERNES, [5])
    assert (a.hora_inicio, a.hora_fin) == (time(13), time(13, 45))
    assert not a.ejecuciones.exists()
    visita.refresh_from_db()
    assert visita.fecha == VIERNES and list(visita.aulas.all()) == aulas[:1]


def test_pa4_al_cambiar_no_choca_consigo_misma(client, admin, aulas, lucia):
    visita = una_visita(admin, aulas, [lucia])
    respuesta = client.post(
        url_cambiar(visita), datos_form(aulas, [lucia], hora_inicio="11:15", hora_fin="11:50")
    )
    assert respuesta.status_code == 302


def test_pa4_al_cambiar_la_hora_se_comprueban_los_choques(client, admin, aulas, lucia):
    visita = una_visita(admin, aulas, [lucia])
    respuesta = client.post(
        url_cambiar(visita), datos_form(aulas, [lucia], hora_inicio="12:00", hora_fin="12:20")
    )
    assert respuesta.status_code == 400 and "Regar las plantas" in html(respuesta)
    visita.refresh_from_db()
    assert visita.hora_inicio == time(11)


def test_pa4_si_un_embajador_ya_la_ha_empezado_no_se_pierde(client, admin, aulas, lucia, mateo):
    visita = una_visita(admin, aulas, [lucia, mateo], fecha=MIERCOLES, inicio=time(10, 50))
    a = Asignacion.objects.get(estudiante=lucia, embajador_visita__visita=visita)
    agenda.empezar(lucia, a.pk, a_las(MIERCOLES, 10, 55))
    assert "Empezada" in html(client.get(LISTA))

    # No se le puede quitar ni cambiar la hora; a Mateo sí se le puede quitar.
    datos = datos_form(aulas, [mateo], dia=MIERCOLES.isoformat(), hora_inicio="10:50")
    respuesta = client.post(url_cambiar(visita), datos)
    assert respuesta.status_code == 400 and "no se le puede quitar" in html(respuesta)
    datos = datos_form(aulas, [lucia, mateo], dia=MIERCOLES.isoformat(), hora_inicio="10:55")
    respuesta = client.post(url_cambiar(visita), datos)
    assert "la fecha y las horas no se pueden cambiar" in html(respuesta)
    datos = datos_form(aulas[:1], [lucia], dia=MIERCOLES.isoformat(), hora_inicio="10:50")
    assert client.post(url_cambiar(visita), datos).status_code == 302
    assert Asignacion.objects.filter(pk=a.pk).exists()
    assert list(visita.aulas.all()) == aulas[:1]

    client.post(url_cambiar(visita), {"accion": "quitar"})
    assert VisitaGuiada.objects.filter(pk=visita.pk).exists()


def test_pa4_quitar_la_visita_la_quita_de_su_agenda(client, admin, aulas, lucia):
    visita = una_visita(admin, aulas, [lucia])
    respuesta = client.post(url_cambiar(visita), {"accion": "quitar"})
    assert respuesta.status_code == 302
    assert not VisitaGuiada.objects.exists() and not EmbajadorVisita.objects.exists()
    assert "Visita guiada" not in nombres_en_agenda(lucia, JUEVES)
    assert "Quitada la visita guiada" in html(client.get(LISTA))


def test_una_visita_pasada_solo_se_ve(client, admin, aulas, lucia, monkeypatch):
    visita = una_visita(admin, aulas, [lucia], fecha=MIERCOLES, inicio=time(10, 50))
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(MIERCOLES, 12))
    assert ">Ver<" in html(client.get(LISTA))
    pagina = html(client.get(url_cambiar(visita)))
    assert "Esta visita ya ha pasado" in pagina
    assert "<form" not in pagina.split("<main", 1)[1]
    client.post(url_cambiar(visita), {"accion": "quitar"})
    client.post(url_cambiar(visita), datos_form(aulas, [], dia=JUEVES.isoformat()))
    visita.refresh_from_db()
    assert visita.fecha == MIERCOLES and visita.embajadores.count() == 1


def test_una_visita_que_no_existe_da_404(client, admin):
    assert client.get(reverse("centro:visita_cambiar", args=[999])).status_code == 404


# --- 5. Sin embajador se muestra como pendiente de asignar ------------------------------


def test_pa5_sin_embajador_se_guarda_y_sale_pendiente(client, admin, aulas):
    assert crear(client, aulas).status_code == 302
    visita = VisitaGuiada.objects.get()
    assert not visita.embajadores.exists()
    pagina = html(client.get(LISTA))
    assert PENDIENTE in pagina
    assert "Pendiente de asignar embajador." in pagina  # el mensaje de «creada»
    assert visitas.lista()[0].pendiente


def test_pa5_se_asigna_despues(client, admin, aulas, lucia):
    visita = una_visita(admin, aulas)
    client.post(url_cambiar(visita), datos_form(aulas, [lucia]))
    assert PENDIENTE not in html(client.get(LISTA))
    assert "Visita guiada" in nombres_en_agenda(lucia, JUEVES)


def test_pa5_al_eliminar_al_embajador_vuelve_a_estar_pendiente(admin, aulas, lucia):
    una_visita(admin, aulas, [lucia])
    bajas.eliminar(lucia.usuario)
    assert visitas.lista()[0].pendiente


# --- Buscador ----------------------------------------------------------------------------


def test_la_lista_tiene_buscador(client, admin, aulas, lucia):
    una_visita(admin, aulas[:1], [lucia])
    una_visita(admin, aulas[1:2], fecha=VIERNES)
    pagina = html(client.get(LISTA, {"q": "huerto"}))
    assert 'aria-label="Buscar visita"' in pagina
    assert "1 resultado para «huerto»." in pagina and "Lucía" not in pagina
    pagina = html(client.get(LISTA, {"q": "lucia"}))
    assert "Lucía Fernández" in pagina and PENDIENTE not in pagina
    pagina = html(client.get(LISTA, {"q": "pendiente"}))
    assert PENDIENTE in pagina and "Lucía" not in pagina
    assert "Ninguna visita coincide" in html(client.get(LISTA, {"q": "nadie"}))


def test_la_lista_vacia_lo_dice(client, admin):
    pagina = html(client.get(LISTA))
    assert "Todavía no hay visitas guiadas" in pagina
    assert NUEVA in pagina and AULAS in pagina
    assert 'aria-label="Buscar visita"' not in pagina


def test_la_lista_no_hace_una_consulta_por_visita(
    client, admin, aulas, lucia, mateo, django_assert_max_num_queries
):
    for n in range(3):
        una_visita(admin, aulas, [lucia, mateo], fecha=JUEVES + timedelta(days=7 * n))
    with django_assert_max_num_queries(14):
        client.get(LISTA)


# --- API para la pantalla del embajador (HU-05-08, Tomás) --------------------------------


def test_api_visita_de_y_aulas_de(admin, aulas, lucia):
    visita = una_visita(admin, [aulas[2], aulas[0]], [lucia])
    a = Asignacion.objects.get(embajador_visita__visita=visita)
    assert visitas.visita_de(a) == visita
    assert visitas.visita_de(a.pk) == visita
    otra = Asignacion.objects.filter(estudiante=lucia).exclude(pk=a.pk).first()
    assert visitas.visita_de(otra) is None
    assert visitas.aulas_de(visita) == [aulas[0], aulas[2]]  # en el orden del recorrido
    assert visitas.aulas_de(visita)[0].descripcion == "Aquí leemos cuentos y buscamos libros."


# --- Permisos y navegación ---------------------------------------------------------------


def _urls(aulas):
    return [
        LISTA,
        NUEVA,
        AULAS,
        NUEVA_AULA,
        reverse("centro:aula_visita_cambiar", args=[aulas[0].pk]),
    ]


def test_sin_sesion_a_la_portada(client, datos, aulas):
    for url in _urls(aulas):
        respuesta = client.get(url)
        assert respuesta.status_code == 302
        assert respuesta["Location"].startswith(reverse("inicio"))


@pytest.mark.parametrize("username", ["tutor", "profesional", "familiar"])
def test_solo_el_administrador(client, datos, aulas, username):
    client.force_login(Usuario.objects.get(username=username))
    for url in _urls(aulas):
        assert client.get(url).status_code == 403
    assert client.post(NUEVA_AULA, {"aula-nombre": "X", "aula-descripcion": "Y"}).status_code == (
        403
    )
    assert AulaVisita.objects.count() == 3


def test_un_estudiante_no_entra(client, lucia, aulas):
    client.force_login(lucia.usuario)
    for url in _urls(aulas):
        assert client.get(url).status_code == 403


def test_visitas_guiadas_en_el_panel_del_administrador(client, datos):
    client.force_login(Usuario.objects.get(username="admin"))
    pagina = html(client.get(reverse("usuarios:panel")))
    assert "Visitas guiadas" in pagina and LISTA in pagina
    client.force_login(Usuario.objects.get(username="tutor"))
    assert LISTA not in html(client.get(reverse("usuarios:panel")))
