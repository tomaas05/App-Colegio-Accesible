import io
from datetime import date, time
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from apps.tareas import planificacion
from apps.tareas.models import Ambito, Asignacion, Tarea
from apps.usuarios.models import Clase, Estudiante

Usuario = get_user_model()


def _imagen_png_valida(nombre="nueva.png", color=(31, 111, 107)):
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), color=color).save(buffer, format="PNG")
    return SimpleUploadedFile(nombre, buffer.getvalue(), content_type="image/png")


class CrearTareaCasaTests(TestCase):
    def setUp(self):
        self.tutor = Usuario.objects.create_user(
            username="tutor_0307",
            first_name="Ana",
            last_name="Tutora",
            rol="tutor",
            password="password",
        )
        self.familiar = Usuario.objects.create_user(
            username="familiar_0307",
            first_name="Carmen",
            last_name="Madre",
            rol="familiar",
            password="password",
        )
        self.clase = Clase.objects.create(nombre="PTVAL 1", curso_escolar="2026-2027")
        self.usuario_est = Usuario.objects.create_user(
            username="est_0307",
            first_name="Lucía",
            last_name="Prueba",
            rol="estudiante",
            password="password",
        )
        self.estudiante = Estudiante.objects.create(
            usuario=self.usuario_est,
            codigo_estudiante="E0307",
            clase=self.clase,
            avatar="perro.png",
            tutor=self.tutor,
            familiar=self.familiar,
            fecha_alta_tutor=date.today(),
            fecha_alta_familiar=date.today(),
        )
        self.tarea_escolar = Tarea.objects.create(
            nombre="Sumas",
            ambito=Ambito.ESCOLAR,
            creador=self.tutor,
            descripcion_imagen="Libro",
            imagen="libro.png",
        )
        self.tarea_casa = Tarea.objects.create(
            nombre="Poner la mesa",
            ambito=Ambito.CASA,
            creador=self.familiar,
            descripcion_imagen="Mesa",
            imagen="mesa.png",
        )

    @patch("apps.tareas.views.choca_con_horario_escolar", return_value=False)
    def test_crear_tarea_tarde_y_aparece_en_agenda(self, _mock_horario):
        """PA1: Creo una tarea con una hora de tarde y aparece en la agenda del estudiante."""
        self.client.force_login(self.familiar)
        hoy = date.today()
        response = self.client.post(
            reverse("tareas:asignar_tarea"),
            {
                "tarea": self.tarea_casa.id,
                "estudiantes": [self.estudiante.pk],
                "hora_inicio": "18:00",
                "hora_fin": "18:30",
                "dias_semana": [str(hoy.isoweekday())],
                "vigencia_desde": hoy.isoformat(),
                "vigencia_hasta": hoy.isoformat(),
            },
        )
        self.assertEqual(response.status_code, 302)
        ocurrencias = planificacion.ocurrencias_del_dia(self.estudiante, hoy)
        self.assertEqual([o.asignacion.tarea.nombre for o in ocurrencias], ["Poner la mesa"])

    def test_consultar_catalogo_y_filtrar_por_ambito(self):
        """PA2: Consulto el catálogo del colegio y lo filtro por ámbito."""
        self.client.force_login(self.familiar)
        response = self.client.get(reverse("tareas:catalogo"), {"ambito": Ambito.ESCOLAR})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sumas")
        self.assertNotContains(response, "Poner la mesa")

    @patch("apps.tareas.views.choca_con_horario_escolar", return_value=False)
    def test_programar_tarea_del_catalogo_con_fecha_y_hora(self, _mock_horario):
        """PA3: Programo una tarea del catálogo con fecha y hora."""
        self.client.force_login(self.familiar)
        hoy = date.today()
        response = self.client.post(
            reverse("tareas:asignar_tarea_con_id", args=[self.tarea_escolar.id]),
            {
                "tarea": self.tarea_escolar.id,
                "estudiantes": [self.estudiante.pk],
                "hora_inicio": "17:00",
                "hora_fin": "17:30",
                "dias_semana": [str(hoy.isoweekday())],
                "vigencia_desde": hoy.isoformat(),
                "vigencia_hasta": hoy.isoformat(),
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Asignacion.objects.filter(
                tarea=self.tarea_escolar, estudiante=self.estudiante, asignado_por=self.familiar
            ).exists()
        )

    @patch("apps.tareas.views.choca_con_horario_escolar", return_value=True)
    def test_no_puede_crear_tareas_en_horario_escolar(self, _mock_horario):
        """PA4: No puedo crear tareas dentro del horario escolar."""
        self.client.force_login(self.familiar)
        response = self.client.post(
            reverse("tareas:asignar_tarea"),
            {
                "tarea": self.tarea_casa.id,
                "estudiantes": [self.estudiante.pk],
                "hora_inicio": "10:00",
                "hora_fin": "10:30",
                "dias_semana": ["1"],
                "vigencia_desde": date.today().isoformat(),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "horario escolar")
        self.assertFalse(Asignacion.objects.filter(asignado_por=self.familiar).exists())

    def test_familiar_modifica_y_borra_su_propia_tarea(self):
        """PA5: Modifico y borro una tarea que he creado yo."""
        self.client.force_login(self.familiar)
        imagen = _imagen_png_valida("nueva.png")
        resp_edit = self.client.post(
            reverse("tareas:editar_tarea", args=[self.tarea_casa.id]),
            {
                "nombre": "Recoger la mesa",
                "descripcion": "Platos al fregadero",
                "imagen": imagen,
                "descripcion_imagen": "Mesa recogida",
                "ambito": Ambito.CASA,
            },
        )
        self.assertEqual(resp_edit.status_code, 302)
        self.tarea_casa.refresh_from_db()
        self.assertEqual(self.tarea_casa.nombre, "Recoger la mesa")

        resp_del = self.client.post(reverse("tareas:eliminar_tarea", args=[self.tarea_casa.id]))
        self.assertEqual(resp_del.status_code, 302)
        self.assertFalse(Tarea.objects.filter(pk=self.tarea_casa.pk).exists())

    def test_tutor_ve_tareas_del_familiar_pero_no_puede_cambiarlas(self):
        """PA6: El tutor ve mis tareas pero no puede cambiarlas."""
        asignacion = Asignacion.objects.create(
            tarea=self.tarea_casa,
            estudiante=self.estudiante,
            asignado_por=self.familiar,
            hora_inicio=time(19, 0),
            hora_fin=time(19, 30),
            dias_semana=[1],
            vigencia_desde=date.today(),
        )
        self.client.force_login(self.tutor)
        resp_lista = self.client.get(reverse("tareas:tareas_planificadas"))
        self.assertEqual(resp_lista.status_code, 200)
        self.assertContains(resp_lista, "Poner la mesa")
        self.assertEqual(
            self.client.get(reverse("tareas:editar_asignacion", args=[asignacion.id])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse("tareas:editar_tarea", args=[self.tarea_casa.id])).status_code,
            403,
        )


# --- Borrar del catálogo (revisión de la PR #55) ----------------------------------------
# Borrar una tarea borra en cascada sus asignaciones: solo la borra quien la creó y no si
# otra persona la tiene en la agenda de algún alumno.


@pytest.mark.django_db
def test_un_tutor_no_borra_una_tarea_que_no_es_suya(client, datos):
    tutor = get_user_model().objects.get(username="tutor")
    admin = get_user_model().objects.get(username="admin")
    # Una tarea del centro creada por el administrador y ya en la agenda de un alumno.
    plantilla = Asignacion.objects.select_related("tarea").first()
    ajena = plantilla.tarea  # una copia, con su imagen, creada por el administrador
    ajena.pk = None
    ajena.nombre = "Visita guiada"
    ajena.creador = admin
    ajena.save()
    plantilla.pk = None
    plantilla.tarea = ajena
    plantilla.asignado_por = admin
    plantilla.save()
    n = ajena.asignaciones.count()
    client.force_login(tutor)
    assert client.post(reverse("tareas:eliminar_tarea", args=[ajena.pk])).status_code == 403
    assert Tarea.objects.filter(pk=ajena.pk).exists()
    assert ajena.asignaciones.count() == n
    html = client.get(reverse("tareas:catalogo")).content.decode()
    assert reverse("tareas:eliminar_tarea", args=[ajena.pk]) not in html


@pytest.mark.django_db
def test_no_se_borra_una_tarea_propia_que_otro_ha_planificado(client, datos):
    tutor = get_user_model().objects.get(username="tutor")
    ajena = Asignacion.objects.exclude(asignado_por=tutor).select_related("tarea").first()
    tarea = ajena.tarea
    tarea.creador = tutor  # es suya, pero otra persona la tiene en la agenda de un alumno
    tarea.save(update_fields=["creador"])
    client.force_login(tutor)
    respuesta = client.post(reverse("tareas:eliminar_tarea", args=[tarea.pk]), follow=True)
    assert Tarea.objects.filter(pk=tarea.pk).exists()
    assert Asignacion.objects.filter(pk=ajena.pk).exists()
    assert "no se puede borrar" in respuesta.content.decode()
