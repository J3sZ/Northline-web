from rest_framework import serializers

from .models import (
    Brand,
    Category,
    InventoryMovement,
    Product,
    Purchase,
    PurchaseItem,
    Supplier,
)


def _validate_case_insensitive_unique_name(model_cls, instance, value: str, label: str) -> str:
    clean = value.strip()
    qs = model_cls.objects.filter(name__iexact=clean)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError(f'Ya existe {label} con el nombre "{clean}".')
    return clean


class BrandSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    products_count = serializers.IntegerField(read_only=True, default=0)
    slug = serializers.SlugField(required=False, allow_blank=True, max_length=90)

    class Meta:
        model = Brand
        fields = [
            'id',
            'name',
            'slug',
            'group_name',
            'tagline',
            'models_summary',
            'status',
            'status_label',
            'display_order',
            'products_count',
        ]

    def validate_name(self, value):
        return _validate_case_insensitive_unique_name(Brand, self.instance, value, 'una marca')


class CategorySerializer(serializers.ModelSerializer):
    products_count = serializers.IntegerField(read_only=True, default=0)
    resolved_image = serializers.CharField(read_only=True)
    slug = serializers.SlugField(required=False, allow_blank=True, max_length=110)

    class Meta:
        model = Category
        fields = [
            'id',
            'name',
            'slug',
            'title',
            'description',
            'count_label',
            'image',
            'image_url',
            'resolved_image',
            'display_order',
            'products_count',
        ]

    def validate_name(self, value):
        return _validate_case_insensitive_unique_name(Category, self.instance, value, 'una categoría')


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = '__all__'


class ProductInventorySerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source='brand.name', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    owner_name = serializers.CharField(source='owner.display_name', read_only=True, default='Northline')
    partner_code = serializers.CharField(read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)
    resolved_image = serializers.CharField(read_only=True)

    reference = serializers.CharField(required=False, allow_blank=True, max_length=60)
    store_sku = serializers.CharField(required=False, allow_blank=True, max_length=40)
    alt_oem_codes = serializers.CharField(required=False, allow_blank=True, max_length=300)

    class Meta:
        model = Product
        fields = [
            'id',
            'owner',
            'owner_name',
            'partner_code',
            'store_sku',
            'reference',
            'oem_code',
            'alt_oem_codes',
            'name',
            'subtitle',
            'description',
            'brand',
            'brand_name',
            'category',
            'category_name',
            'tier',
            'cost_usd',
            'price_usd',
            'wholesale_price_usd',
            'stock_quantity',
            'min_stock_alert',
            'is_low_stock',
            'warehouse_location',
            'image',
            'image_url',
            'resolved_image',
            'featured_rank',
            'is_active',
            'created_at',
            'updated_at',
        ]

    def validate(self, attrs):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if user and user.is_authenticated and user.role == 'SOCIO' and not user.is_superuser:
            attrs['owner'] = user
        return attrs


class ProductCashierSerializer(ProductInventorySerializer):
    """Oculta el costo unitario interno para roles operativos como Cajero."""

    class Meta(ProductInventorySerializer.Meta):
        fields = [f for f in ProductInventorySerializer.Meta.fields if f != 'cost_usd']


class InventoryMovementSerializer(serializers.ModelSerializer):
    product_reference = serializers.CharField(source='product.reference', read_only=True)
    product_name = serializers.CharField(source='product.name', read_only=True)
    movement_type_label = serializers.CharField(
        source='get_movement_type_display', read_only=True
    )
    created_by_name = serializers.CharField(
        source='created_by.display_name', read_only=True, default=''
    )

    class Meta:
        model = InventoryMovement
        fields = [
            'id',
            'product',
            'product_reference',
            'product_name',
            'movement_type',
            'movement_type_label',
            'quantity_delta',
            'previous_stock',
            'new_stock',
            'unit_cost_usd',
            'reference_doc',
            'notes',
            'created_by',
            'created_by_name',
            'created_at',
        ]


class StockAdjustSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity_delta = serializers.IntegerField()
    movement_type = serializers.ChoiceField(
        choices=[
            InventoryMovement.MovementType.ADJUSTMENT_IN,
            InventoryMovement.MovementType.ADJUSTMENT_OUT,
            InventoryMovement.MovementType.INITIAL,
        ],
        default=InventoryMovement.MovementType.ADJUSTMENT_IN,
    )
    reference_doc = serializers.CharField(max_length=80, required=False, default='')
    notes = serializers.CharField(max_length=255, required=False, default='')


class PurchaseItemSerializer(serializers.ModelSerializer):
    product_reference = serializers.CharField(source='product.reference', read_only=True)
    product_name = serializers.CharField(source='product.name', read_only=True)

    class Meta:
        model = PurchaseItem
        fields = [
            'id',
            'product',
            'product_reference',
            'product_name',
            'quantity',
            'unit_cost_usd',
            'line_total_usd',
        ]
        read_only_fields = ['id', 'line_total_usd']


class PurchaseSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source='supplier.name', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    items = PurchaseItemSerializer(many=True)

    class Meta:
        model = Purchase
        fields = [
            'id',
            'purchase_number',
            'supplier',
            'supplier_name',
            'invoice_number',
            'status',
            'status_label',
            'total_usd',
            'is_paid',
            'notes',
            'items',
            'received_at',
            'created_at',
        ]
        read_only_fields = ['id', 'purchase_number', 'status', 'total_usd', 'received_at', 'created_at']

    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        purchase = Purchase.objects.create(**validated_data)
        for item_data in items_data:
            PurchaseItem.objects.create(purchase=purchase, **item_data)
        purchase.refresh_from_db()
        return purchase


class ReceivePurchaseSerializer(serializers.Serializer):
    financial_account_id = serializers.IntegerField(required=False, allow_null=True)
    exchange_rate = serializers.DecimalField(
        max_digits=12, decimal_places=4, required=False, allow_null=True
    )
    apply_igtf = serializers.BooleanField(required=False, default=False)
