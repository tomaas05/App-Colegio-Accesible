from django.urls import path

from . import views, views_alumno

app_name = "horario"

urlpatterns = [
    # HU-03-11: el administrador carga el horario de cada clase (B37).
    path("", views.cargar_horario, name="cargar"),
    # HU-03-11, PA1: el estudiante ve el horario de su clase.
    path("mi-horario/", views.mi_horario, name="mi_horario"),
    # Visita al colegio (decisión 0008): la pantalla de inicio del estudiante (su semana).
    path("semana/", views.inicio, name="inicio"),
    # Sesión con la profesora del 03/12 (decisión 0009): el alumno rellena su horario de hoy.
    path("mi-horario/poner/", views_alumno.poner, name="poner"),
    path("mi-horario/poner/tiempo/", views_alumno.poner_tiempo, name="poner_tiempo"),
    path("mi-horario/actividad/<int:pk>/", views_alumno.actividad, name="actividad"),
    path(
        "mi-horario/actividad/<int:pk>/cambiar/",
        views_alumno.cambiar_actividad,
        name="cambiar_actividad",
    ),
    path(
        "mi-horario/actividad/<int:pk>/tiempo/",
        views_alumno.cambiar_tiempo,
        name="cambiar_tiempo",
    ),
    path("mi-horario/actividad/<int:pk>/quitar/", views_alumno.quitar, name="quitar_actividad"),
    # Y el tutor lo ve desde el seguimiento.
    path("alumno/<str:codigo>/", views_alumno.del_alumno_hoy, name="del_alumno"),
]
