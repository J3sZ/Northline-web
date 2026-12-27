from decimal import Decimal
from rest_framework import serializers

from accounting.models import FinancialAccount
from accounting.services import calculate_iva_and_ves, get_bcv_gap_percent
from .models import NotificationLog, Sale, SaleItem, SalePayment


class SaleItemReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = SaleItem
        fields = [
            'id',
            'product',
            'product_owner',
            'partner_code',
            'product_reference',
            'product_name',
            'quantity',
            'unit_price_usd',
            'unit_cost_usd',
            'line_total_usd',
        ]


class SaleItemCashierSerializer(serializers.ModelSerializer):
    class Meta:
        model = SaleItem
        fields = [
            'id',
            'product',
            'product_reference',
            'product_name',
            'quantity',
            'unit_price_usd',
            'line_total_usd',
        ]


class SalePaymentReadSerializer(serializers.ModelSerializer):
    financial_account_name = serializers.CharField(
        source='financial_account.name', read_only=True
    )
    method_label = serializers.CharField(source='get_method_display', read_only=True)

    total_charged_original = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True
    )

    class Meta:
        model = SalePayment
        fields = [
            'id',
            'financial_account',
            'financial_account_name',
            'method',
            'method_label',
            'currency',
            'amount_original',
            'exchange_rate',
            'amount_usd',
            'igtf_percent',
            'igtf_amount_original',
            'igtf_amount_usd',
            'total_charged_original',
            'reference_number',
            'paid_at',
        ]


class SaleReadSerializer(serializers.ModelSerializer):
    items = SaleItemReadSerializer(many=True, read_only=True)
    payments = SalePaymentReadSerializer(many=True, read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    channel_label = serializers.CharField(source='get_channel_display', read_only=True)
    shipping_carrier_label = serializers.CharField(
        source='get_shipping_carrier_display', read_only=True
    )
    paid_amount_usd = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True
    )
    total_with_igtf_usd = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True
    )
    iva_usd = serializers.SerializerMethodField()
    total_with_iva_usd = serializers.SerializerMethodField()
    total_with_iva_and_igtf_usd = serializers.SerializerMethodField()
    divisa_total_with_iva_usd = serializers.SerializerMethodField()

    class Meta:
        model = Sale
        fields = [
            'id',
            'order_number',
            'channel',
            'channel_label',
            'status',
            'status_label',
            'customer',
            'customer_name',
            'customer_phone',
            'customer_email',
            'customer_cedula_rif',
            'shipping_carrier',
            'shipping_carrier_label',
            'shipping_city',
            'shipping_address',
            'shipping_agency_number',
            'tracking_number',
            'subtotal_usd',
            'discount_usd',
            'shipping_cost_usd',
            'total_usd',
            'iva_usd',
            'total_with_iva_usd',
            'igtf_usd',
            'total_with_igtf_usd',
            'total_with_iva_and_igtf_usd',
            'divisa_total_with_iva_usd',
            'total_cost_usd',
            'paid_amount_usd',
            'exchange_rate_used',
            'notes',
            'items',
            'payments',
            'confirmed_at',
            'created_at',
            'updated_at',
        ]

    def get_iva_usd(self, obj) -> str:
        return str(calculate_iva_and_ves(obj.total_usd)['iva_usd'])

    def get_total_with_iva_usd(self, obj) -> str:
        return str(calculate_iva_and_ves(obj.total_usd)['total_with_iva_usd'])

    def get_total_with_iva_and_igtf_usd(self, obj) -> str:
        with_iva = calculate_iva_and_ves(obj.total_usd)['total_with_iva_usd']
        return str((with_iva + Decimal(obj.igtf_usd or '0.00')).quantize(Decimal('0.01')))

    def get_divisa_total_with_iva_usd(self, obj) -> str:
        if obj.channel == Sale.Channel.WEB_WHATSAPP and get_bcv_gap_percent() > 0:
            items = list(obj.items.all())
            if items and all(i.product_id for i in items):
                divisa_sub = sum(
                    (Decimal(i.product.price_usd) * i.quantity for i in items),
                    Decimal('0.00'),
                )
                divisa_base = max(
                    Decimal('0.00'),
                    divisa_sub - Decimal(obj.discount_usd) + Decimal(obj.shipping_cost_usd),
                )
                return str(calculate_iva_and_ves(divisa_base)['total_with_iva_usd'])
        return str(calculate_iva_and_ves(obj.total_usd)['total_with_iva_usd'])


class SaleCashierSerializer(SaleReadSerializer):
    items = SaleItemCashierSerializer(many=True, read_only=True)

    class Meta(SaleReadSerializer.Meta):
        fields = [f for f in SaleReadSerializer.Meta.fields if f != 'total_cost_usd']


class SalePartnerSerializer(serializers.ModelSerializer):
    """Muestra al socio únicamente los ítems de su propiedad dentro de cada venta."""

    status_label = serializers.CharField(source='get_status_display', read_only=True)
    channel_label = serializers.CharField(source='get_channel_display', read_only=True)
    items = serializers.SerializerMethodField()
    partner_subtotal_usd = serializers.SerializerMethodField()

    class Meta:
        model = Sale
        fields = [
            'id',
            'order_number',
            'channel',
            'channel_label',
            'status',
            'status_label',
            'customer_name',
            'shipping_carrier',
            'shipping_agency_number',
            'tracking_number',
            'partner_subtotal_usd',
            'items',
            'confirmed_at',
            'created_at',
        ]

    def _partner_items(self, obj):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if not user:
            return []
        return [i for i in obj.items.all() if i.product_owner_id == user.id]

    def get_items(self, obj):
        return SaleItemReadSerializer(self._partner_items(obj), many=True).data

    def get_partner_subtotal_usd(self, obj) -> str:
        total = sum((i.line_total_usd for i in self._partner_items(obj)), Decimal('0.00'))
        return str(total)


class SaleItemInputSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    unit_price_usd = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )


class SalePaymentInputSerializer(serializers.Serializer):
    financial_account_id = serializers.IntegerField()
    method = serializers.ChoiceField(choices=SalePayment.PaymentMethod.choices)
    amount_original = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal('0.01')
    )
    exchange_rate = serializers.DecimalField(
        max_digits=12, decimal_places=4, required=False, allow_null=True
    )
    reference_number = serializers.CharField(max_length=80, required=False, default='')
    apply_igtf = serializers.BooleanField(required=False, default=True)

    def validate_financial_account_id(self, value):
        if not FinancialAccount.objects.filter(pk=value, is_active=True).exists():
            raise serializers.ValidationError('Cuenta financiera no encontrada o inactiva.')
        return value


class CreateSaleSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(
        choices=Sale.Channel.choices, default=Sale.Channel.POS
    )
    customer_id = serializers.IntegerField(required=False, allow_null=True)
    customer_name = serializers.CharField(max_length=150, default='Consumidor Final')
    customer_phone = serializers.CharField(max_length=30, required=False, default='')
    customer_email = serializers.EmailField(required=False, allow_blank=True, default='')
    customer_cedula_rif = serializers.CharField(max_length=30, required=False, default='')
    shipping_carrier = serializers.ChoiceField(
        choices=Sale.ShippingCarrier.choices,
        default=Sale.ShippingCarrier.RETIRO_TIENDA,
    )
    shipping_city = serializers.CharField(max_length=100, required=False, default='')
    shipping_address = serializers.CharField(required=False, allow_blank=True, default='')
    shipping_agency_number = serializers.CharField(max_length=60, required=False, allow_blank=True, default='')
    discount_usd = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=Decimal('0.00')
    )
    shipping_cost_usd = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=Decimal('0.00')
    )
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    confirm_immediately = serializers.BooleanField(default=False)
    items = SaleItemInputSerializer(many=True)
    payments = SalePaymentInputSerializer(many=True, required=False, default=list)


class ConfirmPaymentSerializer(serializers.Serializer):
    payments = SalePaymentInputSerializer(many=True, required=False, default=list)


class ShipSaleSerializer(serializers.Serializer):
    shipping_carrier = serializers.ChoiceField(
        choices=Sale.ShippingCarrier.choices, required=False
    )
    shipping_agency_number = serializers.CharField(max_length=60, required=False, allow_blank=True)
    shipping_address = serializers.CharField(required=False, allow_blank=True)
    tracking_number = serializers.CharField(max_length=80, required=False, default='')
    status = serializers.ChoiceField(
        choices=[Sale.Status.SHIPPED, Sale.Status.DELIVERED],
        default=Sale.Status.SHIPPED,
    )


class CancelSaleSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, default='')


class NotificationLogSerializer(serializers.ModelSerializer):
    event_label = serializers.CharField(source='get_event_display', read_only=True)
    channel_label = serializers.CharField(source='get_channel_display', read_only=True)
    audience_label = serializers.CharField(source='get_audience_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    order_number = serializers.CharField(source='sale.order_number', read_only=True)

    class Meta:
        model = NotificationLog
        fields = [
            'id',
            'sale',
            'order_number',
            'partner',
            'event',
            'event_label',
            'channel',
            'channel_label',
            'audience',
            'audience_label',
            'recipient',
            'subject',
            'message',
            'provider',
            'status',
            'status_label',
            'error_message',
            'created_at',
        ]
