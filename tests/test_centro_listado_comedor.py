"""HU-05-05 · Generar el listado del comedor en PDF (AGENDA-282).

El administrador elige un día y ve, por clase, quién come y quién no (B68), y descarga el PDF
para la cocina. Datos de prueba (cargar_datos_prueba): dos días lectivos antes del último, uno
completo (no comen Leo y Vega) y otro incompleto (PTVAL 2 sin terminar: Daniela come, Pablo
no y Vega sin marcar; en PTVAL 1 no come Martina).

Las fechas no dependen del día en que se lanzan: los dos días anotados se leen de la base de
datos y «hoy» se fija con monkeypatch donde importa.
"""

import io
import re
from collections import Counter
from datetime import date, timedelta

import pytest
from django.urls import reverse
from pypdf import PdfReader

from apps.centro import listado, servicios
from apps.centro.models import AsistenciaComedor, ClaseComedorTerminada
from apps.usuarios.models import Estudiante, Usuario

pytestmark = pytest.mark.django_db

PANTALLA = reverse("centro:comedor_listado")
PDF = reverse("centro:comedor_listado_pdf")


def como(client, usuario):
    client.force_login(Usuario.objects.get(username=usuario))
    return client


def lectivo_antes(dia):
    dia -= timedelta(days=1)
    while dia.isoweekday() > 5:
        dia -= timedelta(days=1)
    return dia


@pytest.fixture
def dias(datos):
    """(completo, incompleto): los dos días con el comedor anotado en los datos de prueba."""
    terminadas = Counter(ClaseComedorTerminada.objects.values_list("fecha", flat=True))
    completo = next(d for d, n in terminadas.items() if n == 2)
    incompleto = next(d for d, n in terminadas.items() if n == 1)
    return completo, incompleto


@pytest.fixture
def admin(client, datos):
    return como(client, "admin")


def html(respuesta):
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def texto_pdf(respuesta):
    """El texto del PDF, con los saltos de línea (el título y las celdas se parten) como
    espacios."""
    lector = PdfReader(io.BytesIO(respuesta.content))
    return " ".join(" ".join(pagina.extract_text().split()) for pagina in lector.pages)


def titulo(dia):
    """El título de la vista previa: «Vista previa del» (para el lector) y la fecha."""
    corto = listado.del_dia(dia).texto_corto
    return (
        f"Vista previa del </span>{corto[0].upper()}{corto[1:]}"
        f'<span class="listado__ancho"> de {dia.year}</span>'
    )


def fila_total(pagina):
    """La última fila de la tabla: «Total del centro»."""
    return pagina.split("data-listado-total>")[1].split("</tr>")[0]


def un_dia_sin_nada(dias):
    """Un día lectivo anterior a los dos anotados (no tiene ninguna marca)."""
    return lectivo_antes(min(dias))


# --- Los datos de prueba ------------------------------------------------------------------


def test_los_datos_traen_un_dia_completo_y_otro_incompleto(dias):
    completo, incompleto = dias
    assert completo < incompleto
    assert completo.isoweekday() <= 5 and incompleto.isoweekday() <= 5
    assert lectivo_antes(incompleto) == completo
    assert AsistenciaComedor.objects.filter(fecha=completo).count() == 9
    assert AsistenciaComedor.objects.filter(fecha=incompleto).count() == 8


# --- La pantalla (B68) --------------------------------------------------------------------


def test_sin_dia_se_ve_el_de_hoy(admin, dias, monkeypatch):
    completo, _ = dias
    monkeypatch.setattr(servicios, "hoy", lambda: completo)
    pagina = html(admin.get(PANTALLA))
    assert '<h1 id="titulo">Listado del comedor</h1>' in pagina
    assert f'value="{completo:%Y-%m-%d}"' in pagina
    assert titulo(completo) in pagina
    assert "Descargar PDF" in pagina


def test_un_dia_completo_por_clase_con_su_tutor(admin, dias):
    completo, _ = dias
    pagina = html(admin.get(PANTALLA, {"dia": completo.isoformat()}))
    tabla = pagina.split('id="clases-listado"')[1].split("</tbody>")[0]
    ptval1, ptval2, total = tabla.split("<tr")[1:]
    assert "PTVAL 1" in ptval1 and "A. Martín" in ptval1
    assert "<b>5</b> · Hugo, Lucía, Martina, Mateo y Sofía" in ptval1
    assert "<b>1</b> · Leo" in ptval1
    assert "PTVAL 2" in ptval2 and "P. Gómez" in ptval2
    assert "<b>2</b> · Daniela y Pablo" in ptval2 and "<b>1</b> · Vega" in ptval2
    # El total, en el título (como en el PDF) y en la última fila.
    assert ": 7 comen</h2>" in pagina
    assert "Total del centro" in total
    assert 'data-columna="Come"><b>7</b></td>' in total
    assert 'data-columna="No come"><b>2</b></td>' in total
    # Completo: ni aviso, ni «Sin terminar», ni columna «Sin marcar», ni «hasta ahora».
    for no in ("Listado incompleto", "Sin terminar", "Sin marcar", "hasta ahora"):
        assert no not in pagina
    assert f"{PDF}?dia={completo:%Y-%m-%d}" in pagina
    assert f'download="comedor-{completo:%Y-%m-%d}.pdf"' in pagina


def test_un_dia_incompleto_lo_dice(admin, dias):
    _, incompleto = dias
    pagina = html(admin.get(PANTALLA, {"dia": incompleto.isoformat()}))
    assert "Listado incompleto: faltan por anotar PTVAL 2." in pagina
    assert pagina.count('class="listado__sin-terminar">Sin terminar<') == 1
    ptval2 = pagina.split('id="clases-listado"')[1].split("<tr")[2]
    assert "Sin terminar" in ptval2
    assert 'data-columna="Sin marcar"><b>1</b> · Vega' in ptval2
    assert ': 6 comen<span class="listado__ancho"> hasta ahora</span></h2>' in pagina
    total = fila_total(pagina)
    assert 'data-columna="Come"><b>6</b> hasta ahora</td>' in total
    assert 'data-columna="No come"><b>2</b></td>' in total
    assert 'data-columna="Sin marcar"><b>1</b></td>' in total


def test_si_faltan_varias_clases_las_nombra_todas(admin, dias):
    _, incompleto = dias
    ClaseComedorTerminada.objects.filter(fecha=incompleto).delete()
    pagina = html(admin.get(PANTALLA, {"dia": incompleto.isoformat()}))
    assert "Listado incompleto: faltan por anotar PTVAL 1 y PTVAL 2." in pagina
    assert pagina.count(">Sin terminar<") == 2


def test_sin_nada_anotado_una_frase_y_sin_pdf(admin, dias):
    pagina = html(admin.get(PANTALLA, {"dia": un_dia_sin_nada(dias).isoformat()}))
    assert "Ese día no se anotó nada en el comedor." in pagina
    assert "clases-listado" not in pagina and "Descargar PDF" not in pagina


def test_hoy_sin_nada_anotado(admin, dias, monkeypatch):
    hoy = un_dia_sin_nada(dias)
    monkeypatch.setattr(servicios, "hoy", lambda: hoy)
    assert "Todavía no se ha anotado nada en el comedor de hoy." in html(admin.get(PANTALLA))


def test_un_dia_que_no_ha_llegado(admin, dias, monkeypatch):
    completo, _ = dias
    monkeypatch.setattr(servicios, "hoy", lambda: completo)
    manana = completo + timedelta(days=1 if completo.isoweekday() < 5 else 3)
    pagina = html(admin.get(PANTALLA, {"dia": manana.isoformat()}))
    assert "Ese día todavía no ha llegado: aún no hay nada anotado." in pagina


def test_el_fin_de_semana_no_hay_comedor(admin, dias):
    completo, _ = dias
    sabado = completo + timedelta(days=6 - completo.isoweekday())
    pagina = html(admin.get(PANTALLA, {"dia": sabado.isoformat()}))
    assert "Ese día no hay comedor: es fin de semana." in pagina
    assert "Descargar PDF" not in pagina


@pytest.mark.parametrize("dia", ["ayer", "2026-13-01", "2026-02-30"])
def test_una_fecha_no_valida_lo_dice_y_ensena_hoy(admin, dias, monkeypatch, dia):
    completo, _ = dias
    monkeypatch.setattr(servicios, "hoy", lambda: completo)
    pagina = html(admin.get(PANTALLA, {"dia": dia}))
    assert "Esa fecha no es válida." in pagina
    assert 'aria-invalid="true"' in pagina
    assert titulo(completo) in pagina


def test_con_dos_tutores_en_la_clase_no_se_pone_ninguno(admin, dias):
    """`comedor.por_clase` (Javi) no pone tutor si la clase tiene más de uno (HU-01-05)."""
    completo, _ = dias
    daniela = Estudiante.objects.get(codigo_estudiante="B01")
    daniela.tutor = Usuario.objects.get(username="tutor")
    daniela.save()
    filas = listado.del_dia(completo).filas
    assert [(f.clase, f.tutor) for f in filas] == [("PTVAL 1", "A. Martín"), ("PTVAL 2", "")]


def test_si_se_repite_el_nombre_va_la_inicial_del_apellido(admin, dias):
    completo, _ = dias
    Usuario.objects.filter(username="est-a02").update(first_name="Lucía")  # Mateo García
    ptval1 = listado.del_dia(completo).filas[0]
    assert "Lucía F." in ptval1.comen and "Lucía G." in ptval1.comen


def test_los_estudiantes_dados_de_baja_no_salen(admin, dias):
    completo, _ = dias
    Usuario.objects.filter(username="est-a06").update(is_active=False)  # Leo, no come
    ptval1 = listado.del_dia(completo).filas[0]
    assert ptval1.no_comen == []


# --- El PDF ---------------------------------------------------------------------------------


def test_el_pdf_de_un_dia_completo(admin, dias):
    completo, _ = dias
    respuesta = admin.get(PDF, {"dia": completo.isoformat()})
    assert respuesta.status_code == 200
    assert respuesta["Content-Type"] == "application/pdf"
    assert (
        respuesta["Content-Disposition"]
        == f'attachment; filename="comedor-{completo:%Y-%m-%d}.pdf"'
    )
    texto = texto_pdf(respuesta)
    dia = listado.del_dia(completo).texto_dia
    # Título con la fecha y el total.
    assert f"Comedor del {dia}: 7 comen" in texto
    for parte in ("Clase", "Come", "No come", "PTVAL 1", "A. Martín", "PTVAL 2", "P. Gómez"):
        assert parte in texto
    for nombre in ("Hugo", "Lucía", "Martina", "Mateo", "Sofía", "Leo", "Daniela", "Pablo"):
        assert nombre in texto
    assert "Total del centro" in texto
    assert "Sin terminar" not in texto and "incompleto" not in texto


def test_el_pdf_es_texto_a4_con_titulo_e_idioma(admin, dias):
    completo, _ = dias
    respuesta = admin.get(PDF, {"dia": completo.isoformat()})
    lector = PdfReader(io.BytesIO(respuesta.content))
    pagina = lector.pages[0]
    assert (round(float(pagina.mediabox.width)), round(float(pagina.mediabox.height))) == (
        595,
        842,
    )
    dia = listado.del_dia(completo).texto_dia
    assert lector.metadata.title == f"Listado del comedor del {dia}"
    assert re.search(rb"/Lang \(es-ES\)", respuesta.content)
    assert pagina.extract_text().strip()  # texto de verdad, no una imagen


def test_el_pdf_de_un_dia_incompleto(admin, dias):
    _, incompleto = dias
    texto = texto_pdf(admin.get(PDF, {"dia": incompleto.isoformat()}))
    assert "Listado incompleto: faltan por anotar PTVAL 2." in texto
    assert "Sin terminar" in texto and "Sin marcar" in texto and "Vega" in texto
    assert "6 comen hasta ahora" in texto


def test_el_pdf_sin_nada_anotado_es_una_frase(admin, dias):
    texto = texto_pdf(admin.get(PDF, {"dia": un_dia_sin_nada(dias).isoformat()}))
    assert "Ese día no se anotó nada en el comedor." in texto
    assert "Total del centro" not in texto


def test_el_pdf_solo_lleva_nombre_clase_y_si_come(admin, dias):
    """Nada de dietas, alergias ni datos médicos; ni apellidos ni códigos de estudiante."""
    for dia in dias:
        texto = texto_pdf(admin.get(PDF, {"dia": dia.isoformat()})).lower()
        for prohibido in ("dieta", "alergia", "médic", "medic"):
            assert prohibido not in texto
        for apellido in ("fernández", "garcía", "moreno", "torres"):
            assert apellido not in texto
        assert not re.search(r"\b[ab]0\d\b", texto)


@pytest.mark.parametrize("dia", ["", "ayer", "2026-13-01", "2026-02-30", "20261105", "2026-W45"])
def test_el_pdf_con_una_fecha_no_valida_da_400(admin, datos, dia):
    respuesta = admin.get(PDF, {"dia": dia} if dia else {})
    assert respuesta.status_code == 400
    assert "AAAA-MM-DD" in respuesta.content.decode()


# --- Quién entra --------------------------------------------------------------------------


@pytest.mark.parametrize("url", [PANTALLA, PDF + "?dia=2026-11-05"])
@pytest.mark.parametrize("quien", ["tutor", "tutor2", "profesional", "familiar", "est-a01"])
def test_solo_el_administrador(client, datos, url, quien):
    assert como(client, quien).get(url).status_code == 403


@pytest.mark.parametrize("url", [PANTALLA, PDF + "?dia=2026-11-05"])
def test_sin_sesion_a_la_portada(client, datos, url):
    respuesta = client.get(url)
    assert respuesta.status_code == 302 and respuesta["Location"].startswith(reverse("inicio"))


def test_solo_se_lee(admin, dias):
    completo, _ = dias
    assert admin.post(PANTALLA, {"dia": completo.isoformat()}).status_code == 405
    assert admin.post(PDF + f"?dia={completo:%Y-%m-%d}").status_code == 405


# --- Cómo se llega ------------------------------------------------------------------------


def test_esta_en_el_menu_del_administrador_y_en_comedor(admin, datos):
    assert f'href="{PANTALLA}"' in html(admin.get(reverse("usuarios:panel")))
    assert f'href="{PANTALLA}"' in html(admin.get(reverse("centro:comedor")))


def test_en_el_panel_lateral_va_dentro_de_comedor_y_menu(admin, datos):
    """No es una opción más del lateral (no cabría entero): se marca «Comedor y menú»."""
    pagina = html(admin.get(PANTALLA))
    lateral = pagina.split('id="lateral"')[1].split("</aside>")[0]
    assert f'href="{PANTALLA}"' not in lateral
    comedor = reverse("centro:comedor")
    assert f'lateral__enlace lateral__enlace--seccion" href="{comedor}"' in lateral
    assert lateral.count('<a class="lateral__enlace') == 8  # Inicio y siete opciones


def test_el_listado_no_cambia_nada(admin, dias):
    antes = list(AsistenciaComedor.objects.values_list("pk", "come"))
    for dia in (*dias, date(2026, 11, 7)):
        admin.get(PANTALLA, {"dia": dia.isoformat()})
        admin.get(PDF, {"dia": dia.isoformat()})
    assert list(AsistenciaComedor.objects.values_list("pk", "come")) == antes
