from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from accounting.models import FinancialAccount
from inventory.models import Product


class Sale(models.Model):
    """Venta POS o Pedido de Tienda Online / WhatsApp."""

    class Channel(models.TextChoices):
        WEB_WHATSAPP = 'WEB_WHATSAPP', 'Tienda Online / WhatsApp'
        POS = 'POS', 'Venta Directa / Mostrador'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pendiente de Pago'
        PAID = 'PAID', 'Pagada / Confirmada'
        SHIPPED = 'SHIPPED', 'Despachada'
        DELIVERED = 'DELIVERED', 'Entregada'
        CANCELLED = 'CANCELLED', 'Anulada'

    class ShippingCarrier(models.TextChoices):
        RETIRO_TIENDA = 'RETIRO_TIENDA', 'Retiro en Tienda'
        DELIVERY_LOCAL = 'DELIVERY_LOCAL', 'Delivery Local'
        MRW = 'MRW', 'MRW'
        ZOOM = 'ZOOM', 'Zoom'
        TEALCA = 'TEALCA', 'Tealca'

    order_number = models.CharField('N° Pedido / Venta', max_length=30, unique=True, blank=True)
    channel = models.CharField(
        'Canal', max_length=20, choices=Channel.choices, default=Channel.POS, db_index=True
    )
    status = models.CharField(
        'Estado', max_length=15, choices=Status.choices, default=Status.PENDING, db_index=True
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
        verbose_name='Cliente registrado',
    )
    customer_name = models.CharField('Nombre cliente', max_length=150)
    customer_phone = models.CharField('Teléfono / WhatsApp', max_length=30, blank=True)
    customer_email = models.EmailField('Correo', blank=True)
    customer_cedula_rif = models.CharField('Cédula / RIF', max_length=30, blank=True)

    shipping_carrier = models.CharField(
        'Método de entrega',
        max_length=20,
        choices=ShippingCarrier.choices,
        default=ShippingCarrier.RETIRO_TIENDA,
    )
    shipping_city = models.CharField('Ciudad destino', max_length=100, blank=True)
    shipping_address = models.TextField('Dirección / Agencia', blank=True)
    shipping_agency_number = models.CharField('N° de Agencia', max_length=60, blank=True, default='')
    tracking_number = models.CharField('N° de guía', max_length=80, blank=True)

    subtotal_usd = models.DecimalField(
        'Subtotal (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    discount_usd = models.DecimalField(
        'Descuento (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    shipping_cost_usd = models.DecimalField(
        'Costo envío (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    total_usd = models.DecimalField(
        'Total venta (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    igtf_usd = models.DecimalField(
        'IGTF divisas (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    total_cost_usd = models.DecimalField(
        'Costo mercancía COGS (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    exchange_rate_used = models.DecimalField(
        'Tasa referencial (Bs/USD)', max_digits=12, decimal_places=4, default=Decimal('1.0000')
    )

    notes = models.TextField('Notas', blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales_created',
        verbose_name='Registrado por',
    )
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales_confirmed',
        verbose_name='Confirmado por',
    )
    confirmed_at = models.DateTimeField('Fecha confirmación', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Venta / Pedido'
        verbose_name_plural = 'Ventas y Pedidos Web'
        ordering = ['-created_at', '-id']

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.order_number:
            year = timezone.localdate().year
            self.order_number = f'NL-{year}-{self.pk:05d}'
            Sale.objects.filter(pk=self.pk).update(order_number=self.order_number)

    def recalculate_totals(self):
        items = list(self.items.all())
        subtotal = sum((i.line_total_usd for i in items), Decimal('0.00'))
        total_cost = sum((i.unit_cost_usd * i.quantity for i in items), Decimal('0.00'))
        total = max(
            Decimal('0.00'),
            subtotal - Decimal(self.discount_usd) + Decimal(self.shipping_cost_usd),
        )
        self.subtotal_usd = subtotal
        self.total_cost_usd = total_cost
        self.total_usd = total
        Sale.objects.filter(pk=self.pk).update(
            subtotal_usd=subtotal,
            total_cost_usd=total_cost,
            total_usd=total,
        )

    @property
    def paid_amount_usd(self) -> Decimal:
        return sum((p.amount_usd for p in self.payments.all()), Decimal('0.00'))

    @property
    def total_with_igtf_usd(self) -> Decimal:
        return (Decimal(self.total_usd) + Decimal(self.igtf_usd)).quantize(Decimal('0.01'))

    def __str__(self) -> str:
        return f'{self.order_number or "NL"} · {self.customer_name} · ${self.total_usd}'


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='sale_items')
    product_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sold_items',
        verbose_name='Socio propietario',
    )
    partner_code = models.CharField('Código socio', max_length=12, blank=True, db_index=True)
    product_name = models.CharField('Nombre histórico', max_length=180, blank=True)
    product_reference = models.CharField('Referencia histórica', max_length=60, blank=True)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price_usd = models.DecimalField('Precio unitario (USD)', max_digits=12, decimal_places=2)
    unit_cost_usd = models.DecimalField(
        'Costo unitario (USD)', max_digits=12, decimal_places=2, default=Decimal('0.00')
    )
    line_total_usd = models.DecimalField(
        'Subtotal línea (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )

    class Meta:
        verbose_name = 'Ítem de Venta'
        verbose_name_plural = 'Ítems de Venta'

    def save(self, *args, **kwargs):
        if not self.product_name:
            self.product_name = self.product.name
        if not self.product_reference:
            self.product_reference = self.product.reference
        if not self.product_owner_id and self.product.owner_id:
            self.product_owner_id = self.product.owner_id
        if not self.partner_code and self.product.owner and self.product.owner.partner_code:
            self.partner_code = self.product.owner.partner_code
        if self.unit_price_usd is None:
            self.unit_price_usd = self.product.price_usd
        if self.unit_cost_usd is None:
            self.unit_cost_usd = self.product.cost_usd
        self.line_total_usd = Decimal(self.unit_price_usd) * self.quantity
        super().save(*args, **kwargs)
        self.sale.recalculate_totals()

    def __str__(self) -> str:
        return f'{self.quantity}x {self.product_reference} (${self.line_total_usd})'


class SalePayment(models.Model):
    """Pagos asociados a una venta (soporta pagos mixtos USD/Bs en Venezuela)."""

    class PaymentMethod(models.TextChoices):
        EFECTIVO_USD = 'EFECTIVO_USD', 'Efectivo USD'
        ZELLE = 'ZELLE', 'Zelle'
        PAGO_MOVIL = 'PAGO_MOVIL', 'Pago Móvil (Bs)'
        PUNTO_VENTA = 'PUNTO_VENTA', 'Punto de Venta (Bs)'
        TRANSFERENCIA_BS = 'TRANSFERENCIA_BS', 'Transferencia Bancaria (Bs)'
        BINANCE_USDT = 'BINANCE_USDT', 'Binance USDT'
        CREDITO = 'CREDITO', 'Crédito / Por Cobrar'

    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='payments')
    financial_account = models.ForeignKey(
        FinancialAccount,
        on_delete=models.PROTECT,
        related_name='sale_payments',
    )
    method = models.CharField('Método de pago', max_length=25, choices=PaymentMethod.choices)
    currency = models.CharField('Moneda', max_length=5, default='USD')
    amount_original = models.DecimalField(
        'Monto recibido',
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    exchange_rate = models.DecimalField(
        'Tasa (Bs/USD)', max_digits=12, decimal_places=4, default=Decimal('1.0000')
    )
    amount_usd = models.DecimalField(
        'Equivalente USD', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    igtf_percent = models.DecimalField(
        'IGTF aplicado (%)', max_digits=5, decimal_places=2, default=Decimal('0.00')
    )
    igtf_amount_original = models.DecimalField(
        'IGTF cobrado (moneda)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    igtf_amount_usd = models.DecimalField(
        'IGTF cobrado (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    reference_number = models.CharField('N° referencia / confirmación', max_length=80, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='recorded_payments',
    )
    paid_at = models.DateTimeField('Fecha pago', default=timezone.now)

    @property
    def total_charged_original(self) -> Decimal:
        return (Decimal(self.amount_original) + Decimal(self.igtf_amount_original)).quantize(
            Decimal('0.01')
        )

    class Meta:
        verbose_name = 'Pago de Venta'
        verbose_name_plural = 'Pagos de Ventas'
        ordering = ['id']

    def __str__(self) -> str:
        return f'{self.get_method_display()} · ${self.amount_usd} ({self.sale.order_number})'


class NotificationLog(models.Model):
    """Bitácora auditable de notificaciones enviadas por correo y bot de WhatsApp."""

    class Event(models.TextChoices):
        NEW_WEB_ORDER = 'NEW_WEB_ORDER', 'Nuevo Pedido Web'
        SALE_CONFIRMED = 'SALE_CONFIRMED', 'Venta Pagada / Confirmada'
        SALE_SHIPPED = 'SALE_SHIPPED', 'Pedido Despachado / Entregado'

    class Channel(models.TextChoices):
        EMAIL = 'EMAIL', 'Correo Electrónico'
        WHATSAPP = 'WHATSAPP', 'Bot WhatsApp'

    class Audience(models.TextChoices):
        ADMIN = 'ADMIN', 'Tienda / Administración'
        CUSTOMER = 'CUSTOMER', 'Cliente'
        PARTNER = 'PARTNER', 'Socio Propietario'

    class Status(models.TextChoices):
        SENT = 'SENT', 'Enviada'
        FAILED = 'FAILED', 'Error'
        SKIPPED = 'SKIPPED', 'Omitida'

    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='notifications')
    partner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sale_notifications',
        verbose_name='Socio destinatario',
    )
    event = models.CharField('Evento', max_length=25, choices=Event.choices, db_index=True)
    channel = models.CharField('Canal', max_length=15, choices=Channel.choices, db_index=True)
    audience = models.CharField('Destinatario tipo', max_length=15, choices=Audience.choices)
    recipient = models.CharField('Destino (Correo / Teléfono)', max_length=180)
    subject = models.CharField('Asunto', max_length=200, blank=True)
    message = models.TextField('Mensaje')
    provider = models.CharField('Proveedor', max_length=40, blank=True)
    status = models.CharField('Estado', max_length=15, choices=Status.choices, default=Status.SENT)
    response_payload = models.TextField('Respuesta del proveedor', blank=True)
    error_message = models.TextField('Error técnico', blank=True)
    created_at = models.DateTimeField('Fecha envío', auto_now_add=True)

    class Meta:
        verbose_name = 'Notificación de Venta'
        verbose_name_plural = 'Bitácora de Notificaciones (Bot / Correo)'
        ordering = ['-created_at', '-id']

    def __str__(self) -> str:
        return f'{self.sale.order_number} · {self.channel} -> {self.recipient} ({self.status})'
