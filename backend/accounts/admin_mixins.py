from accounts.models import User


class RoleBasedAdminMixin:
    """
    Aplica control de acceso en Django Admin según el rol del usuario.
    """

    view_roles: set[str] = {
        User.Role.CAJERO,
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    write_roles: set[str] = {
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    delete_roles: set[str] = {
        User.Role.OWNER,
        User.Role.DEV,
    }

    def _has_role(self, request, roles: set[str]) -> bool:
        u = request.user
        if not u.is_authenticated or not u.is_active:
            return False
        if u.is_superuser or u.has_role(User.Role.DEV):
            return True
        return u.has_role(*roles)

    def has_module_permission(self, request):
        return self._has_role(request, self.view_roles | self.write_roles)

    def has_view_permission(self, request, obj=None):
        return self._has_role(request, self.view_roles | self.write_roles)

    def has_add_permission(self, request):
        return self._has_role(request, self.write_roles)

    def has_change_permission(self, request, obj=None):
        return self._has_role(request, self.write_roles)

    def has_delete_permission(self, request, obj=None):
        return self._has_role(request, self.delete_roles)
