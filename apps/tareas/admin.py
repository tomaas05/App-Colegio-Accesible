from django.contrib import admin

from .models import Asignacion, ExcepcionAsignacion, Paso, PermisoOcio, PlanB, Tarea


class PasoInline(admin.TabularInline):
    model = Paso
    extra = 0


class PlanBInline(admin.TabularInline):
    model = PlanB
    fk_name = "tarea"
    extra = 0
    autocomplete_fields = ("alternativa",)


class ExcepcionInline(admin.TabularInline):
    model = ExcepcionAsignacion
    extra = 0


@admin.register(Tarea)
class TareaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "ambito", "creador")
    list_filter = ("ambito",)
    search_fields = ("nombre",)
    inlines = [PasoInline, PlanBInline]


@admin.register(Asignacion)
class AsignacionAdmin(admin.ModelAdmin):
    list_display = (
        "tarea",
        "estudiante",
        "hora_inicio",
        "hora_fin",
        "dias_semana",
        "vigencia_desde",
        "vigencia_hasta",
        "estado_aprobacion",
        "cancelada",
    )
    list_filter = ("estudiante__clase", "tarea__ambito", "estado_aprobacion", "cancelada")


    @admin.register(PermisoOcio)
    class PermisoOcioAdmin(admin.ModelAdmin):
        list_display = ("estudiante", "permitido", "actualizado_por", "actualizado_el")
        list_filter = ("permitido",)
