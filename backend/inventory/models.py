from decimal import Decimal
import re
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify


def _generate_unique_slug(model_cls, source_text: str, fallback: str, exclude_pk=None) -> str:
    base = slugify(source_text or '') or fallback
    candidate = base
    counter = 2
    qs = model_cls.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=candidate).exists():
        suffix = f'-{counter}'
        candidate = f'{base[:85 - len(suffix)]}{suffix}'
        counter += 1
    return candidate


class Brand(models.Model):
    """Marcas y grupos automotrices comercializados por Northline."""

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Disponible'
        COMING_SOON = 'COMING_SOON', 'Próximamente'

    name = models.CharField('Marca', max_length=80, unique=True)
    slug = models.SlugField('Slug', max_length=90, unique=True, blank=True)
    group_name = models.CharField('Grupo / Línea', max_length=80, default='Línea Principal')
    tagline = models.CharField('Resumen corto', max_length=160, blank=True)
    models_summary = models.CharField('Modelos frecuentes', max_length=200, blank=True)
    status = models.CharField(
        'Estado', max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )
    display_order = models.PositiveIntegerField('Orden visual', default=10)

    class Meta:
        verbose_name = 'Marca'
        verbose_name_plural = 'Marcas'
        ordering = ['display_order', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _generate_unique_slug(Brand, self.name, 'marca', exclude_pk=self.pk)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.name} ({self.get_status_display()})'


class Category(models.Model):
    """Categorías técnicas de repuestos."""

    name = models.CharField('Nombre corto', max_length=100, unique=True)
    slug = models.SlugField('Slug', max_length=110, unique=True, blank=True)
    title = models.CharField('Título destacado', max_length=140, blank=True)
    description = models.TextField('Descripción', blank=True)
    count_label = models.CharField('Subtítulo de sistema', max_length=100, blank=True)
    image = models.ImageField('Imagen subida', upload_to='categories/', blank=True, null=True)
    image_url = models.CharField('Ruta / URL de imagen', max_length=255, blank=True)
    display_order = models.PositiveIntegerField('Orden visual', default=10)

    class Meta:
        verbose_name = 'Categoría'
        verbose_name_plural = 'Categorías'
        ordering = ['display_order', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _generate_unique_slug(Category, self.name, 'categoria', exclude_pk=self.pk)
        if not self.title:
            self.title = self.name
        super().save(*args, **kwargs)

    @property
    def resolved_image(self) -> str:
        if self.image:
            return self.image.url
        return self.image_url

    def __str__(self) -> str:
        return self.name


class Supplier(models.Model):
    """Proveedores nacionales o importadores."""

    name = models.CharField('Razón social / Proveedor', max_length=140, unique=True)
    rif_tax_id = models.CharField('RIF / Tax ID', max_length=40, blank=True)
    contact_name = models.CharField('Persona de contacto', max_length=100, blank=True)
    phone = models.CharField('Teléfono / WhatsApp', max_length=30, blank=True)
    email = models.EmailField('Correo', blank=True)
    city = models.CharField('Ciudad / País', max_length=80, blank=True)
    notes = models.TextField('Notas comerciales', blank=True)
    is_active = models.BooleanField('Activo', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Proveedor'
        verbose_name_plural = 'Proveedores'
        ordering = ['name']

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    """Repuesto automotriz con control de costo interno, precio público, socio dueño y stock."""

    class Tier(models.TextChoices):
        PREMIUM = 'Premium', 'Premium'
        ESTANDAR = 'Estándar', 'Estándar'
        ECONOMICA = 'Económica', 'Económica'

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='owned_products',
        verbose_name='Propietario (Owner / Socio)',
        help_text='Su código único se combina con el SKU identificador de tienda.',
    )
    store_sku = models.CharField(
        'SKU identificador de tienda',
        max_length=40,
        blank=True,
        db_index=True,
        help_text='Código identificador interno en tienda (independiente del código OEM).',
    )
    reference = models.CharField('SKU completo en tienda', max_length=60, unique=True, db_index=True)
    oem_code = models.CharField('Código OEM del fabricante', max_length=80, blank=True)
    alt_oem_codes = models.CharField(
        'Códigos OEM alternativos (opcional)',
        max_length=300,
        blank=True,
        default='',
        help_text='Opcional: códigos de cruce o equivalencias separados por coma.',
    )
    name = models.CharField('Nombre del repuesto', max_length=180)
    subtitle = models.CharField('Compatibilidad / Vehículos', max_length=220)
    description = models.TextField('Especificaciones técnicas', blank=True)
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name='products')
    compatible_brands = models.ManyToManyField(
        Brand,
        blank=True,
        related_name='shared_products',
        verbose_name='Marcas compatibles',
    )
    compatible_vehicles = models.TextField(
        'Vehículos compatibles (búsqueda por carro)',
        blank=True,
        default='',
        help_text='Lista amplia de carros, años y motores compatibles para búsqueda directa (soporta 50+ modelos).',
    )
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    tier = models.CharField('Gama / Nivel', max_length=20, choices=Tier.choices, default=Tier.ESTANDAR)

    cost_usd = models.DecimalField(
        'Costo unitario (USD)',
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    price_usd = models.DecimalField(
        'Precio de venta (USD)',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    wholesale_price_usd = models.DecimalField(
        'Precio mayorista / taller (USD)',
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    stock_quantity = models.PositiveIntegerField('Stock disponible', default=0)
    min_stock_alert = models.PositiveIntegerField('Stock mínimo alerta', default=3)
    warehouse_location = models.CharField('Ubicación en almacén', max_length=80, blank=True)

    image = models.ImageField('Imagen subida', upload_to='products/', blank=True, null=True)
    image_url = models.CharField('Ruta / URL de imagen', max_length=255, blank=True)

    featured_rank = models.IntegerField('Prioridad destacados', default=50)
    is_active = models.BooleanField('Publicado en tienda', default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Repuesto'
        verbose_name_plural = 'Inventario de Repuestos'
        ordering = ['-featured_rank', 'name']

    def _next_store_sku(self, partner_prefix: str = '') -> str:
        counter = 1
        while True:
            base = f'NL{counter:04d}'
            full_ref = f'{partner_prefix}{base}'
            conflict = Product.objects.filter(reference=full_ref).exclude(pk=self.pk).exists()
            if not conflict:
                return base
            counter += 1

    def save(self, *args, **kwargs):
        partner_code = ''
        if self.owner and getattr(self.owner, 'partner_code', None):
            partner_code = self.owner.partner_code.strip().upper()
        prefix = f'{partner_code}-' if partner_code else ''

        raw_store = (self.store_sku or '').strip().upper()
        raw_ref = (self.reference or '').strip().upper()

        if raw_store:
            clean_store = raw_store[len(prefix):] if prefix and raw_store.startswith(prefix) else raw_store
        elif raw_ref:
            clean_store = raw_ref[len(prefix):] if prefix and raw_ref.startswith(prefix) else raw_ref
        else:
            clean_store = self._next_store_sku(prefix)

        self.store_sku = clean_store
        self.reference = f'{prefix}{clean_store}' if prefix else clean_store
        if self.alt_oem_codes:
            parts = [p.strip() for p in re.split(r'[\n,;]+', self.alt_oem_codes) if p.strip()]
            self.alt_oem_codes = ', '.join(dict.fromkeys(parts))
        super().save(*args, **kwargs)

    @property
    def all_brands(self) -> list[Brand]:
        ordered = [self.brand] if self.brand_id else []
        if self.pk:
            seen = {self.brand_id}
            for b in self.compatible_brands.all():
                if b.pk not in seen:
                    ordered.append(b)
                    seen.add(b.pk)
        return ordered

    @property
    def brand_names(self) -> list[str]:
        return [b.name for b in self.all_brands]

    @property
    def partner_code(self) -> str:
        if self.owner and self.owner.partner_code:
            return self.owner.partner_code
        return ''

    @property
    def is_low_stock(self) -> bool:
        return self.stock_quantity <= self.min_stock_alert

    @property
    def resolved_image(self) -> str:
        if self.image:
            return self.image.url
        return self.image_url

    def __str__(self) -> str:
        return f'[{self.reference}] {self.name} (Stock: {self.stock_quantity})'


class InventoryMovement(models.Model):
    """Kardex inmutable de entradas, salidas y ajustes de inventario."""

    class MovementType(models.TextChoices):
        INITIAL = 'INITIAL', 'Carga Inicial'
        IN_PURCHASE = 'IN_PURCHASE', 'Entrada por Compra'
        OUT_SALE = 'OUT_SALE', 'Salida por Venta'
        IN_RETURN = 'IN_RETURN', 'Devolución / Reverso'
        ADJUSTMENT_IN = 'ADJUSTMENT_IN', 'Ajuste Positivo'
        ADJUSTMENT_OUT = 'ADJUSTMENT_OUT', 'Ajuste Negativo / Merma'

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='movements')
    movement_type = models.CharField('Tipo de movimiento', max_length=20, choices=MovementType.choices)
    quantity_delta = models.IntegerField('Variación (+/-)')
    previous_stock = models.PositiveIntegerField('Stock anterior')
    new_stock = models.PositiveIntegerField('Stock resultante')
    unit_cost_usd = models.DecimalField(
        'Costo unitario (USD)', max_digits=12, decimal_places=2, default=Decimal('0.00')
    )
    reference_doc = models.CharField('Documento referencia', max_length=80, blank=True)
    notes = models.CharField('Notas', max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='inventory_movements',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Movimiento de Inventario (Kardex)'
        verbose_name_plural = 'Kardex de Inventario'
        ordering = ['-created_at', '-id']

    def __str__(self) -> str:
        return f'{self.product.reference}: {self.quantity_delta:+d} -> {self.new_stock}'


class Purchase(models.Model):
    """Orden de compra / reposición de inventario a proveedores."""

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Borrador'
        RECEIVED = 'RECEIVED', 'Recibida en Almacén'
        CANCELLED = 'CANCELLED', 'Anulada'

    purchase_number = models.CharField('N° Compra', max_length=30, unique=True, blank=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name='purchases')
    invoice_number = models.CharField('Factura proveedor', max_length=60, blank=True)
    status = models.CharField(
        'Estado', max_length=15, choices=Status.choices, default=Status.DRAFT
    )
    total_usd = models.DecimalField(
        'Total compra (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )
    is_paid = models.BooleanField('Pagada al proveedor', default=False)
    notes = models.TextField('Observaciones', blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_purchases',
    )
    received_at = models.DateTimeField('Fecha recepción', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Compra a Proveedor'
        verbose_name_plural = 'Compras e Importaciones'
        ordering = ['-created_at', '-id']

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.purchase_number:
            from django.utils import timezone
            year = timezone.localdate().year
            self.purchase_number = f'CMP-{year}-{self.pk:05d}'
            Purchase.objects.filter(pk=self.pk).update(purchase_number=self.purchase_number)

    def recalculate_total(self) -> Decimal:
        total = sum((item.line_total_usd for item in self.items.all()), Decimal('0.00'))
        self.total_usd = total
        Purchase.objects.filter(pk=self.pk).update(total_usd=total)
        return total

    def __str__(self) -> str:
        return f'{self.purchase_number or "CMP"} · {self.supplier.name} (${self.total_usd})'


class PurchaseItem(models.Model):
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='purchase_items')
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_cost_usd = models.DecimalField(
        'Costo unitario (USD)',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    line_total_usd = models.DecimalField(
        'Subtotal (USD)', max_digits=14, decimal_places=2, default=Decimal('0.00')
    )

    class Meta:
        verbose_name = 'Ítem de Compra'
        verbose_name_plural = 'Ítems de Compra'

    def save(self, *args, **kwargs):
        self.line_total_usd = Decimal(self.unit_cost_usd) * self.quantity
        super().save(*args, **kwargs)
        self.purchase.recalculate_total()

    def __str__(self) -> str:
        return f'{self.quantity}x {self.product.reference} @ ${self.unit_cost_usd}'


class OemFitment(models.Model):
    """Base de conocimiento de compatibilidad vehicular por código OEM."""

    oem_code = models.CharField('Código OEM', max_length=80)
    normalized_oem = models.CharField('OEM normalizado', max_length=80, unique=True, db_index=True)
    part_name = models.CharField('Repuesto referencial', max_length=180, blank=True, default='')
    subtitle = models.CharField('Resumen corto de compatibilidad', max_length=220, blank=True, default='')
    alt_oem_codes = models.CharField('Códigos OEM alternativos', max_length=300, blank=True, default='')
    brands_csv = models.CharField('Marcas compatibles', max_length=255, blank=True, default='')
    compatible_vehicles = models.TextField('Vehículos compatibles', blank=True, default='')
    source = models.CharField('Fuente', max_length=30, default='CATALOG')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Compatibilidad OEM'
        verbose_name_plural = 'Catálogo de Compatibilidad OEM'
        ordering = ['oem_code']

    @staticmethod
    def normalize(code: str) -> str:
        return re.sub(r'[^A-Z0-9]', '', (code or '').upper())

    def save(self, *args, **kwargs):
        self.oem_code = (self.oem_code or '').strip().upper()
        self.normalized_oem = self.normalize(self.oem_code)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.oem_code} · {self.brands_csv}'
