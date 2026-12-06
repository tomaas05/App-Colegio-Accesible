from django.urls import path

from . import views, views_listado

app_name = "centro"

urlpatterns = [
    # HU-05-03: el administrador asigna el comedor de cada día y el reparto del menú del mes.
    path("comedor/", views.comedor, name="comedor"),
    # HU-05-05 (Manu): el listado del comedor de un día, con vista previa y en PDF.
    path("comedor/listado/", views_listado.comedor_listado, name="comedor_listado"),
    path("comedor/listado/pdf/", views_listado.comedor_listado_pdf, name="comedor_listado_pdf"),
    # HU-05-04: el estudiante encargado del comedor de hoy anota quién come.
    path("comedor/hoy/", views.comedor_hoy, name="comedor_hoy"),
    path("comedor/hoy/clase/<int:pk>/", views.comedor_clase, name="comedor_clase"),
    path(
        "comedor/hoy/clase/<int:pk>/marcar/<str:codigo>/",
        views.comedor_marcar,
        name="comedor_marcar",
    ),
    path("comedor/hoy/clase/<int:pk>/terminar/", views.comedor_terminar, name="comedor_terminar"),
    # HU-05-06: el estudiante que reparte el menú este mes anota a quién se lo ha dado.
    path("menu/", views.menu_hoy, name="menu_hoy"),
    path("menu/clase/<int:pk>/", views.menu_clase, name="menu_clase"),
    path(
        "menu/clase/<int:pk>/entregar/<str:codigo>/",
        views.menu_entregar,
        name="menu_entregar",
    ),
    # HU-05-01: el tutor o el administrador crea una tarea de reprografía.
    path("reprografia/", views.reprografia_lista, name="reprografia"),
    path("reprografia/nueva/", views.reprografia_nueva, name="reprografia_nueva"),
    path("reprografia/<int:pk>/", views.reprografia_cambiar, name="reprografia_cambiar"),
    path("reprografia/fases/", views.reprografia_fases, name="reprografia_fases"),
    # HU-05-07: el administrador crea las visitas guiadas y las aulas de visita.
    path("visitas/", views.visitas_lista, name="visitas"),
    path("visitas/nueva/", views.visita_nueva, name="visita_nueva"),
    path("visitas/<int:pk>/", views.visita_cambiar, name="visita_cambiar"),
    path("visitas/aulas/", views.aulas_visita, name="aulas_visita"),
    path("visitas/aulas/nueva/", views.aula_visita_nueva, name="aula_visita_nueva"),
    path("visitas/aulas/<int:pk>/", views.aula_visita_cambiar, name="aula_visita_cambiar"),
]
