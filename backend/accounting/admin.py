from django.contrib import admin

from accounts.admin_mixins import RoleBasedAdminMixin
from accounts.models import User
from .models import AccountCategory, AccountingConfig, ExchangeRate, FinancialAccount, LedgerEntry


@admin.register(AccountingConfig)
class AccountingConfigAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    list_display = ('auto_sync_bcv', 'bcv_gap_percent', 'iva_rate_percent', 'igtf_rate_percent', 'last_bcv_sync_at', 'last_bcv_sync_status')


@admin.register(ExchangeRate)
class ExchangeRateAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    view_roles = {
        User.Role.CAJERO,
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    list_display = ('rate_ves_per_usd', 'source', 'is_active', 'effective_date', 'created_by')
    list_filter = ('source', 'is_active')


@admin.register(FinancialAccount)
class FinancialAccountAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    view_roles = {
        User.Role.CAJERO,
        User.Role.SOCIO,
        User.Role.ADMINISTRADOR,
        User.Role.OWNER,
        User.Role.DEV,
    }
    list_display = ('name', 'account_type', 'currency', 'current_balance', 'is_active')
    list_filter = ('currency', 'account_type', 'is_active')
    readonly_fields = ('current_balance',)


@admin.register(AccountCategory)
class AccountCategoryAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    view_roles = {User.Role.SOCIO, User.Role.ADMINISTRADOR, User.Role.OWNER, User.Role.DEV}
    list_display = ('code', 'name', 'category_type', 'is_active')
    list_filter = ('category_type', 'is_active')
    search_fields = ('code', 'name')


@admin.register(LedgerEntry)
class LedgerEntryAdmin(RoleBasedAdminMixin, admin.ModelAdmin):
    view_roles = {User.Role.SOCIO, User.Role.ADMINISTRADOR, User.Role.OWNER, User.Role.DEV}
    write_roles = set()
    delete_roles = set()

    list_display = (
        'entry_number',
        'occurred_at',
        'entry_type',
        'category',
        'financial_account',
        'amount_original',
        'amount_usd',
        'reference_code',
        'source_module',
    )
    list_filter = ('entry_type', 'source_module', 'currency', 'financial_account')
    search_fields = ('entry_number', 'reference_code', 'description')
    readonly_fields = (
        'entry_number',
        'entry_type',
        'category',
        'financial_account',
        'target_account',
        'currency',
        'amount_original',
        'exchange_rate',
        'amount_usd',
        'source_module',
        'source_id',
        'reference_code',
        'description',
        'partner',
        'created_by',
        'occurred_at',
        'created_at',
    )
