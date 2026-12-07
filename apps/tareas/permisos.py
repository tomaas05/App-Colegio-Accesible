from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from apps.usuarios.models import Rol

from .models import PermisoOcio

ROLES_QUE_GESTIONAN_TAREAS = (Rol.TUTOR, Rol.PROFESIONAL, Rol.FAMILIAR)


def gestiona_tareas(vista):
    """Solo tutor, profesional o familiar. Sin sesión, a la portada; otro rol, 403."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if request.user.rol not in ROLES_QUE_GESTIONAN_TAREAS:
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura


def solo_tutor(vista):
    """Solo el tutor puede conceder o revocar el permiso de ocio (RF3.3.3)."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if request.user.rol != Rol.TUTOR:
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura


def tutor_o_familiar(vista):
    """Tutor o familiar para aprobar/rechazar tareas de ocio (RF3.6.2)."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if request.user.rol not in (Rol.TUTOR, Rol.FAMILIAR):
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura


def tiene_permiso_ocio(estudiante):
    return PermisoOcio.objects.filter(estudiante=estudiante, permitido=True).exists()


def estudiante_con_permiso_ocio(vista):
    """Solo estudiantes con permiso activo de su tutor (HU-03-09)."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if request.user.rol != Rol.ESTUDIANTE:
            raise PermissionDenied
        estudiante = getattr(request.user, "estudiante", None)
        if not estudiante or not tiene_permiso_ocio(estudiante):
            raise PermissionDenied("Tu tutor no ha activado el permiso para crear tareas de ocio.")
        return vista(request, *args, **kwargs)

    return envoltura
