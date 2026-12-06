"""HU-05-06. Anotar las entregas del menú mensual (AGENDA-287).

Una o más pruebas por cada prueba de aceptación de Jira, el acceso (solo el que reparte el
menú este mes), la sustitución del encargado a mitad de mes (HU-05-03, PA4) y la doble
entrega. Datos de prueba: en PTVAL 1 están Lucía, Mateo, Sofía, Hugo, Martina y Leo; en
PTVAL 2, Daniela, Pablo y Vega. Hoy es el próximo miércoles y el menú de este mes lo reparte
Mateo (A02).
"""

from datetime import datetime, time, timedelta

import pytest
from django.db import IntegrityError
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.agenda.models import Ejecucion, EstadoEjecucion
from apps.centro import menu, servicios
from apps.centro.models import EntregaMenu, RepartoMenu
from apps.usuarios.models import Clase, Estudiante, Usuario

pytestmark = pytest.mark.django_db

HOY = timezone.localdate() + timedelta(days=(2 - timezone.localdate().weekday()) % 7)
URL = reverse("centro:menu_hoy")
TODOS = [1, 2, 3, 4, 5]


@pytest.fixture(autouse=True)
def hoy_es_miercoles(monkeypatch):
    monkeypatch.setattr(servicios, "hoy", lambda: HOY)
    monkeypatch.setattr(
        agenda, "ahora", lambda: timezone.make_aware(datetime.combine(HOY, time(11, 5)))
    )


def est(codigo):
    return Estudiante.objects.select_related("usuario", "clase").get(codigo_estudiante=codigo)


def admin():
    return Usuario.objects.get(username="admin")


def repartir(codigo, mes=HOY, dias=TODOS):
    """El administrador asigna el reparto del menú del mes (HU-05-03)."""
    servicios.asignar_reparto(mes, est(codigo), time(11), time(11, 30), dias, admin())
    return est(codigo)


@pytest.fixture
def mateo(datos):
    """El que reparte el menú este mes."""
    return repartir("A02")


@pytest.fixture
def entra(client, mateo):
    client.force_login(mateo.usuario)
    return client


def ptval(n):
    return Clase.objects.get(nombre=f"PTVAL {n}")


def url_clase(clase):
    return reverse("centro:menu_clase", args=[clase.pk])


def dar(client, codigo, clase=None, **extra):
    """Toca «Dar el menú» en un compañero."""
    clase = clase or est(codigo).clase
    return client.post(reverse("centro:menu_entregar", args=[clase.pk, codigo]), **extra)


def html(respuesta):
    return respuesta.content.decode()


def reparto():
    return RepartoMenu.objects.get(mes=HOY.replace(day=1))


# --- PA1: veo la lista de estudiantes de cada clase ------------------------------------


def test_pa1_veo_las_clases_del_centro(entra):
    pagina = html(entra.get(URL))

    assert "¿A qué clase vas?" in pagina
    assert "PTVAL 1" in pagina and "PTVAL 2" in pagina
    assert "0 de 6" in pagina and "0 de 3" in pagina
    assert "<strong>0 de 9</strong>" in pagina
    assert 'Te faltan 9<span class="menu__palabra"> compañeros</span>.' in pagina
    for clase in (ptval(1), ptval(2)):
        assert f'href="{url_clase(clase)}"' in pagina


def test_pa1_veo_los_companeros_de_una_clase_con_su_avatar(entra):
    pagina = html(entra.get(url_clase(ptval(1))))

    assert "¿A quién se lo das?" in pagina
    for codigo in ("A01", "A02", "A03", "A04", "A05", "A06"):
        e = est(codigo)
        assert e.usuario.first_name in pagina
        assert e.avatar.url in pagina
    assert pagina.count("data-entregar") == 6 and "Entregados 0 de 6" in pagina
    assert "Daniela" not in pagina


def test_pa1_cada_companero_lleva_dar_el_menu_con_su_nombre(entra):
    """El botón dice lo que hace y el nombre accesible empieza por lo que se ve (WCAG 2.5.3)."""
    pagina = html(entra.get(url_clase(ptval(1))))
    entregar = reverse("centro:menu_entregar", args=[ptval(1).pk, "A01"])
    lucia = pagina[pagina.index(f'action="{entregar}"') :]
    lucia = lucia[: lucia.index("</form>")]
    assert 'Dar el menú<span class="visualmente-oculto"> a Lucía</span>' in lucia
    assert "pictogramas/menu.png" in lucia
    assert 'hx-swap="none"' in lucia and 'id="entrega-A01"' in lucia


def test_pa1_un_estudiante_dado_de_baja_no_sale(entra, mateo):
    menu.entregar(mateo, est("A06"))
    Usuario.objects.filter(estudiante__codigo_estudiante="A06").update(is_active=False)

    pagina = html(entra.get(url_clase(ptval(1))))
    assert "Leo" not in pagina and "Entregados 0 de 5" in pagina
    assert "0 de 5" in html(entra.get(URL))
    assert menu.resumen(reparto()).total == 8
    assert dar(entra, "A06").status_code == 404


def test_pa1_si_hay_dos_con_el_mismo_nombre_se_distinguen(entra):
    Usuario.objects.filter(estudiante__codigo_estudiante="A06").update(
        first_name="Lucía", last_name="Ruiz"
    )
    pagina = html(entra.get(url_clase(ptval(1))))
    assert "Lucía F." in pagina and "Lucía R." in pagina


def test_pa1_se_llega_desde_la_tarea_reparto_del_menu_ya_empezada(entra, mateo):
    asignacion = reparto().asignacion
    tarea = reverse("agenda:detalle", args=[asignacion.pk])
    assert "Dar el menú" not in html(entra.get(tarea))  # sin empezar

    Ejecucion.objects.create(asignacion=asignacion, fecha=HOY, estado=EstadoEjecucion.EN_CURSO)
    pagina = html(entra.get(tarea))
    assert f'href="{URL}"' in pagina and "Dar el menú" in pagina
    assert "Anotar quién come" not in pagina
    # Y desde las clases se vuelve a la tarea.
    assert f'href="{tarea}"' in html(entra.get(URL))


def test_pa1_entra_cualquier_dia_del_mes_aunque_hoy_no_le_toque(client, datos):
    """Su horario es solo los lunes, pero el reparto es de todo el mes: si un lunes no le da
    tiempo, sigue otro día."""
    lunes = repartir("A02", dias=[1])
    client.force_login(lunes.usuario)
    assert client.get(URL).status_code == 200


# --- PA2: marco que he entregado el menú a un compañero --------------------------------


def test_pa2_doy_el_menu_a_un_companero(entra, mateo):
    respuesta = dar(entra, "A01")

    assert respuesta.status_code == 302
    assert respuesta.url == f"{url_clase(ptval(1))}?ultimo=A01"
    entrega = EntregaMenu.objects.get(estudiante=est("A01"))
    assert entrega.reparto == reparto() and entrega.entregada_por == mateo.usuario

    pagina = html(entra.get(respuesta.url))
    assert "Entregados 1 de 6" in pagina and pagina.count("data-entregar") == 5
    assert 'Entregado<span class="visualmente-oculto"> a Lucía</span>' in pagina
    assert "data-pag-inicio" in pagina  # vuelve a la página de Lucía


def test_pa2_con_htmx_solo_cambia_su_sitio_y_el_recuento(entra):
    respuesta = dar(entra, "A03", HTTP_HX_REQUEST="true")

    assert respuesta.status_code == 200
    pagina = html(respuesta)
    for destino in ("menu-cuenta", "menu-acciones", "mensajes", "entrega-A03"):
        assert f'id="{destino}"' in pagina  # lo que cambia hx-select-oob
    assert 'menu__entregado" id="entrega-A03"' in pagina
    assert "Menú entregado a Sofía." in pagina  # lo que oye el lector de pantalla
    assert "Entregados 1 de 6" in pagina


def test_pa2_las_clases_cuentan_lo_entregado_y_terminada_con_todos(entra, mateo):
    for e in Estudiante.objects.filter(clase=ptval(2)):
        menu.entregar(mateo, e)
    menu.entregar(mateo, est("A01"))

    pagina = html(entra.get(URL))
    assert "Terminada" in pagina and "1 de 6" in pagina
    assert "<strong>4 de 9</strong>" in pagina
    assert 'Te faltan 5<span class="menu__palabra"> compañeros</span>.' in pagina
    # En la clase terminada, el pie lleva «Volver a las clases» como botón grande.
    pagina = html(entra.get(url_clase(ptval(2))))
    assert "data-entregar" not in pagina and "Entregados 3 de 3" in pagina
    assert f'class="boton boton--principal comedor__volver" href="{URL}"' in pagina


def test_pa2_con_todo_entregado_lo_dice_y_volver_es_el_boton_grande(entra, mateo):
    tarea = reverse("agenda:detalle", args=[reparto().asignacion_id])
    pie = html(entra.get(URL)).split('class="pie comedor__pie"')[1]
    assert f'class="boton boton--mediano comedor__volver" href="{tarea}"' in pie

    for e in Estudiante.objects.filter(clase__in=[ptval(1), ptval(2)]):
        menu.entregar(mateo, e)
    assert menu.resumen(reparto()).texto_faltan == "Has entregado todos los menús."
    pie = html(entra.get(URL)).split('class="pie comedor__pie"')[1]
    assert f'class="boton boton--principal comedor__volver" href="{tarea}"' in pie


def test_pa2_las_entregas_son_de_cada_mes(entra, mateo):
    """El mes que viene se vuelve a repartir a todos."""
    menu.entregar(mateo, est("A01"))
    siguiente = servicios.mes_siguiente(HOY)
    otro = RepartoMenu.objects.create(mes=siguiente)

    assert menu.clase_del_mes(otro, ptval(1)).entregados == 0
    assert menu.clase_del_mes(reparto(), ptval(1)).entregados == 1


# --- PA3: no puedo marcar dos veces la entrega al mismo compañero -----------------------


def test_pa3_la_segunda_vez_no_se_guarda_y_lo_dice(entra):
    dar(entra, "A05")
    respuesta = dar(entra, "A05", follow=True)

    assert EntregaMenu.objects.filter(estudiante=est("A05")).count() == 1
    assert "Ya le has dado el menú a Martina." in html(respuesta)


def test_pa3_con_htmx_lo_dice_sin_recargar(entra):
    dar(entra, "A05")
    respuesta = dar(entra, "A05", HTTP_HX_REQUEST="true")

    assert respuesta.status_code == 200
    pagina = html(respuesta)
    assert "Ya le has dado el menú a Martina." in pagina and 'role="alert"' in pagina
    assert 'menu__entregado" id="entrega-A05"' in pagina
    assert "Menú entregado a" not in pagina  # no anuncia una entrega que no ha hecho


def test_pa3_una_vez_entregado_ya_no_hay_boton(entra, mateo):
    menu.entregar(mateo, est("A04"))
    pagina = html(entra.get(url_clase(ptval(1))))

    entregar = reverse("centro:menu_entregar", args=[ptval(1).pk, "A04"])
    assert f'action="{entregar}"' not in pagina
    assert 'Entregado<span class="visualmente-oculto"> a Hugo</span>' in pagina


def test_pa3_el_servicio_no_deja_dar_dos_veces(mateo):
    menu.entregar(mateo, est("B01"))
    with pytest.raises(servicios.ErrorDeCentro, match="Ya le has dado el menú a Daniela."):
        menu.entregar(mateo, est("B01"))


def test_pa3_dos_toques_a_la_vez_dan_el_mismo_mensaje(mateo, monkeypatch):
    """El otro toque ha guardado la entrega justo después de la comprobación: el create choca
    con la restricción de la base de datos y se dice lo mismo, sin error del servidor."""
    daniela = est("B01")
    EntregaMenu.objects.create(reparto=reparto(), estudiante=daniela, entregada_por=mateo.usuario)
    buscar = menu._entrega_de
    vistas = []

    def aun_no_estaba(reparto_, companero):
        vistas.append(companero)
        return None if len(vistas) == 1 else buscar(reparto_, companero)

    monkeypatch.setattr(menu, "_entrega_de", aun_no_estaba)
    with pytest.raises(servicios.ErrorDeCentro, match="Ya le has dado el menú a Daniela."):
        menu.entregar(mateo, daniela)
    assert len(vistas) == 2
    assert EntregaMenu.objects.filter(estudiante=daniela).count() == 1


def test_pa3_la_base_de_datos_no_deja_dos_entregas_del_mismo_mes(mateo):
    menu.entregar(mateo, est("A01"))
    with pytest.raises(IntegrityError):
        EntregaMenu.objects.create(reparto=reparto(), estudiante=est("A01"))


# --- Si el administrador cambia al encargado a mitad de mes (HU-05-03, PA4) ---------------


def test_el_nuevo_encargado_ve_lo_que_entrego_el_anterior(client, entra, mateo):
    menu.entregar(mateo, est("A01"))
    sofia = repartir("A03")

    # El anterior ya no entra.
    assert entra.get(URL).status_code == 403
    assert dar(entra, "A04").status_code == 403

    client.force_login(sofia.usuario)
    pagina = html(client.get(url_clase(ptval(1))))
    assert "Entregados 1 de 6" in pagina
    assert 'Entregado<span class="visualmente-oculto"> a Lucía</span>' in pagina
    # Y no se lo vuelve a dar: lo dice sin dar a entender que lo dio ella.
    respuesta = dar(client, "A01", follow=True)
    assert "Lucía ya tiene el menú de este mes." in html(respuesta)
    assert EntregaMenu.objects.filter(estudiante=est("A01")).count() == 1

    dar(client, "A04")
    assert EntregaMenu.objects.get(estudiante=est("A04")).entregada_por == sofia.usuario


# --- Acceso: solo el que reparte el menú este mes -----------------------------------------


@pytest.mark.parametrize("codigo", ["A01", "B01"])
def test_otro_estudiante_no_entra(client, mateo, codigo):
    client.force_login(est(codigo).usuario)

    assert client.get(URL).status_code == 403
    assert client.get(url_clase(ptval(1))).status_code == 403
    assert dar(client, "A03").status_code == 403
    assert not EntregaMenu.objects.exists()


@pytest.mark.parametrize("usuario", ["admin", "tutor", "familiar"])
def test_un_adulto_no_entra(client, mateo, usuario):
    client.force_login(Usuario.objects.get(username=usuario))
    assert client.get(URL).status_code == 403
    assert dar(client, "A03").status_code == 403


def test_sin_sesion_va_a_la_portada(client, mateo):
    assert client.get(URL).status_code == 302
    assert dar(client, "A03").status_code == 302
    assert not EntregaMenu.objects.exists()


def test_sin_reparto_este_mes_no_entra(client, datos):
    """Mateo reparte el del mes que viene, no el de este."""
    mateo = repartir("A02", mes=servicios.mes_siguiente(HOY))
    client.force_login(mateo.usuario)

    assert menu.encargo_del_mes(mateo) is None
    assert client.get(URL).status_code == 403
    assert dar(client, "A01").status_code == 403


def test_si_se_quita_el_reparto_ya_no_entra(entra):
    servicios.quitar_reparto(HOY)
    assert entra.get(URL).status_code == 403


def test_con_la_asignacion_ya_acabada_no_entra(entra, mateo):
    reparto().asignacion.__class__.objects.filter(pk=reparto().asignacion_id).update(
        vigencia_hasta=HOY - timedelta(days=1), vigencia_desde=HOY - timedelta(days=2)
    )
    assert entra.get(URL).status_code == 403


def test_entregar_solo_con_post(entra):
    assert entra.get(reverse("centro:menu_entregar", args=[ptval(1).pk, "A01"])).status_code == 405


def test_el_codigo_tiene_que_ser_de_esa_clase(entra):
    assert dar(entra, "B01", clase=ptval(1)).status_code == 404
    assert not EntregaMenu.objects.exists()


def test_una_clase_sin_estudiantes_no_se_abre(entra):
    vacia = Clase.objects.create(nombre="Vacía", curso_escolar=ptval(1).curso_escolar)
    assert entra.get(url_clase(vacia)).status_code == 404


def test_sin_csrf_no_se_entrega(mateo):
    from django.test import Client

    cliente = Client(enforce_csrf_checks=True)
    cliente.force_login(mateo.usuario)
    assert dar(cliente, "A01").status_code == 403
    assert not EntregaMenu.objects.exists()


def test_un_toque_hace_las_mismas_consultas_aunque_el_centro_crezca(
    entra, django_assert_max_num_queries
):
    """Sesión, permiso, la entrega y la clase: no se recorre el centro entero en cada toque."""
    dar(entra, "A01")  # la primera vez crea cosas de la sesión
    with django_assert_max_num_queries(23):
        dar(entra, "A02", HTTP_HX_REQUEST="true")
