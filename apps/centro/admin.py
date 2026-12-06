from django.contrib import admin

from .models import (
    AsistenciaComedor,
    AulaVisita,
    ClaseComedorTerminada,
    ComedorDelDia,
    EmbajadorVisita,
    EntregaMenu,
    RepartoMenu,
    TareaDelCentro,
    TrabajoReprografia,
    VisitaGuiada,
)


@admin.register(TareaDelCentro)
class TareaDelCentroAdmin(admin.ModelAdmin):
    list_display = ("tipo", "tarea")


@admin.register(ComedorDelDia)
class ComedorDelDiaAdmin(admin.ModelAdmin):
    list_display = ("fecha", "asignacion")
    date_hierarchy = "fecha"


@admin.register(RepartoMenu)
class RepartoMenuAdmin(admin.ModelAdmin):
    list_display = ("mes", "asignacion", "menu")


@admin.register(AsistenciaComedor)
class AsistenciaComedorAdmin(admin.ModelAdmin):
    list_display = ("fecha", "estudiante", "come", "anotada_por")
    list_filter = ("come", "estudiante__clase")
    date_hierarchy = "fecha"


@admin.register(ClaseComedorTerminada)
class ClaseComedorTerminadaAdmin(admin.ModelAdmin):
    list_display = ("fecha", "clase", "terminada_por", "terminada_en")
    date_hierarchy = "fecha"


@admin.register(EntregaMenu)
class EntregaMenuAdmin(admin.ModelAdmin):
    list_display = ("reparto", "estudiante", "entregada_por", "entregada_en")
    list_filter = ("reparto__mes", "estudiante__clase")


@admin.register(TrabajoReprografia)
class TrabajoReprografiaAdmin(admin.ModelAdmin):
    list_display = ("asignacion", "copias", "imprimir", "fotocopiar", "plastificar", "aula")


@admin.register(AulaVisita)
class AulaVisitaAdmin(admin.ModelAdmin):
    list_display = ("orden", "nombre", "descripcion")
    list_display_links = ("nombre",)
    search_fields = ("nombre",)


@admin.register(VisitaGuiada)
class VisitaGuiadaAdmin(admin.ModelAdmin):
    list_display = ("fecha", "hora_inicio", "hora_fin", "creada_por")
    date_hierarchy = "fecha"
    filter_horizontal = ("aulas",)


@admin.register(EmbajadorVisita)
class EmbajadorVisitaAdmin(admin.ModelAdmin):
    list_display = ("visita", "asignacion")
