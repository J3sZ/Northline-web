from django.contrib import admin

from accounts.admin_mixins import RoleBasedAdminMixin
from accounts.models import User
from .models import NotificationLog, Sale, SaleItem, SalePayment


class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0
    readonly_fields = ('product_name', 'product_reference', 'line_total_usd')


class SalePaymentInline(admin.TabularInline):
    model = SalePayment
    extra = 0
    readonly_fields = ('currency', 'amount_usd', 'paid_at')


class NotificationLogInline(admin.TabularInline):
    model = NotificationLog
    extra = 0
    can_delete = False
    readonly_fields = (
        'created_at',
        'event',
        'channel',
        'audience',
        'recipient',
        'provider',
        'status',
        'error_message',
    )


@admin.register(Sale)
class SaleAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    view_roles = {
        User.Role.CAJERO,
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    write_roles = {
        User.Role.CAJERO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }

    list_display = (
        'order_number',
        'channel',
        'status',
        'customer_name',
        'shipping_carrier',
        'total_usd',
        'created_at',
    )
    list_filter = ('status', 'channel', 'shipping_carrier', 'created_at')
    search_fields = ('order_number', 'customer_name', 'customer_phone', 'tracking_number')
    readonly_fields = (
        'order_number',
        'subtotal_usd',
        'total_cost_usd',
        'total_usd',
        'confirmed_by',
        'confirmed_at',
        'created_at',
        'updated_at',
    )
    inlines = [SaleItemInline, SalePaymentInline, NotificationLogInline]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.role == User.Role.SOCIO and not request.user.is_superuser:
            return qs.filter(items__product_owner=request.user).distinct()
        return qs

    def get_exclude(self, request, obj=None):
        if request.user.role == User.Role.CAJERO and not request.user.is_superuser:
            return ('total_cost_usd',)
        return ()


@admin.register(NotificationLog)
class NotificationLogAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    view_roles = {User.Role.SOCIO, User.Role.ADMINISTRADOR, User.Role.OWNER, User.Role.DEV}
    write_roles = set()
    delete_roles = {User.Role.DEV}

    list_display = (
        'created_at',
        'sale',
        'event',
        'channel',
        'audience',
        'recipient',
        'provider',
        'status',
    )
    list_filter = ('channel', 'event', 'status', 'audience', 'provider')
    search_fields = ('sale__order_number', 'recipient', 'subject', 'message')
    readonly_fields = (
        'sale',
        'partner',
        'event',
        'channel',
        'audience',
        'recipient',
        'subject',
        'message',
        'provider',
        'status',
        'response_payload',
        'error_message',
        'created_at',
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.role == User.Role.SOCIO and not request.user.is_superuser:
            return qs.filter(partner=request.user)
        return qs
