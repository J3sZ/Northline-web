from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import User


def user_has_role(user, allowed_roles: set[str]) -> bool:
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.is_superuser or user.has_role(User.Role.DEV):
        return True
    return user.has_role(*allowed_roles)


class RolePermission(BasePermission):
    """Permiso base declarativo basado en los roles definidos en User.Role."""

    allowed_roles: set[str] = set()
    read_roles: set[str] | None = None

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS and self.read_roles is not None:
            return user_has_role(request.user, self.read_roles)
        return user_has_role(request.user, self.allowed_roles)


class IsInternalStaff(RolePermission):
    allowed_roles = {
        User.Role.CAJERO,
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }


class IsCashierOrManagement(RolePermission):
    """Cajero, Administrador, Dueño y Dev pueden operar ventas en mostrador/confirmar pedidos."""

    allowed_roles = {
        User.Role.CAJERO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    read_roles = {
        User.Role.CAJERO,
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }


class IsProductOwnerOrInventoryManager(RolePermission):
    """
    Socio puede crear, listar y actualizar sus propios repuestos;
    Administrador, Dueño y Dev administran todo el inventario; Cajero solo lee.
    """

    allowed_roles = {
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    read_roles = {
        User.Role.CAJERO,
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }


class IsPartnerOrManagement(RolePermission):
    """Acceso a reportes de inventario/ventas por socio (Socio solo ve lo suyo)."""

    allowed_roles = {
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }


class IsInventoryManager(RolePermission):
    """Solo Administrador, Dueño y Dev modifican catálogo/costos/compras; Cajero y Socio leen."""

    allowed_roles = {
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    read_roles = {
        User.Role.CAJERO,
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }


class IsAccountingReaderOrWriter(RolePermission):
    """Socio puede auditar contabilidad (lectura); Administrador, Dueño y Dev registran asientos."""

    allowed_roles = {
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    read_roles = {
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }


class IsOwnerOrDev(RolePermission):
    """Acciones de alta sensibilidad (retiros de socios, distribución de utilidades, roles críticos)."""

    allowed_roles = {
        User.Role.OWNER,
        User.Role.DEV,
    }


class IsManagementUser(RolePermission):
    """Administrador, Dueño y Dev para gestión general de usuarios."""

    allowed_roles = {
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
