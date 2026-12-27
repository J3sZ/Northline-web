from django.contrib import admin

from accounts.admin_mixins import RoleBasedAdminMixin
from accounts.models import User
from .models import (
    Brand,
    Category,
    InventoryMovement,
    OemFitment,
    Product,
    Purchase,
    PurchaseItem,
    Supplier,
)


@admin.register(Brand)
class BrandAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    list_display = ('name', 'group_name', 'status', 'display_order')
    list_filter = ('status', 'group_name')
    search_fields = ('name', 'models_summary')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Category)
class CategoryAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    list_display = ('name', 'title', 'display_order')
    search_fields = ('name', 'title')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Supplier)
class SupplierAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    list_display = ('name', 'rif_tax_id', 'contact_name', 'phone', 'city', 'is_active')
    list_filter = ('is_active', 'city')
    search_fields = ('name', 'rif_tax_id', 'contact_name')


@admin.register(Product)
class ProductAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    write_roles = {
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    list_display = (
        'reference',
        'store_sku',
        'oem_code',
        'name',
        'owner',
        'brand',
        'category',
        'tier',
        'price_usd',
        'stock_quantity',
        'min_stock_alert',
        'warehouse_location',
        'is_active',
    )
    list_filter = ('brand', 'compatible_brands', 'category', 'tier', 'owner', 'is_active')
    filter_horizontal = ('compatible_brands',)
    search_fields = (
        'reference',
        'oem_code',
        'alt_oem_codes',
        'name',
        'subtitle',
        'compatible_vehicles',
        'owner__partner_code',
    )
    ordering = ('-featured_rank', 'reference')

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.role == User.Role.SOCIO and not request.user.is_superuser:
            return qs.filter(owner=request.user)
        return qs

    def get_readonly_fields(self, request, obj=None):
        if request.user.role == User.Role.SOCIO and not request.user.is_superuser:
            return ('owner',)
        return ()

    def save_model(self, request, obj, form, change):
        if request.user.role == User.Role.SOCIO and not request.user.is_superuser:
            obj.owner = request.user
        super().save_model(request, obj, form, change)

    def get_exclude(self, request, obj=None):
        if request.user.role == User.Role.CAJERO and not request.user.is_superuser:
            return ('cost_usd',)
        return ()


@admin.register(InventoryMovement)
class InventoryMovementAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    write_roles = set()
    delete_roles = set()

    list_display = (
        'created_at',
        'product',
        'movement_type',
        'quantity_delta',
        'previous_stock',
        'new_stock',
        'reference_doc',
        'created_by',
    )
    list_filter = ('movement_type', 'created_at')
    search_fields = ('product__reference', 'product__name', 'reference_doc')

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.role == User.Role.SOCIO and not request.user.is_superuser:
            return qs.filter(product__owner=request.user)
        return qs
    readonly_fields = (
        'product',
        'movement_type',
        'quantity_delta',
        'previous_stock',
        'new_stock',
        'unit_cost_usd',
        'reference_doc',
        'notes',
        'created_by',
        'created_at',
    )


class PurchaseItemInline(admin.TabularInline):
    model = PurchaseItem
    extra = 1
    readonly_fields = ('line_total_usd',)


@admin.register(Purchase)
class PurchaseAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    list_display = (
        'purchase_number',
        'supplier',
        'invoice_number',
        'status',
        'total_usd',
        'is_paid',
        'created_at',
    )
    list_filter = ('status', 'is_paid', 'supplier')
    search_fields = ('purchase_number', 'invoice_number', 'supplier__name')
    readonly_fields = ('purchase_number', 'total_usd', 'received_at', 'created_at')
    inlines = [PurchaseItemInline]


@admin.register(OemFitment)
class OemFitmentAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    list_display = ('oem_code', 'part_name', 'brands_csv', 'source', 'updated_at')
    search_fields = ('oem_code', 'alt_oem_codes', 'brands_csv', 'compatible_vehicles')
