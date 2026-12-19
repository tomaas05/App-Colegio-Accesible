from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views, views_clases

app_name = "usuarios"

urlpatterns = [
    path("entrar/", views.EntrarAdultoView.as_view(), name="entrar"),
    # Django solo deja salir con POST: un enlace no puede cerrar la sesión de nadie.
    path("salir/", LogoutView.as_view(), name="salir"),
    path("panel/", views.panel, name="panel"),
    path("panel/aviso/<int:pk>/visto/", views.aviso_visto, name="aviso_visto"),
    # HU-01-08: el profesional elige los estudiantes que atiende (B26).
    path("panel/mis-estudiantes/", views.mis_estudiantes, name="mis_estudiantes"),
    # HU-01-09: agenda de uno de ellos, solo consulta (B27).
    path(
        "panel/mis-estudiantes/<str:codigo>/agenda/",
        views.agenda_estudiante,
        name="agenda_estudiante",
    ),
    # HU-01-06: la portada «¿Quién eres?» (B01) es la ruta "inicio" de config/urls.py.
    path("estudiante/", views.clases, name="clases"),
    path("estudiante/clase/<int:pk>/", views.avatares, name="avatares"),
    path("estudiante/<str:codigo>/entrar/", views.entrar_estudiante, name="entrar_estudiante"),
    # HU-01-01: cuentas (solo el administrador).
    path("usuarios/", views.lista_usuarios, name="lista"),
    path("usuarios/nueva/", views.crear_cuenta, name="crear"),
    path("usuarios/cargar/", views.cargar_estudiantes, name="cargar"),
    path("usuarios/cargar/plantilla.csv", views.plantilla_csv, name="plantilla"),
    # HU-01-02: editar una cuenta (solo el administrador) y cambiar la contraseña temporal.
    path("usuarios/<int:pk>/editar/", views.editar_cuenta, name="editar"),
    path("cambiar-contrasena/", views.cambiar_contrasena, name="cambiar_contrasena"),
    # HU-01-03: eliminar una cuenta, con confirmación (solo el administrador).
    path("usuarios/<int:pk>/eliminar/", views.eliminar_cuenta, name="eliminar"),
    # HU-01-04: tutor y familiar de cada estudiante (solo el administrador).
    path("usuarios/vinculos/", views.vinculos, name="vinculos"),
    # Reunión del 10/12: las clases desde la app (antes, desde la administración de Django).
    path("clases/", views_clases.lista, name="lista_clases"),
    path("clases/nueva/", views_clases.crear, name="crear_clase"),
    path("clases/<int:pk>/", views_clases.editar, name="editar_clase"),
    path("clases/<int:pk>/tutor/", views_clases.tutor, name="tutor_clase"),
    path("clases/<int:pk>/eliminar/", views_clases.eliminar, name="eliminar_clase"),
]
