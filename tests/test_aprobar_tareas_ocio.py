from datetime import date, time
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.tareas import planificacion
from apps.tareas.models import Ambito, Asignacion, EstadoAprobacion, PermisoOcio, Tarea
from apps.usuarios.models import Clase, Estudiante
from apps.usuarios.navegacion import opciones_de

Usuario = get_user_model()


class AprobarTareasOcioTests(TestCase):
    def setUp(self):
        self.tutor = Usuario.objects.create_user(
            username="tutor_0310", first_name="Ana", rol="tutor", password="password"
        )
        self.familiar = Usuario.objects.create_user(
            username="fam_0310", first_name="Carmen", rol="familiar", password="password"
        )
        self.clase = Clase.objects.create(nombre="PTVAL 1", curso_escolar="2026-2027")
        self.usuario_est = Usuario.objects.create_user(
            username="est_0310", first_name="Lucía", rol="estudiante", password="password"
        )
        self.estudiante = Estudiante.objects.create(
            usuario=self.usuario_est,
            codigo_estudiante="E0310",
            clase=self.clase,
            avatar="perro.png",
            tutor=self.tutor,
            familiar=self.familiar,
            fecha_alta_tutor=date.today(),
            fecha_alta_familiar=date.today(),
        )
        self.hoy = date.today()
        self.tarea_ocio = Tarea.objects.create(
            nombre="Escuchar música",
            ambito=Ambito.OCIO,
            creador=self.usuario_est,
            descripcion_imagen="Música",
            imagen="musica.png",
        )
        self.asignacion = Asignacion.objects.create(
            tarea=self.tarea_ocio,
            estudiante=self.estudiante,
            asignado_por=self.usuario_est,
            hora_inicio=time(17, 0),
            hora_fin=time(17, 30),
            dias_semana=[self.hoy.isoweekday()],
            vigencia_desde=self.hoy,
            vigencia_hasta=self.hoy,
            estado_aprobacion=EstadoAprobacion.PENDIENTE,
        )

    def test_tutor_da_y_quita_permiso_de_ocio(self):
        """PA1: Como tutor, doy permiso
        y puede crear tareas de ocio; se lo quito y deja de poder."""
        self.client.force_login(self.tutor)
        self.client.post(
            reverse("tareas:permisos_ocio"),
            {"estudiante_id": self.estudiante.pk, "permitido": "1"},
        )
        self.client.force_login(self.usuario_est)
        self.assertEqual(self.client.get(reverse("tareas:crear_tarea_ocio")).status_code, 200)

        self.client.force_login(self.tutor)
        self.client.post(
            reverse("tareas:permisos_ocio"),
            {"estudiante_id": self.estudiante.pk, "permitido": "0"},
        )
        self.client.force_login(self.usuario_est)
        self.assertEqual(self.client.get(reverse("tareas:crear_tarea_ocio")).status_code, 403)

    def test_ver_tareas_ocio_pendientes(self):
        """PA2: Veo las tareas de ocio pendientes de aprobar de mi estudiante (tutor y familiar)."""
        for adulto in (self.tutor, self.familiar):
            self.client.force_login(adulto)
            response = self.client.get(reverse("tareas:tareas_ocio_pendientes"))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Escuchar música")
            print("PENDIENTES:", list(response.context["pendientes"]) if response.context else None)

    def test_aprobar_tarea_ocio_aparece_en_agenda(self):
        """PA3: Apruebo una y aparece en su agenda."""
        self.client.force_login(self.familiar)
        response = self.client.post(
            reverse("tareas:resolver_tarea_ocio", args=[self.asignacion.id, "aprobar"])
        )
        self.assertEqual(response.status_code, 302)
        self.asignacion.refresh_from_db()
        self.assertEqual(self.asignacion.estado_aprobacion, EstadoAprobacion.APROBADA)
        ocurrencias = planificacion.ocurrencias_del_dia(self.estudiante, self.hoy)
        self.assertEqual([o.asignacion.pk for o in ocurrencias], [self.asignacion.pk])

    def test_rechazar_tarea_ocio_no_aparece_en_agenda(self):
        """PA4: Rechazo una y no aparece."""
        self.client.force_login(self.tutor)
        response = self.client.post(
            reverse("tareas:resolver_tarea_ocio", args=[self.asignacion.id, "rechazar"])
        )
        self.assertEqual(response.status_code, 302)
        self.asignacion.refresh_from_db()
        self.assertEqual(self.asignacion.estado_aprobacion, EstadoAprobacion.RECHAZADA)
        self.assertEqual(planificacion.ocurrencias_del_dia(self.estudiante, self.hoy), [])

    @patch("apps.tareas.views.choca_con_horario_escolar", return_value=False)
    def test_si_estudiante_cambia_tarea_aprobada_vuelve_a_pendiente(self, _mock_horario):
        """PA5: Si el estudiante cambia una tarea aprobada, vuelve a quedar pendiente."""
        PermisoOcio.objects.create(estudiante=self.estudiante, permitido=True)
        self.asignacion.estado_aprobacion = EstadoAprobacion.APROBADA
        self.asignacion.save()

        self.client.force_login(self.usuario_est)
        response = self.client.post(
            reverse("tareas:editar_tarea_ocio", args=[self.asignacion.id]),
            {
                "nombre": "Escuchar música clásica",
                "descripcion_imagen": "Música",
                "fecha": self.hoy.isoformat(),
                "hora_inicio": "17:30",
                "hora_fin": "18:00",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.asignacion.refresh_from_db()
        self.assertEqual(self.asignacion.estado_aprobacion, EstadoAprobacion.PENDIENTE)
        self.assertEqual(planificacion.ocurrencias_del_dia(self.estudiante, self.hoy), [])


# --- Navegación (revisión de la PR #55) -------------------------------------------------
# Una sola entrada «Tareas de ocio» en el menú del tutor, para que el panel quepa con 12 px
# entre enlaces; los permisos se abren desde ella y solo el tutor los ve.


@pytest.mark.django_db
def test_el_tutor_llega_a_los_permisos_desde_las_tareas_de_ocio(client, datos):
    tutor = get_user_model().objects.get(username="tutor")
    textos = [o["texto"] for o in opciones_de(tutor.rol)]
    assert "Tareas de ocio" in textos and "Permisos de ocio" not in textos
    client.force_login(tutor)
    html = client.get(reverse("tareas:tareas_ocio_pendientes")).content.decode()
    assert reverse("tareas:permisos_ocio") in html
    html = client.get(reverse("tareas:permisos_ocio")).content.decode()
    assert reverse("tareas:tareas_ocio_pendientes") in html  # «‹ Tareas de ocio»


@pytest.mark.django_db
def test_el_familiar_no_ve_el_enlace_a_los_permisos(client, datos):
    client.force_login(get_user_model().objects.get(username="familiar"))
    html = client.get(reverse("tareas:tareas_ocio_pendientes")).content.decode()
    assert reverse("tareas:permisos_ocio") not in html
