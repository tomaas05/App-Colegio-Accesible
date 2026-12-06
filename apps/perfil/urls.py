"""Rutas del módulo de perfil (HU-04-01)."""

from django.urls import path

from . import views

app_name = "perfil"

urlpatterns = [
    path("", views.elegir_estudiante, name="lista"),
    # Decisión 0008 (HU-04-05): el estudiante cambia su pantalla, lo que su tutor le permite.
    # Antes que «<codigo>/», para que «mi-pantalla» no se lea como un código.
    path("mi-pantalla/", views.mi_pantalla, name="mi_pantalla"),
    path("<str:codigo>/", views.editar_perfil, name="editar"),
]
