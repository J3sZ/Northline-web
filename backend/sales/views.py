from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db.models import Q, Sum
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import (
    IsCashierOrManagement,
    IsInternalStaff,
    IsManagementUser,
    IsPartnerOrManagement,
)
from .models import NotificationLog, Sale
from .notifications import (
    dispatch_sale_notifications,
    schedule_sale_notifications,
    send_whatsapp_text,
)
from .whatsapp_bot import (
    extract_inbound_webhook_messages,
    get_whatsapp_bot_status_summary,
    process_whatsapp_bot_query,
)
from .serializers import (
    CancelSaleSerializer,
    ConfirmPaymentSerializer,
    CreateSaleSerializer,
    NotificationLogSerializer,
    SaleCashierSerializer,
    SalePartnerSerializer,
    SaleReadSerializer,
    ShipSaleSerializer,
)
from .services import cancel_sale, confirm_sale_payment, create_sale
from .shipping_pdf import build_shipping_guide_pdf


class SaleViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Gestión de ventas POS y pedidos Web/WhatsApp.
    """

    queryset = (
        Sale.objects.select_related('customer', 'created_by', 'confirmed_by')
        .prefetch_related('items__product', 'payments__financial_account')
        .all()
    )
    permission_classes = [IsCashierOrManagement]

    def get_serializer_class(self):
        user = self.request.user
        if user.is_authenticated and not user.is_superuser:
            if user.is_cashier_only:
                return SaleCashierSerializer
            if user.is_restricted_socio:
                return SalePartnerSerializer
        return SaleReadSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_authenticated and user.is_restricted_socio:
            qs = qs.filter(items__product_owner=user).distinct()
        status_param = self.request.query_params.get('status')
        if status_param:
            qs = qs.filter(status=status_param)
        channel_param = self.request.query_params.get('channel')
        if channel_param:
            qs = qs.filter(channel=channel_param)
        q = (self.request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(
                Q(order_number__icontains=q)
                | Q(customer_name__icontains=q)
                | Q(customer_phone__icontains=q)
                | Q(customer_cedula_rif__icontains=q)
            )
        return qs

    def create(self, request):
        serializer = CreateSaleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        customer_obj = None
        if data.get('customer_id'):
            customer_obj = User.objects.filter(pk=data['customer_id']).first()

        try:
            sale = create_sale(
                items_data=data['items'],
                customer_name=data['customer_name'],
                channel=data['channel'],
                customer=customer_obj,
                customer_phone=data.get('customer_phone', ''),
                customer_email=data.get('customer_email', ''),
                customer_cedula_rif=data.get('customer_cedula_rif', ''),
                shipping_carrier=data['shipping_carrier'],
                shipping_city=data.get('shipping_city', ''),
                shipping_address=data.get('shipping_address', ''),
                shipping_agency_number=data.get('shipping_agency_number', ''),
                discount_usd=data.get('discount_usd', Decimal('0.00')),
                shipping_cost_usd=data.get('shipping_cost_usd', Decimal('0.00')),
                notes=data.get('notes', ''),
                created_by=request.user,
                payments_data=data.get('payments', []),
                confirm_immediately=data.get('confirm_immediately', False),
            )
        except DjangoValidationError as exc:
            return Response({'detail': exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        out_serializer = self.get_serializer(sale)
        return Response(out_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='confirm-payment')
    def confirm_payment(self, request, pk=None):
        sale = self.get_object()
        serializer = ConfirmPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            updated = confirm_sale_payment(
                sale=sale,
                payments_data=serializer.validated_data.get('payments', []),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            return Response({'detail': exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=['post'], url_path='mark-shipped')
    def mark_shipped(self, request, pk=None):
        sale = self.get_object()
        if sale.status not in {Sale.Status.PAID, Sale.Status.SHIPPED}:
            return Response(
                {'detail': 'La venta debe estar pagada antes de despacharse.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = ShipSaleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data.get('shipping_carrier'):
            sale.shipping_carrier = data['shipping_carrier']
        if 'shipping_agency_number' in data:
            sale.shipping_agency_number = data['shipping_agency_number']
        if 'shipping_address' in data:
            sale.shipping_address = data['shipping_address']
        if data.get('tracking_number'):
            sale.tracking_number = data['tracking_number']
        sale.status = data['status']
        sale.save(
            update_fields=[
                'shipping_carrier',
                'shipping_agency_number',
                'shipping_address',
                'tracking_number',
                'status',
                'updated_at',
            ]
        )
        schedule_sale_notifications(sale.pk, NotificationLog.Event.SALE_SHIPPED)
        return Response(self.get_serializer(sale).data)

    @action(detail=True, methods=['get'], url_path='shipping-guide-pdf')
    def shipping_guide_pdf(self, request, pk=None):
        sale = self.get_object()
        pdf_bytes = build_shipping_guide_pdf(sale)
        resp = HttpResponse(pdf_bytes, content_type='application/pdf')
        resp['Content-Disposition'] = f'attachment; filename="guia_envio_{sale.order_number}.pdf"'
        return resp

    @action(detail=True, methods=['post'], url_path='resend-notifications')
    def resend_notifications(self, request, pk=None):
        sale = self.get_object()
        event = (
            NotificationLog.Event.SALE_SHIPPED
            if sale.status in {Sale.Status.SHIPPED, Sale.Status.DELIVERED}
            else (
                NotificationLog.Event.SALE_CONFIRMED
                if sale.status == Sale.Status.PAID
                else NotificationLog.Event.NEW_WEB_ORDER
            )
        )
        logs = dispatch_sale_notifications(sale.pk, event)
        return Response(NotificationLogSerializer(logs, many=True).data)

    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel(self, request, pk=None):
        sale = self.get_object()
        # Un Cajero solo puede anular pedidos pendientes; ventas pagadas requieren Administrador/Dueño/Dev
        if sale.status != Sale.Status.PENDING and request.user.is_cashier_only:
            return Response(
                {'detail': 'Solo Administrador, Dueño o Dev pueden anular ventas ya pagadas.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = CancelSaleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = cancel_sale(
                sale=sale,
                actor=request.user,
                reason=serializer.validated_data.get('reason', ''),
            )
        except DjangoValidationError as exc:
            return Response({'detail': exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        return Response(self.get_serializer(updated).data)


class SalesSummaryView(APIView):
    permission_classes = [IsCashierOrManagement]

    def get(self, request):
        confirmed = Sale.objects.filter(
            status__in=[Sale.Status.PAID, Sale.Status.SHIPPED, Sale.Status.DELIVERED]
        )
        pending_web = Sale.objects.filter(
            channel=Sale.Channel.WEB_WHATSAPP, status=Sale.Status.PENDING
        ).count()
        total_rev = confirmed.aggregate(total=Sum('total_usd'))['total'] or Decimal('0.00')
        return Response(
            {
                'confirmed_sales_count': confirmed.count(),
                'pending_web_orders_count': pending_web,
                'total_revenue_usd': str(total_rev),
                'pos_count': confirmed.filter(channel=Sale.Channel.POS).count(),
                'web_count': confirmed.filter(channel=Sale.Channel.WEB_WHATSAPP).count(),
            }
        )


class NotificationLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = NotificationLog.objects.select_related('sale', 'partner').all()
    serializer_class = NotificationLogSerializer
    permission_classes = [IsPartnerOrManagement]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_restricted_socio:
            qs = qs.filter(partner=user)
        channel = self.request.query_params.get('channel')
        if channel:
            qs = qs.filter(channel=channel)
        log_status = self.request.query_params.get('status')
        if log_status:
            qs = qs.filter(status=log_status)
        return qs


class WhatsAppBotWebhookView(APIView):
    """
    Webhook bidireccional para Bots de WhatsApp (Meta Cloud API, Evolution API, WAHA / n8n).
    - GET: verificación de token Meta (hub.mode=subscribe & hub.verify_token).
    - POST: procesa consultas de ventas, inventario, pedidos y precios, y responde al remitente autorizado.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        mode = request.query_params.get('hub.mode')
        token = request.query_params.get('hub.verify_token')
        challenge = request.query_params.get('hub.challenge', '')
        expected = getattr(settings, 'WHATSAPP_BOT_VERIFY_TOKEN', '').strip()
        if mode == 'subscribe' and expected and token == expected:
            return HttpResponse(challenge, content_type='text/plain', status=200)
        return Response({'detail': 'Token de verificación inválido.'}, status=status.HTTP_403_FORBIDDEN)

    def post(self, request):
        expected = getattr(settings, 'WHATSAPP_BOT_VERIFY_TOKEN', '').strip()
        if expected:
            provided = (
                request.headers.get('X-Webhook-Secret')
                or request.headers.get('apikey')
                or request.query_params.get('token')
                or ''
            ).strip()
            # Meta Cloud firma vía Verify Token al suscribir y puede enviar payloads JSON estándar;
            # si el payload no proviene de `entry` (Meta), exigimos token coincidente.
            if not isinstance(request.data.get('entry'), list) and provided != expected:
                return Response({'detail': 'Webhook secret inválido.'}, status=status.HTTP_403_FORBIDDEN)

        inbound = extract_inbound_webhook_messages(request.data if isinstance(request.data, dict) else {})
        if not inbound:
            return Response({'processed': 0, 'replies': []}, status=status.HTTP_200_OK)

        results = []
        for sender, text in inbound:
            outcome = process_whatsapp_bot_query(sender_phone=sender, text=text)
            if outcome['authorized']:
                send_status, provider, _, err = send_whatsapp_text(sender, outcome['reply'])
            else:
                send_status, provider, err = 'IGNORED_UNAUTHORIZED', '', ''
            results.append(
                {
                    'sender': sender,
                    'command': outcome['command'],
                    'authorized': outcome['authorized'],
                    'reply': outcome['reply'],
                    'delivery_status': send_status,
                    'provider': provider,
                    'error': err,
                }
            )
        return Response({'processed': len(results), 'replies': results}, status=status.HTTP_200_OK)


class WhatsAppBotStatusView(APIView):
    permission_classes = [IsInternalStaff]

    def get(self, request):
        return Response(get_whatsapp_bot_status_summary())


class WhatsAppBotQueryView(APIView):
    """Permite probar o ejecutar consultas del Bot de WhatsApp directamente desde el Panel."""

    permission_classes = [IsInternalStaff]

    def post(self, request):
        text = str(request.data.get('text') or request.data.get('query') or '').strip()
        outcome = process_whatsapp_bot_query(
            sender_phone=request.user.phone_whatsapp or '',
            text=text,
            actor_user=request.user,
        )
        return Response(outcome, status=status.HTTP_200_OK)


class WhatsAppBotTestSendView(APIView):
    """Envía un mensaje de prueba real vía Bot WhatsApp y/o Correo SMTP para verificar conectividad."""

    permission_classes = [IsManagementUser]

    def post(self, request):
        phone = str(
            request.data.get('phone')
            or request.user.phone_whatsapp
            or getattr(settings, 'NORTHLINE_WHATSAPP_NUMBER', '')
        ).strip()
        email = str(request.data.get('email') or '').strip()
        message = (
            'Prueba de conectividad Northline Bot · Sistema operativo '
            'para alertas de ventas y consultas de inventario.'
        )

        wa_result = None
        if phone:
            st, prov, payload, err = send_whatsapp_text(phone, message)
            wa_result = {'phone': phone, 'status': st, 'provider': prov, 'error': err, 'payload': payload[:200]}

        email_result = None
        if email:
            try:
                send_mail(
                    subject='[Northline] Prueba de Correo de Confirmación',
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[email],
                    fail_silently=False,
                )
                email_result = {'email': email, 'status': 'SENT', 'error': ''}
            except Exception as exc:
                email_result = {'email': email, 'status': 'FAILED', 'error': str(exc)[:300]}

        return Response({'whatsapp': wa_result, 'email': email_result}, status=status.HTTP_200_OK)
