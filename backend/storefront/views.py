import re
from decimal import Decimal
from urllib.parse import quote
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.signing import BadSignature, Signer
from django.db.models import Q
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from django.utils import timezone
from accounting.bcv import maybe_auto_sync_bcv_rate
from accounting.services import (
    apply_bcv_gap,
    calculate_igtf_amount,
    calculate_iva_and_ves,
    get_active_exchange_rate,
    get_active_exchange_rate_record,
    get_bcv_gap_percent,
    get_igtf_rate_percent,
    get_iva_rate_percent,
)
from inventory.models import Brand, Category, Product
from sales.models import Sale
from sales.services import create_sale
from .serializers import (
    CustomerOrderSerializer,
    PublicBrandSerializer,
    PublicCategorySerializer,
    PublicProductSerializer,
    StoreCheckoutSerializer,
)


class StorePagination(PageNumberPagination):
    page_size = 4
    page_size_query_param = 'page_size'
    max_page_size = 48


class PublicExchangeRateView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        maybe_auto_sync_bcv_rate()
        record = get_active_exchange_rate_record()
        rate = get_active_exchange_rate()
        iva_pct = get_iva_rate_percent()
        gap_pct = get_bcv_gap_percent()
        igtf_pct = get_igtf_rate_percent()
        return Response(
            {
                'exchange_rate_ves_per_usd': str(rate),
                'source': record.source if record else 'BCV',
                'source_label': (
                    record.get_source_display()
                    if record
                    else 'Banco Central de Venezuela (BCV)'
                ),
                'effective_date': (
                    timezone.localtime(record.effective_date).isoformat() if record else ''
                ),
                'iva_rate_percent': str(iva_pct),
                'bcv_gap_percent': str(gap_pct),
                'igtf_rate_percent': str(igtf_pct),
            }
        )


class PublicBrandListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        active = Brand.objects.filter(status=Brand.Status.ACTIVE)
        upcoming = Brand.objects.filter(status=Brand.Status.COMING_SOON)
        catalog_brands = Brand.objects.filter(
            Q(status=Brand.Status.ACTIVE)
            | Q(products__is_active=True)
            | Q(shared_products__is_active=True)
        ).distinct()
        return Response(
            {
                'brands': PublicBrandSerializer(active, many=True).data,
                'upcoming_brands': PublicBrandSerializer(upcoming, many=True).data,
                'catalog_brands': PublicBrandSerializer(catalog_brands, many=True).data,
            }
        )


class PublicCategoryListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicCategorySerializer
    pagination_class = None
    queryset = Category.objects.all()


class PublicProductListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicProductSerializer
    pagination_class = StorePagination

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['bcv_gap_percent'] = get_bcv_gap_percent()
        return ctx

    def get_queryset(self):
        qs = (
            Product.objects.select_related('brand', 'category')
            .prefetch_related('compatible_brands')
            .filter(is_active=True)
        )

        q = (self.request.query_params.get('q') or '').strip()
        if q:
            text_tokens = []
            year_tokens = []
            for token in q.split():
                if token.isdigit() and len(token) == 4 and 1960 <= int(token) <= 2035:
                    year_tokens.append(int(token))
                else:
                    text_tokens.append(token)
            for token in text_tokens:
                qs = qs.filter(
                    Q(name__icontains=token)
                    | Q(reference__icontains=token)
                    | Q(oem_code__icontains=token)
                    | Q(alt_oem_codes__icontains=token)
                    | Q(subtitle__icontains=token)
                    | Q(compatible_vehicles__icontains=token)
                    | Q(brand__name__icontains=token)
                    | Q(compatible_brands__name__icontains=token)
                    | Q(category__name__icontains=token)
                    | Q(tier__icontains=token)
                )
            if year_tokens:
                matched_pks = []
                for prod in qs.distinct():
                    haystack = ' '.join(
                        [
                            prod.name,
                            prod.subtitle,
                            prod.compatible_vehicles,
                            prod.oem_code,
                            prod.alt_oem_codes,
                        ]
                    )
                    ranges = [
                        (int(a), int(b))
                        for a, b in re.findall(r'\b(19\d{2}|20\d{2})\s*[-–]\s*(19\d{2}|20\d{2})\b', haystack)
                    ]
                    ok = True
                    for yr in year_tokens:
                        in_text = str(yr) in haystack
                        in_range = any(lo <= yr <= hi for lo, hi in ranges)
                        if not (in_text or in_range):
                            ok = False
                            break
                    if ok:
                        matched_pks.append(prod.pk)
                qs = qs.filter(pk__in=matched_pks)

        marcas = self.request.query_params.getlist('marca')
        if marcas:
            marca_q = Q()
            for m in marcas:
                marca_q |= Q(brand__name__iexact=m) | Q(compatible_brands__name__iexact=m)
            qs = qs.filter(marca_q)

        categorias = self.request.query_params.getlist('categoria')
        if categorias:
            cat_q = Q()
            for c in categorias:
                cat_q |= Q(category__name__iexact=c)
            qs = qs.filter(cat_q)

        gamas = self.request.query_params.getlist('gama')
        if gamas:
            gama_q = Q()
            for g in gamas:
                gama_q |= Q(tier__iexact=g)
            qs = qs.filter(gama_q)

        min_price = self.request.query_params.get('min_price')
        if min_price:
            qs = qs.filter(price_usd__gte=min_price)

        max_price = self.request.query_params.get('max_price')
        if max_price:
            qs = qs.filter(price_usd__lte=max_price)

        ordering = self.request.query_params.get('ordering', 'featured')
        if ordering == 'price_asc':
            qs = qs.order_by('price_usd', 'name')
        elif ordering == 'price_desc':
            qs = qs.order_by('-price_usd', 'name')
        else:
            qs = qs.order_by('-featured_rank', 'name')

        return qs.distinct()


class PublicProductDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, lookup):
        product = None
        base_qs = Product.objects.select_related('brand', 'category').prefetch_related('compatible_brands')
        if str(lookup).isdigit():
            product = base_qs.filter(pk=int(lookup), is_active=True).first()
        if not product:
            product = base_qs.filter(reference__iexact=lookup, is_active=True).first()
        if not product:
            return Response(
                {'detail': 'Repuesto no encontrado.'}, status=status.HTTP_404_NOT_FOUND
            )
        return Response(
            PublicProductSerializer(
                product,
                context={'request': request, 'bcv_gap_percent': get_bcv_gap_percent()},
            ).data
        )


class StoreCheckoutView(APIView):
    """
    Crea un pedido Web/WhatsApp pendiente en base de datos y retorna el enlace wa.me listo.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = StoreCheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        gap_pct = get_bcv_gap_percent()
        resolved_items = []
        for entry in data['items']:
            product = None
            if entry.get('product_id'):
                product = Product.objects.filter(
                    pk=entry['product_id'], is_active=True
                ).first()
            if not product and entry.get('reference'):
                product = Product.objects.filter(
                    reference__iexact=entry['reference'], is_active=True
                ).first()
            if not product:
                return Response(
                    {'detail': 'Uno de los repuestos del carrito no está disponible.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            resolved_items.append(
                {
                    'product': product,
                    'quantity': entry['quantity'],
                    'unit_price_usd': apply_bcv_gap(product.price_usd, gap_percent=gap_pct),
                }
            )

        customer_user = request.user if request.user.is_authenticated else None
        customer_name = data['customer_name']
        if customer_user and customer_name == 'Cliente Web':
            customer_name = customer_user.display_name

        try:
            sale = create_sale(
                items_data=resolved_items,
                customer_name=customer_name,
                channel=Sale.Channel.WEB_WHATSAPP,
                customer=customer_user,
                customer_phone=data.get('customer_phone')
                or (customer_user.phone_whatsapp if customer_user else ''),
                customer_email=data.get('customer_email')
                or (customer_user.email if customer_user else ''),
                customer_cedula_rif=data.get('customer_cedula_rif')
                or (customer_user.cedula_rif if customer_user else ''),
                shipping_carrier=data['shipping_carrier'],
                shipping_city=data.get('shipping_city', ''),
                shipping_address=data.get('shipping_address', ''),
                shipping_agency_number=data.get('shipping_agency_number', ''),
                notes=data.get('notes', ''),
                created_by=customer_user,
                confirm_immediately=False,
            )
        except DjangoValidationError as exc:
            return Response({'detail': exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        pricing = calculate_iva_and_ves(sale.total_usd)
        igtf_pct = get_igtf_rate_percent()
        divisa_subtotal = sum(
            (Decimal(item['product'].price_usd) * item['quantity'] for item in resolved_items),
            Decimal('0.00'),
        )
        divisa_pricing = calculate_iva_and_ves(divisa_subtotal)
        divisa_igtf_usd = calculate_igtf_amount(
            divisa_pricing['total_with_iva_usd'], is_divisa=True, igtf_percent=igtf_pct
        )
        divisa_total_with_igtf_usd = (
            divisa_pricing['total_with_iva_usd'] + divisa_igtf_usd
        ).quantize(Decimal('0.01'))

        lines = [
            f'Hola *Northline Auto Parts*, confirmo mi pedido *{sale.order_number}*:',
            '',
            '*Datos para envío / facturación:*',
            f'- Razón Social: {sale.customer_name}',
        ]
        if sale.customer_cedula_rif:
            lines.append(f'- Cédula / RIF: {sale.customer_cedula_rif}')
        if sale.customer_phone:
            lines.append(f'- Teléfono: {sale.customer_phone}')
        lines.append(f'- Agencia de envío: {sale.get_shipping_carrier_display()}')
        if sale.shipping_agency_number:
            lines.append(f'- N° de Agencia: {sale.shipping_agency_number}')
        if sale.shipping_address:
            lines.append(f'- Dirección: {sale.shipping_address}')
        lines.append('')
        lines.append('*Productos:*')
        for idx, item in enumerate(sale.items.all(), start=1):
            lines.append(
                f'{idx}. *{item.product_name}* (Ref: {item.product_reference}) — '
                f'Cant: {item.quantity} × ${item.unit_price_usd:.2f} = ${item.line_total_usd:.2f}'
            )
        lines.extend(
            [
                '',
                f'- Subtotal Base ($ REF BCV): ${pricing["base_usd"]:.2f}',
                f'- IVA ({pricing["iva_percent"]}%): ${pricing["iva_usd"]:.2f}',
                (
                    f'*Monto total a cancelar:* ${pricing["total_with_iva_usd"]:.2f} REF BCV '
                    f'(Bs. {pricing["total_with_iva_ves"]:,.2f} a tasa BCV {pricing["exchange_rate"]:.4f})'
                ),
                (
                    f'- Pago Divisa (USD): ${divisa_pricing["base_usd"]:.2f} + '
                    f'IVA ({divisa_pricing["iva_percent"]}%) ${divisa_pricing["iva_usd"]:.2f} + '
                    f'IGTF ({igtf_pct:.0f}%) ${divisa_igtf_usd:.2f} = *${divisa_total_with_igtf_usd:.2f} USD*'
                ),
                f'_Nota fiscal: pagos en Bs. están exentos de IGTF; pagos en divisas aplican IVA e IGTF (+{igtf_pct:.0f}%)._',
                'Quedo atento para coordinar el pago y despacho de mi guía.',
            ]
        )

        raw_wa = getattr(settings, 'NORTHLINE_WHATSAPP_NUMBER', '584248113203')
        wa_number = re.sub(r'\D', '', raw_wa) or '584248113203'
        message_text = '\n'.join(lines)
        wa_url = f'https://wa.me/{wa_number}?text={quote(message_text)}'
        status_token = Signer(salt='store-order-status').sign(sale.order_number)

        return Response(
            {
                'order_number': sale.order_number,
                'status_token': status_token,
                'status': sale.status,
                'subtotal_usd': str(sale.subtotal_usd),
                'total_usd': str(sale.total_usd),
                'iva_usd': str(pricing['iva_usd']),
                'total_with_iva_usd': str(pricing['total_with_iva_usd']),
                'total_with_iva_ves': str(pricing['total_with_iva_ves']),
                'divisa_total_with_iva_usd': str(divisa_pricing['total_with_iva_usd']),
                'divisa_igtf_usd': str(divisa_igtf_usd),
                'divisa_total_with_igtf_usd': str(divisa_total_with_igtf_usd),
                'exchange_rate_ves_per_usd': str(pricing['exchange_rate']),
                'whatsapp_message': message_text,
                'whatsapp_url': wa_url,
            },
            status=status.HTTP_201_CREATED,
        )


class PublicOrderStatusView(APIView):
    """Consulta mínima (sin PII) mediante token firmado para liberar o vaciar el carrito."""

    permission_classes = [AllowAny]

    def get(self, request):
        token = (request.query_params.get('token') or '').strip()
        if not token:
            return Response({'detail': 'Token requerido.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            order_number = Signer(salt='store-order-status').unsign(token)
        except BadSignature:
            return Response({'detail': 'Token inválido.'}, status=status.HTTP_400_BAD_REQUEST)

        sale = Sale.objects.filter(order_number=order_number).only('order_number', 'status').first()
        if not sale:
            return Response({'detail': 'Pedido no encontrado.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(
            {
                'order_number': sale.order_number,
                'status': sale.status,
                'status_label': sale.get_status_display(),
            },
            status=status.HTTP_200_OK,
        )


class CustomerOrderListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CustomerOrderSerializer

    def get_queryset(self):
        return (
            Sale.objects.filter(customer=self.request.user)
            .prefetch_related('items')
            .order_by('-created_at')
        )
