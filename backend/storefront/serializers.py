from rest_framework import serializers

from accounting.services import apply_bcv_gap
from inventory.models import Brand, Category, Product
from sales.models import Sale, SaleItem


class PublicBrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ['id', 'name', 'slug', 'group_name', 'tagline', 'models_summary', 'status']


class PublicCategorySerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'title', 'description', 'count_label', 'image']

    def get_image(self, obj) -> str:
        return obj.resolved_image


class PublicProductSerializer(serializers.ModelSerializer):
    """
    Serializer público de tienda: nunca expone costos internos ni ubicaciones de almacén,
    y publica el precio en $ REF BCV ajustado según el % de brecha configurado.
    """

    brand = serializers.CharField(source='brand.name', read_only=True)
    brands = serializers.SerializerMethodField()
    compatibleVehicles = serializers.CharField(source='compatible_vehicles', read_only=True)
    category = serializers.CharField(source='category.name', read_only=True)
    priceUsd = serializers.SerializerMethodField()
    streetPriceUsd = serializers.SerializerMethodField()
    refBcvPriceUsd = serializers.SerializerMethodField()
    inStock = serializers.SerializerMethodField()
    featuredRank = serializers.IntegerField(source='featured_rank', read_only=True)
    image = serializers.CharField(source='resolved_image', read_only=True)

    class Meta:
        model = Product
        fields = [
            'id',
            'name',
            'subtitle',
            'compatibleVehicles',
            'description',
            'store_sku',
            'reference',
            'oem_code',
            'alt_oem_codes',
            'brand',
            'brands',
            'category',
            'tier',
            'priceUsd',
            'streetPriceUsd',
            'refBcvPriceUsd',
            'stock_quantity',
            'inStock',
            'image',
            'featuredRank',
        ]

    def get_brands(self, obj) -> list[str]:
        return obj.brand_names

    def get_priceUsd(self, obj) -> float:
        gap = self.context.get('bcv_gap_percent') if self.context else None
        return float(apply_bcv_gap(obj.price_usd, gap_percent=gap))

    def get_streetPriceUsd(self, obj) -> float:
        return float(obj.price_usd)

    def get_refBcvPriceUsd(self, obj) -> float:
        gap = self.context.get('bcv_gap_percent') if self.context else None
        return float(apply_bcv_gap(obj.price_usd, gap_percent=gap))

    def get_inStock(self, obj) -> bool:
        return obj.stock_quantity > 0


class StoreCheckoutItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(required=False)
    reference = serializers.CharField(required=False, allow_blank=True)
    quantity = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        if not attrs.get('product_id') and not attrs.get('reference'):
            raise serializers.ValidationError('Indica product_id o reference para cada ítem.')
        return attrs


class StoreCheckoutSerializer(serializers.Serializer):
    customer_name = serializers.CharField(max_length=150, required=False, default='Cliente Web')
    customer_phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default='')
    customer_email = serializers.EmailField(required=False, allow_blank=True, default='')
    customer_cedula_rif = serializers.CharField(max_length=30, required=False, allow_blank=True, default='')
    shipping_carrier = serializers.ChoiceField(
        choices=Sale.ShippingCarrier.choices,
        default=Sale.ShippingCarrier.MRW,
    )
    shipping_city = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    shipping_address = serializers.CharField(required=False, allow_blank=True, default='')
    shipping_agency_number = serializers.CharField(max_length=60, required=False, allow_blank=True, default='')
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    items = StoreCheckoutItemSerializer(many=True)


class CustomerOrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = SaleItem
        fields = ['product_reference', 'product_name', 'quantity', 'unit_price_usd', 'line_total_usd']


class CustomerOrderSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    shipping_carrier_label = serializers.CharField(
        source='get_shipping_carrier_display', read_only=True
    )
    items = CustomerOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Sale
        fields = [
            'id',
            'order_number',
            'status',
            'status_label',
            'shipping_carrier',
            'shipping_carrier_label',
            'shipping_city',
            'shipping_address',
            'shipping_agency_number',
            'tracking_number',
            'subtotal_usd',
            'total_usd',
            'items',
            'created_at',
        ]
