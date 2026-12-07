from datetime import date, time
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.tareas import planificacion
from apps.tareas.models import Ambito, Asignacion, EstadoAprobacion, PermisoOcio, Tarea
from apps.usuarios.models import Clase, Estudiante

Usuario = get_user_model()


class CrearTareaOcioTests(TestCase):
    def setUp(self):
        self.tutor = Usuario.objects.create_user(
            username="tutor_0309", first_name="Ana", rol="tutor", password="password"
        )
        self.clase = Clase.objects.create(nombre="PTVAL 1", curso_escolar="2026-2027")
        self.usuario_est = Usuario.objects.create_user(
            username="est_0309", first_name="Lucía", rol="estudiante", password="password"
        )
        self.estudiante = Estudiante.objects.create(
            usuario=self.usuario_est,
            codigo_estudiante="E0309",
            clase=self.clase,
            avatar="perro.png",
            tutor=self.tutor,
            fecha_alta_tutor=date.today(),
        )
        self.permiso = PermisoOcio.objects.create(
            estudiante=self.estudiante, permitido=True, actualizado_por=self.tutor
        )

    @patch("apps.tareas.views.choca_con_horario_escolar", return_value=False)
    @patch("apps.tareas.views.pictogramas.obtener")
    def test_crear_tarea_ocio_con_pictograma_y_hora(self, mock_picto, _mock_horario):
        """PA1: Creo una tarea de ocio eligiendo un pictograma y una hora."""
        mock_picto.return_value = SimpleUploadedFile("picto.png", b"img", content_type="image/png")
        self.client.force_login(self.usuario_est)
        hoy = date.today()
        response = self.client.post(
            reverse("tareas:crear_tarea_ocio"),
            {
                "arasaac_id_ocio": "1234",
                "descripcion_imagen": "Jugar al fútbol",
                "fecha": hoy.isoformat(),
                "hora_inicio": "17:00",
                "hora_fin": "18:00",
            },
        )
        self.assertEqual(response.status_code, 302)
        asig = Asignacion.objects.get(estudiante=self.estudiante)
        self.assertEqual(asig.tarea.nombre, "Jugar al fútbol")
        self.assertEqual(asig.tarea.ambito, Ambito.OCIO)
        self.assertEqual(asig.estado_aprobacion, EstadoAprobacion.PENDIENTE)

    @patch("apps.tareas.views.choca_con_horario_escolar", return_value=False)
    @patch("apps.tareas.views.pictogramas.obtener")
    def test_crear_tarea_ocio_con_nombre_y_pictograma(self, mock_picto, _mock_horario):
        """PA2: Creo una tarea de ocio escribiendo un nombre y eligiendo un pictograma."""
        mock_picto.return_value = SimpleUploadedFile("picto.png", b"img", content_type="image/png")
        self.client.force_login(self.usuario_est)
        hoy = date.today()
        response = self.client.post(
            reverse("tareas:crear_tarea_ocio"),
            {
                "nombre": "Dibujar cómics",
                "arasaac_id_ocio": "5678",
                "descripcion_imagen": "Dibujar",
                "fecha": hoy.isoformat(),
                "hora_inicio": "18:00",
                "hora_fin": "18:45",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Tarea.objects.filter(nombre="Dibujar cómics", creador=self.usuario_est).exists()
        )

    def test_tarea_ocio_no_aparece_en_agenda_hasta_aprobarse(self):
        """PA3: La tarea no aparece en mi agenda hasta que la aprueban."""
        hoy = date.today()
        tarea = Tarea.objects.create(
            nombre="Ver dibujos",
            ambito=Ambito.OCIO,
            creador=self.usuario_est,
            descripcion_imagen="Televisión",
            imagen="tv.png",
        )
        Asignacion.objects.create(
            tarea=tarea,
            estudiante=self.estudiante,
            asignado_por=self.usuario_est,
            hora_inicio=time(17, 0),
            hora_fin=time(17, 30),
            dias_semana=[hoy.isoweekday()],
            vigencia_desde=hoy,
            vigencia_hasta=hoy,
            estado_aprobacion=EstadoAprobacion.PENDIENTE,
        )
        self.assertEqual(planificacion.ocurrencias_del_dia(self.estudiante, hoy), [])

    @patch("apps.tareas.views.choca_con_horario_escolar", return_value=False)
    def test_modificar_y_borrar_tarea_ocio_propia(self, _mock_horario):
        """PA4: Modifico o borro una tarea de ocio mía."""
        hoy = date.today()
        tarea = Tarea.objects.create(
            nombre="Pintar",
            ambito=Ambito.OCIO,
            creador=self.usuario_est,
            descripcion_imagen="Pincel",
            imagen="pincel.png",
        )
        asig = Asignacion.objects.create(
            tarea=tarea,
            estudiante=self.estudiante,
            asignado_por=self.usuario_est,
            hora_inicio=time(17, 0),
            hora_fin=time(17, 30),
            dias_semana=[hoy.isoweekday()],
            vigencia_desde=hoy,
            vigencia_hasta=hoy,
            estado_aprobacion=EstadoAprobacion.PENDIENTE,
        )
        self.client.force_login(self.usuario_est)
        resp_edit = self.client.post(
            reverse("tareas:editar_tarea_ocio", args=[asig.id]),
            {
                "nombre": "Pintar acuarelas",
                "descripcion_imagen": "Pincel",
                "fecha": hoy.isoformat(),
                "hora_inicio": "17:30",
                "hora_fin": "18:00",
            },
        )
        self.assertEqual(resp_edit.status_code, 302)
        tarea.refresh_from_db()
        self.assertEqual(tarea.nombre, "Pintar acuarelas")

        resp_del = self.client.post(reverse("tareas:eliminar_tarea_ocio", args=[asig.id]))
        self.assertEqual(resp_del.status_code, 302)
        self.assertFalse(Asignacion.objects.filter(pk=asig.pk).exists())

    def test_sin_permiso_del_tutor_no_puede_crear_tareas_ocio(self):
        """PA5: Sin permiso del tutor no puedo crear tareas de ocio."""
        self.permiso.permitido = False
        self.permiso.save()
        self.client.force_login(self.usuario_est)
        response = self.client.get(reverse("tareas:crear_tarea_ocio"))
        self.assertEqual(response.status_code, 403)

    @patch("apps.tareas.views.choca_con_horario_escolar", return_value=True)
    def test_no_puede_crear_tarea_ocio_en_horario_escolar(self, _mock_horario):
        """PA6: No puedo crear una tarea de ocio dentro del horario escolar."""
        self.client.force_login(self.usuario_est)
        hoy = date.today()
        response = self.client.post(
            reverse("tareas:crear_tarea_ocio"),
            {
                "nombre": "Jugar",
                "arasaac_id_ocio": "1234",
                "descripcion_imagen": "Jugar",
                "fecha": hoy.isoformat(),
                "hora_inicio": "10:00",
                "hora_fin": "10:30",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "horario escolar")
        self.assertFalse(Asignacion.objects.filter(estudiante=self.estudiante).exists())
        print("FORM ERRORS:", response.context["form"].errors if response.context else None)


# --- El buscador de pictogramas en «Crear tarea de ocio» (revisión de la PR #55) ----------
# Los resultados llevan el nombre del campo de la página: si el de ocio no estuviera en la
# lista, saldrían como «arasaac_id_tarea» y el pictograma elegido no llegaría al formulario.

BUSCAR_PICTO = reverse("pictogramas:buscar")


@pytest.mark.django_db
def test_el_buscador_devuelve_el_campo_de_la_tarea_de_ocio(client, datos, arasaac):
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    PermisoOcio.objects.update_or_create(estudiante=lucia, defaults={"permitido": True})
    client.force_login(lucia.usuario)
    html = client.get(BUSCAR_PICTO, {"q_picto": "perro", "campo": "arasaac_id_ocio"})
    html = html.content.decode()
    assert 'name="arasaac_id_ocio" value="2349"' in html
    assert 'id="estado-arasaac_id_ocio"' in html
    assert "arasaac_id_tarea" not in html


@pytest.mark.django_db
def test_sin_permiso_de_ocio_el_estudiante_no_busca_pictogramas(client, datos, arasaac):
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    client.force_login(lucia.usuario)
    respuesta = client.get(BUSCAR_PICTO, {"q_picto": "perro", "campo": "arasaac_id_ocio"})
    assert respuesta.status_code == 403
    assert arasaac.pedidas == []
