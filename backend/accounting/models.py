from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class ExchangeRate(models.Model):
    """Tasa de cambio referencial USD -> VES (BCV / Referencia comercial)."""

    class Source(models.TextChoices):
        BCV = 'BCV', 'Banco Central de Venezuela (BCV)'
        REFERENCIA = 'REFERENCIA', 'Referencia Comercial'
        MANUAL = 'MANUAL', 'Ajuste Manual'

    rate_ves_per_usd = models.DecimalField(
        'Tasa (Bs. por 1 USD)',
        max_digits=12,
        decimal_places=4,
        validators=[MinValueValidator(Decimal('0.0001'))],
    )
    source = models.CharField(
        'Fuente', max_length=20, choices=Source.choices, default=Source.BCV
    )
    is_active = models.BooleanField('Tasa vigente', default=True, db_index=True)
    notes = models.CharField('Observación', max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='exchange_rates_created',
    )
    effective_date = models.DateTimeField('Fecha vigencia', default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Tasa de Cambio'
        verbose_name_plural = 'Tasas de Cambio (USD/Bs)'
        ordering = ['-effective_date', '-id']

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_active:
            ExchangeRate.objects.filter(is_active=True).exclude(pk=self.pk).update(
                is_active=False
            )

    def __str__(self) -> str:
        return f'1 USD = {self.rate_ves_per_usd} Bs ({self.source})'


class AccountingConfig(models.Model):
    """Configuración global de tasa BCV automática, brecha pago divisa e IVA."""

    auto_sync_bcv = models.BooleanField('Actualización automática BCV', default=False)
    iva_rate_percent = models.DecimalField(
        'IVA (%)',
        max_digits=5,
        decimal_places=2,
        default=Decimal('16.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    bcv_gap_percent = models.DecimalField(
        'Brecha pago divisa vs BCV (%)',
        max_digits=6,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    igtf_rate_percent = models.DecimalField(
        'IGTF pagos en divisa (%)',
        max_digits=5,
        decimal_places=2,
        default=Decimal('3.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    last_bcv_sync_at = models.DateTimeField('Última sincronización BCV', null=True, blank=True)
    last_bcv_sync_status = models.CharField('Estado última sincronización', max_length=255, blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Configuración Cambiaria y Fiscal'
        verbose_name_plural = 'Configuración Cambiaria y Fiscal'

    @classmethod
    def get_solo(cls) -> 'AccountingConfig':
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self) -> str:
        return (
            f'IVA {self.iva_rate_percent}% · IGTF {self.igtf_rate_percent}% · '
            f'Brecha {self.bcv_gap_percent}% · Auto BCV: {"Sí" if self.auto_sync_bcv else "No"}'
        )


class FinancialAccount(models.Model):
    """Cajas físicas, cuentas bancarias, Zelle o billeteras digitales."""

    class AccountType(models.TextChoices):
        CASH_USD = 'CASH_USD', 'Efectivo USD'
        CASH_VES = 'CASH_VES', 'Efectivo Bolívares'
        BANK_VES = 'BANK_VES', 'Banco Nacional / Pago Móvil (Bs)'
        ZELLE = 'ZELLE', 'Zelle / Cuenta USD'
        BINANCE = 'BINANCE', 'Binance / USDT'
        OTHER = 'OTHER', 'Otra Cuenta'

    class Currency(models.TextChoices):
        USD = 'USD', 'USD ($)'
        VES = 'VES', 'Bolívares (Bs.)'

    name = models.CharField('Nombre de cuenta / caja', max_length=120, unique=True)
    account_type = models.CharField(
        'Tipo', max_length=20, choices=AccountType.choices, default=AccountType.CASH_USD
    )
    currency = models.CharField(
        'Moneda', max_length=5, choices=Currency.choices, default=Currency.USD
    )
    initial_balance = models.DecimalField(
        'Saldo inicial', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    current_balance = models.DecimalField(
        'Saldo actual', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    is_active = models.BooleanField('Activa', default=True)
    notes = models.TextField('Detalles / Datos de pago', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Cuenta Financiera / Caja'
        verbose_name_plural = 'Cajas y Cuentas Bancarias'
        ordering = ['id']

    def __str__(self) -> str:
        return f'{self.name} ({self.currency}: {self.current_balance})'


class AccountCategory(models.Model):
    """Plan de cuentas contable simplificado para el MVP."""

    class CategoryType(models.TextChoices):
        INCOME = 'INCOME', 'Ingreso'
        EXPENSE = 'EXPENSE', 'Egreso / Gasto'
        EQUITY = 'EQUITY', 'Patrimonio / Socios'
        TRANSFER = 'TRANSFER', 'Transferencia Interna'

    code = models.CharField('Código contable', max_length=20, unique=True)
    name = models.CharField('Nombre de categoría', max_length=120)
    category_type = models.CharField(
        'Naturaleza', max_length=15, choices=CategoryType.choices
    )
    description = models.CharField('Descripción', max_length=255, blank=True)
    is_active = models.BooleanField('Activa', default=True)

    class Meta:
        verbose_name = 'Cuenta Contable'
        verbose_name_plural = 'Plan de Cuentas Contables'
        ordering = ['code']

    def __str__(self) -> str:
        return f'{self.code} · {self.name} ({self.get_category_type_display()})'


class LedgerEntry(models.Model):
    """Libro Diario de movimientos financieros y patrimoniales."""

    class EntryType(models.TextChoices):
        INCOME = 'INCOME', 'Ingreso (+)'
        EXPENSE = 'EXPENSE', 'Egreso (-)'
        EQUITY_IN = 'EQUITY_IN', 'Aporte de Socio (+)'
        EQUITY_OUT = 'EQUITY_OUT', 'Retiro / Dividendo Socio (-)'
        TRANSFER = 'TRANSFER', 'Transferencia entre Cuentas'

    class SourceModule(models.TextChoices):
        SALE = 'SALE', 'Venta'
        PURCHASE = 'PURCHASE', 'Compra a Proveedor'
        PARTNER = 'PARTNER', 'Operación de Socios'
        MANUAL = 'MANUAL', 'Asiento Manual'
        REVERSAL = 'REVERSAL', 'Reverso Contable'

    entry_number = models.CharField('N° Asiento', max_length=30, unique=True, blank=True)
    entry_type = models.CharField('Tipo', max_length=15, choices=EntryType.choices)
    category = models.ForeignKey(
        AccountCategory,
        on_delete=models.PROTECT,
        related_name='ledger_entries',
    )
    financial_account = models.ForeignKey(
        FinancialAccount,
        on_delete=models.PROTECT,
        related_name='ledger_entries',
        verbose_name='Cuenta origen / principal',
    )
    target_account = models.ForeignKey(
        FinancialAccount,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='incoming_transfers',
        verbose_name='Cuenta destino (si aplica)',
    )
    currency = models.CharField('Moneda cuenta', max_length=5, default='USD')
    amount_original = models.DecimalField(
        'Monto en moneda cuenta',
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    exchange_rate = models.DecimalField(
        'Tasa aplicada (Bs/USD)',
        max_digits=12,
        decimal_places=4,
        default=Decimal('1.0000'),
        validators=[MinValueValidator(Decimal('0.0001'))],
    )
    amount_usd = models.DecimalField(
        'Equivalente en USD',
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    source_module = models.CharField(
        'Módulo origen',
        max_length=15,
        choices=SourceModule.choices,
        default=SourceModule.MANUAL,
    )
    source_id = models.PositiveBigIntegerField('ID origen', null=True, blank=True)
    reference_code = models.CharField('Referencia / Documento', max_length=80, blank=True)
    description = models.CharField('Concepto / Detalle', max_length=255)
    partner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='partner_ledger_entries',
        verbose_name='Socio vinculado',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_ledger_entries',
    )
    occurred_at = models.DateTimeField('Fecha operación', default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Asiento Contable'
        verbose_name_plural = 'Libro Diario (Asientos Contables)'
        ordering = ['-occurred_at', '-id']

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.entry_number:
            year = timezone.localdate().year
            self.entry_number = f'AS-{year}-{self.pk:05d}'
            LedgerEntry.objects.filter(pk=self.pk).update(entry_number=self.entry_number)

    def __str__(self) -> str:
        return f'{self.entry_number or "AS"} · {self.get_entry_type_display()} · ${self.amount_usd}'
