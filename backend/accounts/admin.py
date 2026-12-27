from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .admin_mixins import RoleBasedAdminMixin
from .models import User


@admin.register(User)
class UserAdmin(RoleBasedAdminMixin, BaseUserAdmin):
    view_roles = {User.Role.ADMINISTRADOR, User.Role.OWNER, User.Role.DEV}
    write_roles = {User.Role.ADMINISTRADOR, User.Role.OWNER, User.Role.DEV}
    delete_roles = {User.Role.OWNER, User.Role.DEV}

    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'role',
        'roles',
        'partner_code',
        'phone_whatsapp',
        'equity_percentage',
        'is_active',
    )
    list_filter = ('role', 'is_active', 'is_staff')
    search_fields = (
        'username',
        'email',
        'first_name',
        'last_name',
        'partner_code',
        'cedula_rif',
        'phone_whatsapp',
    )
    ordering = ('id',)

    fieldsets = BaseUserAdmin.fieldsets + (
        (
            'Northline — Rol y Datos Comerciales',
            {
                'fields': (
                    'role',
                    'roles',
                    'partner_code',
                    'phone_whatsapp',
                    'cedula_rif',
                    'city',
                    'address',
                    'equity_percentage',
                )
            },
        ),
    )

    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (
            'Northline — Rol y Datos Comerciales',
            {
                'fields': (
                    'email',
                    'first_name',
                    'last_name',
                    'role',
                    'roles',
                    'partner_code',
                    'phone_whatsapp',
                    'cedula_rif',
                    'city',
                    'equity_percentage',
                )
            },
        ),
    )
