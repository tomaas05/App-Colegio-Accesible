from django.urls import path

from . import views

app_name = "tareas"

urlpatterns = [
    path("crear/", views.crear_tarea, name="crear_tarea"),
    path("anadir-paso/", views.anadir_paso, name="anadir_paso"),
    path("catalogo/", views.catalogo_tareas, name="catalogo"),
    path("asignar/", views.asignar_tarea, name="asignar_tarea"),
    path("asignar/<int:tarea_id>/", views.asignar_tarea, name="asignar_tarea_con_id"),
    # Reunión del 10/12: lo que ya tienen esos días, mientras se asigna (HTMX).
    path("asignar/ya-tiene/", views.asignar_ya_tiene, name="asignar_ya_tiene"),
    path("<int:tarea_id>/plan-b/", views.plan_b, name="plan_b"),
    path("planificadas/", views.tareas_planificadas, name="tareas_planificadas"),
    path(
        "asignaciones/<int:asignacion_id>/editar/",
        views.editar_asignacion,
        name="editar_asignacion",
    ),
    path(
        "asignaciones/<int:asignacion_id>/no-se-puede/",
        views.no_se_puede,
        name="no_se_puede",
    ),
    path(
        "asignaciones/<int:asignacion_id>/cancelar/",
        views.cancelar_asignacion,
        name="confirmar_cancelacion",
    ),
    path("<int:tarea_id>/pasos/", views.editar_pasos_tarea, name="editar_pasos_tarea"),
    # HU-03-07: editar y borrar tareas propias
    path("<int:tarea_id>/editar/", views.editar_tarea, name="editar_tarea"),
    path("<int:tarea_id>/eliminar/", views.eliminar_tarea, name="eliminar_tarea"),
    # HU-03-09: tareas de ocio del estudiante
    path("ocio/", views.mis_tareas_ocio, name="mis_tareas_ocio"),
    path("ocio/crear/", views.crear_tarea_ocio, name="crear_tarea_ocio"),
    path("ocio/<int:asignacion_id>/editar/", views.editar_tarea_ocio, name="editar_tarea_ocio"),
    path(
        "ocio/<int:asignacion_id>/eliminar/", views.eliminar_tarea_ocio, name="eliminar_tarea_ocio"
    ),
    # HU-03-10: permisos y aprobación de tareas de ocio
    path("ocio/permisos/", views.permisos_ocio, name="permisos_ocio"),
    path("ocio/pendientes/", views.tareas_ocio_pendientes, name="tareas_ocio_pendientes"),
    path(
        "ocio/pendientes/<int:asignacion_id>/<str:accion>/",
        views.resolver_tarea_ocio,
        name="resolver_tarea_ocio",
    ),
]
