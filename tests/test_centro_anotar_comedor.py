"""HU-05-04. Anotar quién come cada día (AGENDA-276).

Una o más pruebas por cada prueba de aceptación de Jira, el acceso (solo el encargado de
hoy) y `comedor_de` para el familiar (HU-06-03, Manu). Datos de prueba: en PTVAL 1 están
Lucía, Mateo, Sofía, Hugo, Martina y Leo; en PTVAL 2, Daniela, Pablo y Vega. Hoy es el
próximo miércoles y el encargado del comedor es Hugo (A04).
"""

import re
from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.agenda.models import EstadoEjecucion
from apps.centro import comedor, servicios
from apps.centro.models import AsistenciaComedor, ClaseComedorTerminada, ComedorDelDia
from apps.usuarios.models import Clase, Estudiante, Usuario

pytestmark = pytest.mark.django_db

HOY = timezone.localdate() + timedelta(days=(2 - timezone.localdate().weekday()) % 7)
URL = reverse("centro:comedor_hoy")


@pytest.fixture(autouse=True)
def hoy_es_miercoles(monkeypatch):
    monkeypatch.setattr(servicios, "hoy", lambda: HOY)
    monkeypatch.setattr(
        agenda, "ahora", lambda: timezone.make_aware(datetime.combine(HOY, time(13, 5)))
    )


def est(codigo):
    return Estudiante.objects.select_related("usuario", "clase").get(codigo_estudiante=codigo)


@pytest.fixture
def hugo(datos):
    """El encargado del comedor de hoy, con la sesión abierta."""
    admin = Usuario.objects.get(username="admin")
    hugo = est("A04")
    servicios.asignar_comedor(HOY, hugo, time(13), time(14), admin)
    return hugo


@pytest.fixture
def entra(client, hugo):
    client.force_login(hugo.usuario)
    return client


def ptval(n):
    return Clase.objects.get(nombre=f"PTVAL {n}")


def url_clase(clase):
    return reverse("centro:comedor_clase", args=[clase.pk])


def tocar(client, codigo, clase=None, data=None, **extra):
    """Toca «Come» (o lo que diga `data`: {"come": "0"} es «No come»)."""
    clase = clase or est(codigo).clase
    url = reverse("centro:comedor_marcar", args=[clase.pk, codigo])
    return client.post(url, {"come": "1"} if data is None else data, **extra)


def terminar(client, clase):
    return client.post(reverse("centro:comedor_terminar", args=[clase.pk]))


def marcar_todos(encargado, clase, come=True):
    for e in Estudiante.objects.filter(clase=clase, usuario__is_active=True):
        comedor.marcar(encargado, e, come)


def html(respuesta):
    return respuesta.content.decode()


# --- PA1: veo los estudiantes de cada clase con su avatar -------------------------------


def test_pa1_veo_las_clases_del_centro(entra):
    pagina = html(entra.get(URL))

    assert "PTVAL 1" in pagina and "PTVAL 2" in pagina
    assert "0 de 6" in pagina and "0 de 3" in pagina
    assert "Comen hoy: <strong>0</strong>" in pagina


def test_pa1_veo_los_companeros_de_una_clase_con_su_avatar(entra):
    pagina = html(entra.get(url_clase(ptval(1))))

    for codigo in ("A01", "A02", "A03", "A04", "A05", "A06"):
        e = est(codigo)
        assert e.usuario.first_name in pagina
        assert e.avatar.url in pagina
    # Visita al colegio (decisión 0008): dos botones por compañero, ninguno pulsado aún.
    # Solo los de «Come» y «No come»: la barra puede llevar otros (el «Escuchar» de HU-04-03).
    sin_pulsar = re.findall(r'class="comedor__boton[^"]*" aria-pressed="false"', pagina)
    assert len(sin_pulsar) == 12
    assert not re.search(r'class="comedor__boton[^"]*" aria-pressed="true"', pagina)
    assert "Daniela" not in pagina


def test_pa1_un_estudiante_dado_de_baja_no_sale(entra):
    Usuario.objects.filter(estudiante__codigo_estudiante="A06").update(is_active=False)

    pagina = html(entra.get(url_clase(ptval(1))))
    assert "Leo" not in pagina
    assert "0 de 5" in html(entra.get(URL))


def test_pa1_al_empezar_la_tarea_comedor_va_directo_a_anotar(entra, hugo):
    """Reunión del 10/12: sin el botón «Anotar quién come». «Empezar» lleva a las clases y,
    con la tarea en marcha, su tarjeta de «Tareas de hoy» también. «Volver a la tarea» lleva
    a «Terminar» y «No puedo hacerla»."""
    asignacion = ComedorDelDia.objects.get(fecha=HOY).asignacion
    tarea = reverse("agenda:detalle", args=[asignacion.pk])
    assert "Anotar quién come" not in html(entra.get(tarea))  # sin empezar

    respuesta = entra.post(reverse("agenda:empezar", args=[asignacion.pk]))
    assert respuesta.status_code == 302 and respuesta["Location"] == URL
    assert asignacion.ejecuciones.get(fecha=HOY).estado == EstadoEjecucion.EN_CURSO

    pagina = html(entra.get(tarea))
    assert "Anotar quién come" not in pagina
    assert reverse("agenda:terminar", args=[asignacion.pk]) in pagina
    assert reverse("agenda:no_puedo", args=[asignacion.pk]) in pagina
    assert f'href="{URL}"' in html(entra.get(reverse("agenda:dia")))  # su tarjeta
    # Y desde las clases se vuelve a la tarea.
    assert f'href="{tarea}"' in html(entra.get(URL))


def test_con_un_plan_b_empezar_lleva_a_la_tarea_y_no_al_comedor(entra, hugo):
    """Si no podía hacer el comedor y eligió otra tarea, «Empezar» empieza esa otra."""
    asignacion = ComedorDelDia.objects.get(fecha=HOY).asignacion
    regar = hugo.asignaciones.get(tarea__nombre="Regar las plantas").tarea
    asignacion.ejecuciones.create(fecha=HOY, plan_b=regar, no_realizable_el=timezone.now())
    tarea = reverse("agenda:detalle", args=[asignacion.pk])
    respuesta = entra.post(reverse("agenda:empezar", args=[asignacion.pk]))
    assert asignacion.ejecuciones.get(fecha=HOY).estado == EstadoEjecucion.EN_CURSO
    assert respuesta["Location"] == tarea
    agenda_de_hoy = html(entra.get(reverse("agenda:dia")))
    assert f'href="{tarea}"' in agenda_de_hoy and f'href="{URL}"' not in agenda_de_hoy


def test_las_demas_tareas_siguen_en_su_pantalla_al_empezar(client, datos, monkeypatch):
    lucia = est("A01")
    client.force_login(lucia.usuario)
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    monkeypatch.setattr(
        agenda, "ahora", lambda: timezone.make_aware(datetime.combine(HOY, time(12, 5)))
    )
    respuesta = client.post(reverse("agenda:empezar", args=[regar.pk]))
    assert respuesta["Location"] == reverse("agenda:detalle", args=[regar.pk])


# --- PA2: marco si cada compañero come o no come ----------------------------------------


def test_pa2_come_y_no_come_dejan_su_marca(entra, hugo):
    lucia = est("A01")

    assert tocar(entra, "A01").status_code == 302
    assert AsistenciaComedor.objects.get(fecha=HOY, estudiante=lucia).come is True
    tocar(entra, "A01", data={"come": "0"})
    marca = AsistenciaComedor.objects.get(fecha=HOY, estudiante=lucia)
    assert marca.come is False and marca.anotada_por == hugo.usuario

    pagina = html(entra.get(url_clase(ptval(1))))
    assert 'comedor__boton--no-come" aria-pressed="true"' in pagina
    assert pagina.count('aria-pressed="true"') == 1 and "Marcados 1 de 6" in pagina


def test_pa2_cada_companero_lleva_come_y_no_come_con_su_pictograma(entra):
    """Visita al colegio (decisión 0008): dos botones grandes en vez de un toque en ciclo.
    El nombre accesible empieza por lo que se ve y dice de quién es (WCAG 2.5.3)."""
    pagina = html(entra.get(url_clase(ptval(1))))
    marcar = reverse("centro:comedor_marcar", args=[ptval(1).pk, "A01"])
    lucia = pagina[pagina.index(f'action="{marcar}"') :]
    lucia = lucia[: lucia.index("</form>")]
    assert 'name="come" value="1"' in lucia and 'name="come" value="0"' in lucia
    assert "pictogramas/comer.png" in lucia and "pictogramas/no-comer.png" in lucia
    assert 'Come<span class="visualmente-oculto"> Lucía</span>' in lucia
    assert 'No come<span class="visualmente-oculto"> Lucía</span>' in lucia
    assert 'hx-swap="none"' in lucia  # los botones no se sustituyen: el foco se queda


def test_pa2_sin_come_ni_no_come_no_se_marca(entra):
    assert tocar(entra, "A01", data={}).status_code == 400
    assert tocar(entra, "A01", data={"come": "2"}).status_code == 400
    assert not AsistenciaComedor.objects.filter(fecha=HOY).exists()


def test_pa2_con_htmx_solo_cambia_la_marca_y_el_recuento(entra):
    respuesta = tocar(entra, "A02", HTTP_HX_REQUEST="true")

    assert respuesta.status_code == 200
    pagina = html(respuesta)
    for destino in ("comedor-cuenta", "comedor-acciones", "mensajes", "marca-A02"):
        assert f'id="{destino}"' in pagina  # lo que cambia hx-select-oob
    # El estado que centro.js pasa a aria-pressed.
    assert '<span id="marca-A02" data-come="1" hidden></span>' in pagina
    assert "Mateo: come." in pagina  # lo que oye el lector de pantalla
    assert 'Marcados 1 de 6<span class="comedor__solo-ancho"> · Comen hoy: 1' in pagina


def test_pa2_el_total_del_centro_cuenta_los_que_comen(entra, hugo):
    comedor.marcar(hugo, est("A01"), True)
    comedor.marcar(hugo, est("A02"), False)
    comedor.marcar(hugo, est("B01"), True)

    assert comedor.resumen(HOY).comen == 2
    assert "Comen hoy: <strong>2</strong>" in html(entra.get(URL))


# --- PA3: puedo corregir una marca mientras la clase no esté terminada -------------------


def test_pa2_el_mismo_toque_dos_veces_no_lo_deshace(entra):
    """Doble pulsación sin JavaScript o un reintento: llegan dos POST iguales."""
    tocar(entra, "A05", data={"come": "1"})
    tocar(entra, "A05", data={"come": "1"})

    assert AsistenciaComedor.objects.get(fecha=HOY, estudiante=est("A05")).come is True


def test_pa2_si_hay_dos_con_el_mismo_nombre_se_distinguen(entra):
    Usuario.objects.filter(estudiante__codigo_estudiante="A06").update(
        first_name="Lucía", last_name="Ruiz"
    )
    pagina = html(entra.get(url_clase(ptval(1))))
    assert "Lucía F." in pagina and "Lucía R." in pagina

    respuesta = tocar(entra, "A06", data={"come": "0"}, HTTP_HX_REQUEST="true")
    assert "Lucía R.: no come." in html(respuesta)


def test_pa3_corrijo_una_marca(entra, hugo):
    comedor.marcar(hugo, est("A03"), False)
    tocar(entra, "A03", data={"come": "1"})

    assert AsistenciaComedor.objects.get(fecha=HOY, estudiante=est("A03")).come is True


def test_pa3_con_la_clase_terminada_no_se_puede_cambiar(entra, hugo):
    marcar_todos(hugo, ptval(2))
    comedor.terminar_clase(hugo, ptval(2))

    respuesta = tocar(entra, "B01", follow=True)
    assert "ya está terminada" in html(respuesta)
    assert AsistenciaComedor.objects.get(fecha=HOY, estudiante=est("B01")).come is True
    # Y la pantalla ya no ofrece tocar a nadie.
    pagina = html(entra.get(url_clase(ptval(2))))
    assert "data-marcar" not in pagina and "Clase terminada" in pagina


# --- PA4: marco la clase como terminada y veo qué clases me faltan -----------------------


def test_pa4_termino_una_clase_y_veo_las_que_faltan(entra, hugo):
    marcar_todos(hugo, ptval(2))

    respuesta = terminar(entra, ptval(2))
    assert respuesta.status_code == 302 and respuesta.url == URL
    assert ClaseComedorTerminada.objects.filter(fecha=HOY, clase=ptval(2)).exists()

    pagina = html(entra.get(URL))
    assert "PTVAL 2 terminada." in pagina and "Te falta PTVAL 1." in pagina
    assert "Terminada" in pagina and "0 de 6" in pagina


def test_pa4_con_todas_terminadas_lo_dice(entra, hugo):
    for clase in comedor.clases_del_centro():
        marcar_todos(hugo, clase)
        comedor.terminar_clase(hugo, clase)

    assert comedor.resumen(HOY).texto_faltan == "Has terminado todas las clases."


def test_volver_a_la_tarea_se_ve_abajo_y_es_el_boton_grande_al_acabar(entra, hugo):
    """Revisión con Javi: además de «‹ Tarea» arriba, un botón bien visible al pie."""
    tarea = reverse("agenda:detalle", args=[ComedorDelDia.objects.get(fecha=HOY).asignacion_id])
    pie = html(entra.get(URL)).split('class="pie comedor__pie"')[1]
    assert f'class="boton boton--mediano comedor__volver" href="{tarea}"' in pie
    assert "Volver a la tarea" in pie

    for clase in comedor.clases_del_centro():
        marcar_todos(hugo, clase)
        comedor.terminar_clase(hugo, clase)
    pie = html(entra.get(URL)).split('class="pie comedor__pie"')[1]
    assert f'class="boton boton--principal comedor__volver" href="{tarea}"' in pie


def test_pa4_terminar_dos_veces_no_falla(entra, hugo):
    marcar_todos(hugo, ptval(2))
    terminar(entra, ptval(2))

    assert terminar(entra, ptval(2)).status_code == 302
    assert ClaseComedorTerminada.objects.filter(fecha=HOY).count() == 1


# --- PA5: no puedo terminar una clase con compañeros sin marcar ---------------------------


def test_pa5_no_termino_con_companeros_sin_marcar(entra, hugo):
    comedor.marcar(hugo, est("B01"), True)

    respuesta = terminar(entra, ptval(2))
    assert respuesta.status_code == 302 and respuesta.url == url_clase(ptval(2))
    assert "Te faltan 2 compañeros por marcar." in html(entra.get(respuesta.url))
    assert not ClaseComedorTerminada.objects.filter(fecha=HOY).exists()


def test_pa5_el_boton_se_ve_apagado_mientras_falta_alguien(entra, hugo):
    pagina = html(entra.get(url_clase(ptval(2))))
    assert 'aria-disabled="true" aria-describedby="comedor-faltan"' in pagina
    assert "Faltan 3 compañeros por marcar." in pagina

    marcar_todos(hugo, ptval(2))
    assert 'aria-disabled="true"' not in html(entra.get(url_clase(ptval(2))))


def test_pa3_con_htmx_y_la_clase_ya_terminada_se_recarga_la_pantalla(entra, hugo):
    marcar_todos(hugo, ptval(2))
    comedor.terminar_clase(hugo, ptval(2))

    respuesta = tocar(entra, "B01", data={"come": "0"}, HTTP_HX_REQUEST="true")
    assert respuesta.status_code == 204
    assert respuesta["HX-Redirect"] == f"{url_clase(ptval(2))}?ultimo=B01"
    assert "ya está terminada" in html(entra.get(respuesta["HX-Redirect"]))


def test_pa5_con_uno_solo_lo_dice_en_singular(hugo):
    marcar_todos(hugo, ptval(2))
    AsistenciaComedor.objects.filter(estudiante=est("B03")).delete()

    with pytest.raises(servicios.ErrorDeCentro, match="Te falta 1 compañero por marcar."):
        comedor.terminar_clase(hugo, ptval(2))


# --- Acceso: solo el encargado del comedor de hoy ----------------------------------------


@pytest.mark.parametrize("codigo", ["A01", "B01"])
def test_otro_estudiante_no_entra(client, hugo, codigo):
    client.force_login(est(codigo).usuario)

    assert client.get(URL).status_code == 403
    assert tocar(client, "A02").status_code == 403
    assert not AsistenciaComedor.objects.filter(fecha=HOY).exists()


def test_el_encargado_de_otro_dia_no_entra(client, datos):
    admin = Usuario.objects.get(username="admin")
    servicios.asignar_comedor(HOY + timedelta(days=1), est("A04"), time(13), time(14), admin)
    client.force_login(est("A04").usuario)

    assert client.get(URL).status_code == 403


@pytest.mark.parametrize("usuario", ["admin", "tutor", "familiar"])
def test_un_adulto_no_entra(client, hugo, usuario):
    client.force_login(Usuario.objects.get(username=usuario))
    assert client.get(URL).status_code == 403


def test_sin_sesion_va_a_entrar(client, hugo):
    assert client.get(URL).status_code == 302


def test_si_el_admin_cambia_el_encargado_el_anterior_ya_no_puede(entra, hugo):
    admin = Usuario.objects.get(username="admin")
    servicios.asignar_comedor(HOY, est("A01"), time(13), time(14), admin)

    assert tocar(entra, "A02").status_code == 403
    assert terminar(entra, ptval(2)).status_code == 403
    assert not AsistenciaComedor.objects.filter(fecha=HOY).exists()


def test_terminar_solo_con_post(entra):
    assert entra.get(reverse("centro:comedor_terminar", args=[ptval(2).pk])).status_code == 405


def test_un_companero_dado_de_baja_no_se_marca(entra):
    Usuario.objects.filter(estudiante__codigo_estudiante="A06").update(is_active=False)
    assert tocar(entra, "A06").status_code == 404


def test_una_clase_sin_estudiantes_no_se_abre(entra):
    vacia = Clase.objects.create(nombre="Vacía", curso_escolar=ptval(1).curso_escolar)
    assert entra.get(url_clase(vacia)).status_code == 404


def test_sin_csrf_no_se_marca(hugo):
    from django.test import Client

    cliente = Client(enforce_csrf_checks=True)
    cliente.force_login(hugo.usuario)
    assert tocar(cliente, "A01").status_code == 403
    assert not AsistenciaComedor.objects.filter(fecha=HOY).exists()


def test_un_toque_hace_las_mismas_consultas_aunque_el_centro_crezca(
    entra, django_assert_max_num_queries
):
    """Sesión, permiso, la marca y la clase: no se recorre el centro entero en cada toque."""
    url = reverse("centro:comedor_marcar", args=[ptval(1).pk, "A02"])
    tocar(entra, "A01", data={"come": "1"})  # la primera vez crea cosas de la sesión
    with django_assert_max_num_queries(23):
        entra.post(url, {"come": "1"}, HTTP_HX_REQUEST="true")


def test_el_codigo_tiene_que_ser_de_esa_clase(entra):
    assert tocar(entra, "B01", clase=ptval(1)).status_code == 404
    assert not AsistenciaComedor.objects.filter(fecha=HOY).exists()


def test_marcar_solo_con_post(entra):
    url = reverse("centro:comedor_marcar", args=[ptval(1).pk, "A01"])
    assert entra.get(url).status_code == 405


# --- Para el familiar (HU-06-03, Manu) ---------------------------------------------------


def test_comedor_de_no_se_sabe_hasta_que_la_clase_esta_terminada(hugo):
    daniela, pablo = est("B01"), est("B02")
    marcar_todos(hugo, ptval(2))
    comedor.marcar(hugo, pablo, False)

    assert comedor.comedor_de(daniela, HOY) is None  # aún se puede cambiar
    comedor.terminar_clase(hugo, ptval(2))
    assert comedor.comedor_de(daniela, HOY) == comedor.COME
    assert comedor.comedor_de(pablo, HOY) == comedor.NO_COME
    assert comedor.comedor_de(daniela, HOY + timedelta(days=1)) is None


def test_la_base_de_datos_no_deja_dos_marcas_del_mismo_dia(hugo):
    from django.db import IntegrityError

    comedor.marcar(hugo, est("A01"), True)
    with pytest.raises(IntegrityError):
        AsistenciaComedor.objects.create(fecha=HOY, estudiante=est("A01"), come=False)
