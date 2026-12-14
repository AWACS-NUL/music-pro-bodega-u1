"""
Permisos jerárquicos de la API interna /api/v0/.

El modelo User de Django no tiene un campo 'rol'; el rol se deriva de sus flags
(ver obtener_rol en views_v0.py):

    Operador       -> usuario autenticado sin flags      (nivel 1)
    Supervisor     -> is_staff = True                    (nivel 2)
    Administrador  -> is_superuser = True                (nivel 3)

Si el usuario no tiene el nivel exigido, DRF responde 403 con el 'message' de la clase.
Si no envía token, IsAuthenticated responde 401 antes de llegar aquí.
"""
from rest_framework.permissions import BasePermission


class EsSupervisor(BasePermission):
    """Supervisor o Administrador (is_staff). Los superusuarios de Django siempre son staff."""
    message = 'Nivel de acceso insuficiente: se requiere rol Supervisor o Administrador.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated
                    and (request.user.is_staff or request.user.is_superuser))


class EsAdministrador(BasePermission):
    """Solo Administrador (is_superuser)."""
    message = 'Nivel de acceso insuficiente: se requiere rol Administrador.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)
