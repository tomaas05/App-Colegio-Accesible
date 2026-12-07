"""HU-01-05 · Cambiar el tutor a un estudiante (AGENDA-140).

Una prueba por cada prueba de aceptación de Jira y las de la ventana que pregunta antes:

- PA1. Cambio el tutor y las tareas ya creadas pasan al tutor nuevo.
- PA2. El tutor anterior deja de ver al estudiante.
- PA3. El estudiante sigue entrando con su avatar y ve su agenda sin cambios.

«Vínculos» (B25, HU-01-04) ya cambiaba el tutor; lo nuevo es que las tareas vigentes que le
puso el anterior pasan al nuevo y que antes de guardar se pregunta. Datos de prueba: Ana
(`tutor`, PTVAL 1) le ha puesto a Lucía (A01) la mochila, las manos, regar y el cuento; Carmen
(`familiar`), «Poner la mesa». Pedro (`tutor2`) es el tutor de PTVAL 2.

El día y la hora se fijan (un día lectivo a las 08:00): las pruebas no dependen del día real.
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.agenda.models import Ejecucion
from apps.comun.models import Notificacion
from apps.tareas.models import Asignacion, Tarea
from apps.usuarios import bajas, vinculos
from apps.usuarios.models import Estudiante, ImagenAcceso, Rol, Usuario
from apps.usuarios.vinculos import estudiantes_de, tareas_que_pasan

pytestmark = pytest.mark.django_db

HOY = timezone.localdate()
# Un día lectivo fijo (si las pruebas corren en fin de semana, el lunes que viene).
DIA = next(HOY + timedelta(days=n) for n in range(7) if (HOY + timedelta(days=n)).weekday() < 5)
DE_ANA = {"Preparar la mochila", "Lavarse las manos", "Regar las plantas", "Leer un cuento"}


def a_las(hora, minuto=0, dia=DIA):
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


@pytest.fixture(autouse=True)
def un_dia_lectivo(monkeypatch):
    monkeypatch.setattr(agenda, "ahora", lambda: a_las(8, 0))


@pytest.fixture
def admin(client, datos):
    client.force_login(Usuario.objects.get(username="admin"))
    return client


def adulto(username):
    return Usuario.objects.get(username=username)


def lucia():
    return Estudiante.objects.select_related("tutor", "usuario").get(codigo_estudiante="A01")


def url(codigo="A01"):
    return reverse("usuarios:vinculos") + f"?estudiante={codigo}"


def guardar(client, *, tutor, familiar="familiar", codigo="A01", confirmado=True):
    """«Guardar» en Vínculos (y, si `confirmado`, «Sí, cambiar» en la ventana). El aviso de
    «guardado» se queda esperando a la página siguiente: quien entre después con el mismo
    navegador lo vería, así que se lee aquí (`leer_aviso`)."""
    datos = {
        "accion": "guardar",
        "tutor": adulto(tutor).pk if tutor else "",
        "familiar": adulto(familiar).pk if familiar else "",
    }
    if confirmado:
        datos["confirmado"] = "1"
    return client.post(url(codigo), datos)


def leer_aviso(client, respuesta):
    """Abre la página a la que lleva «Guardar»: el aviso se enseña allí y ya no sale después."""
    assert respuesta.status_code == 302
    client.get(respuesta["Location"])


def de_quien(estudiante):
    """{nombre de la tarea: username de quien la puso}."""
    return {
        a.tarea.nombre: a.asignado_por.username
        for a in estudiante.asignaciones.select_related("tarea", "asignado_por")
    }


def asignar(tarea, por, **campos):
    datos = {
        "tarea": Tarea.objects.get(nombre=tarea),
        "estudiante": lucia(),
        "asignado_por": adulto(por),
        "hora_inicio": time(16, 0),
        "hora_fin": time(16, 30),
        "dias_semana": [1, 2, 3, 4, 5],
        "vigencia_desde": DIA - timedelta(days=14),
    }
    datos.update(campos)
    return Asignacion.objects.create(**datos)


# --- PA1: las tareas ya creadas pasan al tutor nuevo --------------------------------------


def test_pa1_las_tareas_de_ana_pasan_a_pedro_y_las_de_la_familiar_no(admin):
    assert {n for n, quien in de_quien(lucia()).items() if quien == "tutor"} == DE_ANA
    respuesta = guardar(admin, tutor="tutor2")
    assert respuesta.status_code == 302
    quien = de_quien(lucia())
    assert {n for n in DE_ANA if quien[n] == "tutor2"} == DE_ANA
    assert quien["Poner la mesa"] == "familiar"  # la familiar sigue siendo quien la puso


def test_pa1_el_aviso_dice_cuantas_tareas_han_pasado(admin):
    html = admin.get(guardar(admin, tutor="tutor2")["Location"]).content.decode()
    assert "Su tutor ahora es Pedro" in html
    assert "4 tareas han pasado a Pedro." in html


def test_pa1_solo_pasan_las_vigentes(admin):
    """Vigentes: sin cancelar y sin fecha de fin o con ella de hoy en adelante."""
    termino_ayer = asignar("Leer un cuento", "tutor", vigencia_hasta=DIA - timedelta(days=1))
    termina_hoy = asignar(
        "Lavarse las manos", "tutor", vigencia_hasta=DIA, hora_inicio=time(17), hora_fin=time(18)
    )
    cancelada = asignar(
        "Regar las plantas",
        "tutor",
        cancelada=True,
        cancelada_el=DIA,
        hora_inicio=time(18),
        hora_fin=time(19),
    )
    del_profesional = asignar(
        "Escuchar música", "profesional", hora_inicio=time(19), hora_fin=time(20)
    )
    assert set(tareas_que_pasan(lucia())) >= {termina_hoy}
    guardar(admin, tutor="tutor2")
    for asignacion, quien in (
        (termino_ayer, "tutor"),
        (termina_hoy, "tutor2"),
        (cancelada, "tutor"),
        (del_profesional, "profesional"),
    ):
        asignacion.refresh_from_db()
        assert asignacion.asignado_por.username == quien, asignacion.tarea.nombre


def test_pa1_lo_ya_hecho_y_el_catalogo_no_cambian(admin):
    """Las ejecuciones de ayer siguen igual y quien creó cada tarea del catálogo, también."""
    antes = list(
        Ejecucion.objects.filter(asignacion__estudiante=lucia())
        .order_by("pk")
        .values_list("pk", "asignacion_id", "fecha", "estado", "inicio_real", "fin_real")
    )
    creadores = dict(Tarea.objects.values_list("pk", "creador_id"))
    guardar(admin, tutor="tutor2")
    despues = list(
        Ejecucion.objects.filter(asignacion__estudiante=lucia())
        .order_by("pk")
        .values_list("pk", "asignacion_id", "fecha", "estado", "inicio_real", "fin_real")
    )
    assert antes and despues == antes
    assert dict(Tarea.objects.values_list("pk", "creador_id")) == creadores


def test_pa1_los_trabajos_de_reprografia_pendientes_tambien_pasan(admin):
    """Un trabajo de reprografía (HU-05-01) es una tarea más de su agenda: pasa al nuevo, que
    lo ve y lo puede cambiar mientras no lo haya empezado."""
    from apps.centro import reprografia
    from apps.centro import servicios as centro

    otro_dia = DIA + timedelta(days=7)
    trabajo = reprografia.crear(
        reprografia.Datos(
            estudiante=lucia(),
            fecha=otro_dia,
            hora_inicio=time(11, 0),
            hora_fin=time(11, 30),
            copias=10,
            trabajos=["fotocopiar"],
            color=False,
            aula="Aula 3",
        ),
        por=adulto("tutor"),
    )
    guardar(admin, tutor="tutor2")
    trabajo.refresh_from_db()
    assert trabajo.asignacion.asignado_por == adulto("tutor2")
    assert trabajo in reprografia.visibles(adulto("tutor2"))
    assert trabajo not in reprografia.visibles(adulto("tutor"))
    assert centro.hoy() <= otro_dia


def test_pa1_todo_en_la_misma_transaccion(admin, monkeypatch):
    """Si las tareas no pueden pasar, tampoco cambia el tutor: o todo o nada."""

    class Falla:
        def update(self, **campos):
            raise RuntimeError("la base de datos se ha caído")

    monkeypatch.setattr(vinculos, "tareas_que_pasan", lambda estudiante: Falla())
    with pytest.raises(RuntimeError):
        vinculos.guardar_vinculos(lucia(), tutor=adulto("tutor2"), familiar=adulto("familiar"))
    assert lucia().tutor.username == "tutor"


def test_pa1_sin_tutor_nuevo_las_tareas_se_quedan_como_estaban(admin):
    guardar(admin, tutor=None)
    assert lucia().tutor is None
    assert {n for n, quien in de_quien(lucia()).items() if quien == "tutor"} == DE_ANA


def test_pa1_despues_se_puede_eliminar_al_tutor_anterior_si_no_le_queda_nada(admin):
    """bajas.py no deja eliminar a quien tiene estudiantes o tareas puestas; tras el cambio,
    a un tutor que solo había puesto tareas (sin crear ninguna del catálogo), sí."""
    rosa = Usuario.objects.create_user(
        username="tutor3", password="x", first_name="Rosa", last_name="Gil", rol=Rol.TUTOR
    )
    Estudiante.objects.filter(codigo_estudiante="A01").update(tutor=rosa)
    asignar("Leer un cuento", "tutor3", hora_inicio=time(16))
    antes = bajas.baja_de(rosa, adulto("admin"))
    assert not antes.se_puede and len(antes.motivos) == 2  # a su cargo y tareas puestas
    guardar(admin, tutor="tutor2")
    assert bajas.baja_de(rosa, adulto("admin")).se_puede


# --- PA2: el tutor anterior deja de ver al estudiante ------------------------------------


def test_pa2_ana_deja_de_ver_a_lucia_y_pedro_la_ve(admin, client):
    guardar(admin, tutor="tutor2")
    assert "A01" not in estudiantes_de(adulto("tutor")).values_list("codigo_estudiante", flat=True)
    assert "A01" in estudiantes_de(adulto("tutor2")).values_list("codigo_estudiante", flat=True)


@pytest.mark.parametrize(
    "ruta",
    [
        reverse("perfil:editar", args=["A01"]),
        reverse("usuarios:agenda_estudiante", args=["A01"]),
        reverse("horario:del_alumno", args=["A01"]),
    ],
)
def test_pa2_su_perfil_y_su_dia_dan_404_a_ana(admin, client, ruta):
    leer_aviso(admin, guardar(admin, tutor="tutor2"))
    client.force_login(adulto("tutor"))
    assert client.get(ruta).status_code == 404
    client.force_login(adulto("tutor2"))
    assert client.get(ruta).status_code == 200


def test_pa2_ya_no_sale_en_sus_listas(admin, client):
    leer_aviso(admin, guardar(admin, tutor="tutor2"))
    client.force_login(adulto("tutor"))
    for ruta in (
        reverse("seguimiento:hoy"),
        reverse("perfil:lista"),
        reverse("tareas:tareas_planificadas"),
        reverse("tareas:asignar_tarea"),
    ):
        assert "Lucía" not in client.get(ruta).content.decode(), ruta


def test_pa2_los_avisos_del_plan_b_y_del_tiempo_van_al_tutor_nuevo(admin, client):
    leer_aviso(admin, guardar(admin, tutor="tutor2"))
    est = lucia()
    regar = est.asignaciones.get(tarea__nombre="Regar las plantas")
    agenda.no_puedo(est, regar.pk, por=est.usuario, ahora_=a_las(12, 5))
    client.force_login(adulto("tutor2"))
    assert (
        "No ha podido hacer «Regar las plantas»"
        in client.get(reverse("seguimiento:hoy")).content.decode()
    )
    client.force_login(adulto("tutor"))
    assert "Regar las plantas" not in client.get(reverse("seguimiento:hoy")).content.decode()
    # Se le acaba el tiempo en «Lavarse las manos»: el aviso es para Pedro.
    manos = est.asignaciones.get(tarea__nombre="Lavarse las manos")
    agenda.empezar(est, manos.pk, a_las(10, 30))
    agenda.agenda_del_dia(est, a_las(10, 50))
    aviso = Notificacion.objects.get(mensaje__contains="se le ha acabado el tiempo")
    assert aviso.destinatario == adulto("tutor2")


# --- PA3: el estudiante sigue entrando y ve su agenda sin cambios -------------------------


def entrar_por_imagenes(client):
    """Como Lucía: su clase, su avatar y sus 2 imágenes (perro y sol)."""
    est = lucia()
    client.logout()
    clase = client.get(reverse("usuarios:avatares", args=[est.clase_id])).content.decode()
    assert est.avatar.url in clase  # su avatar, en su clase
    imagenes = [ImagenAcceso.objects.get(descripcion_imagen=p).pk for p in ("perro", "sol")]
    respuesta = client.post(
        reverse("usuarios:entrar_estudiante", args=["A01"]), {"imagenes": imagenes}
    )
    assert respuesta.status_code == 302
    return [
        (t.tarea.nombre, t.asignacion.hora_inicio, t.asignacion.hora_fin, t.estado)
        for t in agenda.agenda_del_dia(est, a_las(8, 0)).tareas
    ], client.get(reverse("agenda:dia")).content.decode()


def test_pa3_lucia_entra_igual_y_ve_las_mismas_tareas_a_las_mismas_horas(client, datos):
    antes, html_antes = entrar_por_imagenes(client)
    avatar, clase = lucia().avatar.name, lucia().clase_id
    client.force_login(adulto("admin"))
    leer_aviso(client, guardar(client, tutor="tutor2"))
    despues, html_despues = entrar_por_imagenes(client)
    assert antes and despues == antes
    assert (lucia().avatar.name, lucia().clase_id) == (avatar, clase)
    for nombre, *_ in antes:
        assert nombre in html_antes and nombre in html_despues


# --- La ventana «¿Cambiar el tutor de Lucía?» --------------------------------------------


def test_la_ventana_esta_en_vinculos_con_lo_que_pasara(admin):
    html = admin.get(url()).content.decode()
    ventana = html.split('id="confirmar-tutor"')[1].split("</dialog>")[0]
    assert "¿Cambiar el tutor de Lucía?" in ventana
    assert "4 tareas de su agenda pasan a" in ventana
    assert "Ana Martín Ruiz deja de ver a Lucía." in ventana
    assert "Lucía entra igual y ve su agenda sin cambios." in ventana
    # «Cancelar» con el foco; «Sí, cambiar» manda el formulario ya confirmado.
    assert 'type="submit" autofocus>Cancelar</button>' in ventana
    assert 'form="form-vinculos" name="confirmado" value="1">Sí, cambiar</button>' in ventana


def test_sin_tutor_no_hay_ventana(admin):
    Estudiante.objects.filter(codigo_estudiante="A02").update(tutor=None, fecha_alta_tutor=None)
    assert 'id="confirmar-tutor"' not in admin.get(url("A02")).content.decode()


def test_sin_javascript_se_pregunta_en_una_pagina_y_no_se_guarda_nada(admin):
    respuesta = guardar(admin, tutor="tutor2", confirmado=False)
    assert respuesta.status_code == 200
    assert "usuarios/cambiar_tutor.html" in [t.name for t in respuesta.templates]
    html = respuesta.content.decode()
    assert "¿Cambiar el tutor de Lucía?" in html
    assert "Su tutor será <strong data-tutor-nuevo>Pedro" in html
    assert "4 tareas de su agenda pasan a" in html
    # «Cancelar» vuelve a Vínculos sin guardar; «Sí, cambiar» manda lo mismo confirmado.
    assert f'href="{url()}" autofocus>Cancelar</a>' in html
    assert f'value="{adulto("tutor2").pk}"' in html and 'name="confirmado" value="1"' in html
    assert lucia().tutor.username == "tutor"
    assert {n for n, quien in de_quien(lucia()).items() if quien == "tutor"} == DE_ANA


def test_cancelar_no_guarda_nada(admin):
    """«Cancelar» es un enlace a Vínculos (o cierra la ventana): no manda nada."""
    respuesta = guardar(admin, tutor="tutor2", confirmado=False)
    cancelar = respuesta.content.decode().split('class="boton boton--aux" href="')[1]
    assert admin.get(cancelar.split('"')[0]).status_code == 200
    assert lucia().tutor.username == "tutor"


def test_si_cambiar_desde_la_pagina_guarda(admin):
    guardar(admin, tutor="tutor2", confirmado=False)
    respuesta = guardar(admin, tutor="tutor2")  # lo que manda «Sí, cambiar»
    assert respuesta.status_code == 302 and lucia().tutor.username == "tutor2"


def test_quitar_el_tutor_tambien_pregunta(admin):
    html = guardar(admin, tutor=None, confirmado=False).content.decode()
    assert "Lucía se queda sin tutor." in html and "no pasan a nadie" in html
    assert "Su tutor será" not in html


@pytest.mark.parametrize("caso", ["solo el familiar", "sin tutor antes", "el mismo tutor"])
def test_no_se_pregunta_cuando_no_cambia_un_tutor_que_ya_tenia(admin, caso):
    codigo, tutor, familiar = "A01", "tutor", None
    if caso == "sin tutor antes":
        Estudiante.objects.filter(codigo_estudiante="A02").update(tutor=None, fecha_alta_tutor=None)
        codigo, tutor = "A02", "tutor2"
    elif caso == "el mismo tutor":
        familiar = "familiar"
    respuesta = guardar(admin, tutor=tutor, familiar=familiar, codigo=codigo, confirmado=False)
    assert respuesta.status_code == 302  # guardado directamente, sin pregunta
    assert Estudiante.objects.get(codigo_estudiante=codigo).tutor.username == tutor


@pytest.mark.parametrize("quien", ["tutor", "tutor2", "profesional", "familiar"])
def test_solo_el_administrador(client, datos, quien):
    client.force_login(adulto(quien))
    assert client.get(url()).status_code == 403
    assert guardar(client, tutor="tutor2").status_code == 403
    assert lucia().tutor.username == "tutor"


def test_un_estudiante_tampoco(client, datos):
    client.force_login(lucia().usuario)
    assert guardar(client, tutor="tutor2").status_code in (302, 403)
    assert lucia().tutor.username == "tutor"


# --- Lo que pasa en otras pantallas --------------------------------------------------------


def test_con_dos_tutores_en_la_clase_no_se_pone_ninguno(client, datos):
    """Lucía sigue en PTVAL 1 con Pedro de tutor: PTVAL 1 tiene dos tutores y, como ya hacían
    la portada (HU-01-04) y el comedor (`por_clase`, HU-05-04), no se pone ninguno."""
    from apps.centro import comedor
    from apps.usuarios.models import Clase

    client.logout()
    portada = client.get(reverse("inicio")).content.decode()
    assert "A. Martín" in portada
    client.force_login(adulto("admin"))
    leer_aviso(client, guardar(client, tutor="tutor2"))
    client.logout()
    portada = client.get(reverse("inicio")).content.decode()
    assert "A. Martín" not in portada and "P. " in portada  # PTVAL 2 sigue con Pedro
    ptval1 = Clase.objects.get(nombre="PTVAL 1")
    _, _, tutor = next(comedor.por_clase([ptval1]))
    assert tutor == ""


def test_hu_01_04_sigue_igual_al_poner_el_primer_tutor(admin):
    """Poner tutor a quien no tenía no pregunta y no mueve tareas de nadie."""
    Estudiante.objects.filter(codigo_estudiante="A02").update(tutor=None, fecha_alta_tutor=None)
    respuesta = guardar(admin, tutor="tutor2", familiar=None, codigo="A02", confirmado=False)
    assert respuesta.status_code == 302
    mateo = Estudiante.objects.get(codigo_estudiante="A02")
    assert {a.asignado_por.username for a in mateo.asignaciones.all()} == {"tutor"}
