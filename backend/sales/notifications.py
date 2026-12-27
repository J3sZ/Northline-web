import json
import logging
import re
from decimal import Decimal
from urllib import error as urlerror
from urllib import request as urlrequest

from html import escape as html_escape
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from accounting.services import calculate_iva_and_ves, get_active_exchange_rate
from accounts.models import User
from .models import NotificationLog, Sale

logger = logging.getLogger(__name__)


def normalize_whatsapp_number(raw: str) -> str:
    """Normaliza teléfonos venezolanos o internacionales a formato numérico sin '+'."""
    digits = re.sub(r'\D', '', raw or '')
    if not digits:
        return ''
    if digits.startswith('00'):
        digits = digits[2:]
    if digits.startswith('0') and len(digits) == 11:
        # Formato local venezolano 0412xxxxxxx -> 58412xxxxxxx
        digits = f'58{digits[1:]}'
    return digits


def _event_title(event: str) -> str:
    titles = {
        NotificationLog.Event.NEW_WEB_ORDER: 'Nuevo pedido web registrado',
        NotificationLog.Event.SALE_CONFIRMED: 'Venta confirmada / pagada',
        NotificationLog.Event.SALE_SHIPPED: 'Pedido despachado',
    }
    return titles.get(event, 'Actualización de venta')


def format_sale_message(
    sale: Sale,
    event: str,
    *,
    partner: User | None = None,
) -> tuple[str, str]:
    """Genera (asunto_correo, cuerpo_texto) para tienda/cliente o filtrado estricto por socio."""
    items = list(sale.items.select_related('product_owner').all())
    if partner is not None:
        items = [i for i in items if i.product_owner_id == partner.id]
        base_amount = sum((i.line_total_usd for i in items), Decimal('0.00'))
    else:
        base_amount = sale.total_usd

    rate = sale.exchange_rate_used if sale.exchange_rate_used and sale.exchange_rate_used > 1 else get_active_exchange_rate()
    pricing = calculate_iva_and_ves(base_amount, rate=rate)

    title = _event_title(event)
    subject = f'[Northline] {title} · {sale.order_number}'

    lines = [
        f'*{title.upper()}*',
        f'Pedido: *{sale.order_number}*',
        f'Canal: {sale.get_channel_display()}',
        f'Estado: {sale.get_status_display()}',
        f'Cliente: {sale.customer_name}',
    ]
    if sale.customer_cedula_rif:
        lines.append(f'Cédula / RIF: {sale.customer_cedula_rif}')
    if sale.customer_phone:
        lines.append(f'Teléfono cliente: {sale.customer_phone}')
    if sale.tracking_number:
        lines.append(f'Envío ({sale.get_shipping_carrier_display()}): Guía {sale.tracking_number}')
    else:
        agency = f' (Ag. {sale.shipping_agency_number})' if sale.shipping_agency_number else ''
        lines.append(f'Entrega: {sale.get_shipping_carrier_display()}{agency}')
    if sale.shipping_address:
        lines.append(f'Dirección: {sale.shipping_address}')

    if partner is not None:
        lines.append(f'Socio: {partner.display_name} ({partner.partner_code or "S/C"})')

    lines.append('')
    lines.append('*Detalle de repuestos:*')
    for idx, item in enumerate(items, start=1):
        lines.append(
            f'{idx}. {item.product_name} ({item.product_reference}) '
            f'x{item.quantity} = ${item.line_total_usd:.2f} USD'
        )

    lines.append('')
    lines.append(f'Subtotal Base{" (Socio)" if partner else ""}: ${pricing["base_usd"]:.2f}')
    lines.append(f'IVA ({pricing["iva_percent"]}%): ${pricing["iva_usd"]:.2f}')
    lines.append(
        f'*Total c/ IVA{" (Socio)" if partner else ""}: ${pricing["total_with_iva_usd"]:.2f} '
        f'(Bs. {pricing["total_with_iva_ves"]:,.2f})*'
    )
    if partner is None and sale.igtf_usd and sale.igtf_usd > 0:
        lines.append(f'IGTF Divisas aplicado: +${sale.igtf_usd:.2f} USD')
    return subject, '\n'.join(lines)


def _render_sale_html_email(
    *,
    subject: str,
    message: str,
    sale: Sale,
    event: str,
    audience: str,
) -> str:
    """Genera una plantilla HTML limpia con identidad Northline para confirmación al cliente y equipo."""
    badge = 'Confirmación de Compra' if audience == NotificationLog.Audience.CUSTOMER else _event_title(event)
    body_rows = []
    for raw_line in message.splitlines():
        clean = raw_line.strip().replace('*', '')
        if not clean:
            body_rows.append('<tr><td style="height:8px;"></td></tr>')
            continue
        is_total = clean.startswith('Total c/ IVA') or clean.startswith('IGTF Divisas')
        style = (
            'font-weight:700;color:#C8102E;padding:4px 0;font-size:14px;'
            if is_total
            else 'color:#0B1F3A;padding:2px 0;font-size:13px;'
        )
        body_rows.append(f'<tr><td style="{style}">{html_escape(clean)}</td></tr>')

    return (
        '<!DOCTYPE html><html lang="es"><body style="margin:0;padding:24px;background:#F8FAFC;'
        'font-family:Arial,Helvetica,sans-serif;color:#0B1F3A;">'
        '<table width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;'
        'background:#FFFFFF;border:1px solid #C0C5CE;border-radius:8px;overflow:hidden;">'
        '<tr><td style="background:#0B1F3A;padding:18px 24px;border-bottom:4px solid #C8102E;">'
        '<div style="color:#FFFFFF;font-size:18px;font-weight:700;letter-spacing:0.5px;">NORTHLINE AUTO PARTS</div>'
        f'<div style="color:#C0C5CE;font-size:12px;margin-top:4px;">{html_escape(badge)} · {html_escape(sale.order_number)}</div>'
        '</td></tr>'
        f'<tr><td style="padding:20px 24px;"><p style="margin:0 0 12px;font-size:13px;color:#475569;">{html_escape(subject)}</p>'
        f'<table width="100%" cellpadding="0" cellspacing="0">{"".join(body_rows)}</table>'
        '</td></tr>'
        '<tr><td style="background:#F8FAFC;padding:12px 24px;border-top:1px solid #E2E8F0;font-size:11px;color:#64748B;">'
        'Northline Auto Parts Venezuela · northlineautoparts.com · WhatsApp: +58 424-8113203'
        '</td></tr></table></body></html>'
    )


def _post_json(url: str, payload: dict, headers: dict[str, str] | None = None) -> tuple[int, str]:
    body = json.dumps(payload).encode('utf-8')
    req_headers = {'Content-Type': 'application/json', **(headers or {})}
    req = urlrequest.Request(url, data=body, headers=req_headers, method='POST')
    with urlrequest.urlopen(req, timeout=10) as resp:
        return resp.status, resp.read().decode('utf-8', errors='replace')


def _send_via_console(to_number: str, message: str) -> tuple[str, str, str]:
    logger.info('[WhatsApp Bot CONSOLE -> %s]\n%s', to_number, message)
    return NotificationLog.Status.SENT, 'CONSOLE', f'Registrado en consola para {to_number}', ''


def _send_via_meta_cloud(to_number: str, message: str) -> tuple[str, str, str]:
    phone_id = getattr(settings, 'WHATSAPP_CLOUD_PHONE_NUMBER_ID', '')
    token = getattr(settings, 'WHATSAPP_CLOUD_ACCESS_TOKEN', '')
    version = getattr(settings, 'WHATSAPP_CLOUD_API_VERSION', 'v21.0')
    template_name = getattr(settings, 'WHATSAPP_CLOUD_TEMPLATE_NAME', '')

    if not phone_id or not token:
        return (
            NotificationLog.Status.SKIPPED,
            'META_CLOUD',
            '',
            'Falta WHATSAPP_CLOUD_PHONE_NUMBER_ID o WHATSAPP_CLOUD_ACCESS_TOKEN.',
        )

    url = f'https://graph.facebook.com/{version}/{phone_id}/messages'
    if template_name:
        payload = {
            'messaging_product': 'whatsapp',
            'to': to_number,
            'type': 'template',
            'template': {
                'name': template_name,
                'language': {'code': 'es'},
                'components': [
                    {'type': 'body', 'parameters': [{'type': 'text', 'text': message[:900]}]}
                ],
            },
        }
    else:
        payload = {
            'messaging_product': 'whatsapp',
            'to': to_number,
            'type': 'text',
            'text': {'preview_url': False, 'body': message},
        }

    _, resp_text = _post_json(url, payload, headers={'Authorization': f'Bearer {token}'})
    return NotificationLog.Status.SENT, 'META_CLOUD', resp_text[:1000], ''


def _send_via_evolution(to_number: str, message: str) -> tuple[str, str, str]:
    base_url = getattr(settings, 'WHATSAPP_EVOLUTION_BASE_URL', '').rstrip('/')
    instance = getattr(settings, 'WHATSAPP_EVOLUTION_INSTANCE', '')
    api_key = getattr(settings, 'WHATSAPP_EVOLUTION_API_KEY', '')

    if not base_url or not instance or not api_key:
        return (
            NotificationLog.Status.SKIPPED,
            'EVOLUTION',
            '',
            'Falta WHATSAPP_EVOLUTION_BASE_URL, INSTANCE o API_KEY.',
        )

    url = f'{base_url}/message/sendText/{instance}'
    payload = {'number': to_number, 'text': message}
    _, resp_text = _post_json(url, payload, headers={'apikey': api_key})
    return NotificationLog.Status.SENT, 'EVOLUTION', resp_text[:1000], ''


def _send_via_webhook(to_number: str, message: str) -> tuple[str, str, str]:
    webhook_url = getattr(settings, 'WHATSAPP_WEBHOOK_URL', '').strip()
    secret = getattr(settings, 'WHATSAPP_WEBHOOK_SECRET', '').strip()

    if not webhook_url:
        return (
            NotificationLog.Status.SKIPPED,
            'WEBHOOK',
            '',
            'WHATSAPP_WEBHOOK_URL no configurado.',
        )

    headers = {'X-Webhook-Secret': secret} if secret else {}
    payload = {'to': to_number, 'message': message}
    _, resp_text = _post_json(webhook_url, payload, headers=headers)
    return NotificationLog.Status.SENT, 'WEBHOOK', resp_text[:1000], ''


_WHATSAPP_DISPATCHERS = {
    'CONSOLE': _send_via_console,
    'META_CLOUD': _send_via_meta_cloud,
    'EVOLUTION': _send_via_evolution,
    'WEBHOOK': _send_via_webhook,
}


def send_whatsapp_text(raw_number: str, message: str) -> tuple[str, str, str, str]:
    """Envía un mensaje de texto por el proveedor WhatsApp configurado y devuelve (status, provider, resp, err)."""
    to_number = normalize_whatsapp_number(raw_number)
    provider = getattr(settings, 'NORTHLINE_WHATSAPP_PROVIDER', 'CONSOLE').upper()

    if not to_number:
        return (
            NotificationLog.Status.SKIPPED,
            provider,
            '',
            'Número de WhatsApp inválido o vacío.',
        )

    dispatcher = _WHATSAPP_DISPATCHERS.get(provider)
    if not dispatcher:
        return (
            NotificationLog.Status.FAILED,
            provider,
            '',
            f'Proveedor WhatsApp desconocido: {provider}',
        )

    try:
        return dispatcher(to_number, message)
    except (urlerror.HTTPError, urlerror.URLError, OSError, ValueError) as exc:
        logger.warning('Error enviando WhatsApp Bot (%s) a %s: %s', provider, to_number, exc)
        return (
            NotificationLog.Status.FAILED,
            provider,
            '',
            str(exc)[:500],
        )


def deliver_whatsapp_notification(
    *,
    sale: Sale,
    event: str,
    audience: str,
    raw_number: str,
    message: str,
    partner: User | None = None,
) -> NotificationLog:
    to_number = normalize_whatsapp_number(raw_number)
    log_status, used_provider, resp_text, err_msg = send_whatsapp_text(raw_number, message)

    return NotificationLog.objects.create(
        sale=sale,
        partner=partner,
        event=event,
        channel=NotificationLog.Channel.WHATSAPP,
        audience=audience,
        recipient=to_number or raw_number or '(vacío)',
        message=message,
        provider=used_provider,
        status=log_status,
        response_payload=resp_text,
        error_message=err_msg,
    )


def deliver_email_notification(
    *,
    sale: Sale,
    event: str,
    audience: str,
    recipient_email: str,
    subject: str,
    message: str,
    partner: User | None = None,
) -> NotificationLog:
    clean_email = (recipient_email or '').strip()
    backend_name = getattr(settings, 'EMAIL_BACKEND', '').rsplit('.', 1)[-1]

    if not clean_email:
        return NotificationLog.objects.create(
            sale=sale,
            partner=partner,
            event=event,
            channel=NotificationLog.Channel.EMAIL,
            audience=audience,
            recipient='(vacío)',
            subject=subject,
            message=message,
            provider=backend_name,
            status=NotificationLog.Status.SKIPPED,
            error_message='Correo destinatario vacío.',
        )

    try:
        html_body = _render_sale_html_email(
            subject=subject,
            message=message,
            sale=sale,
            event=event,
            audience=audience,
        )
        send_mail(
            subject=subject,
            message=message.replace('*', ''),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[clean_email],
            html_message=html_body,
            fail_silently=False,
        )
        log_status = NotificationLog.Status.SENT
        err_msg = ''
    except Exception as exc:
        logger.warning('Error enviando correo (%s) a %s: %s', event, clean_email, exc)
        log_status = NotificationLog.Status.FAILED
        err_msg = str(exc)[:500]

    return NotificationLog.objects.create(
        sale=sale,
        partner=partner,
        event=event,
        channel=NotificationLog.Channel.EMAIL,
        audience=audience,
        recipient=clean_email,
        subject=subject,
        message=message,
        provider=backend_name,
        status=log_status,
        error_message=err_msg,
    )


def dispatch_sale_notifications(sale_id: int, event: str) -> list[NotificationLog]:
    sale = (
        Sale.objects.prefetch_related('items__product_owner')
        .filter(pk=sale_id)
        .first()
    )
    if not sale:
        return []

    logs: list[NotificationLog] = []
    subject, store_msg = format_sale_message(sale, event, partner=None)

    # 1. Notificar a correos administrativos / tienda
    for admin_email in getattr(settings, 'NORTHLINE_NOTIFY_EMAILS', []):
        logs.append(
            deliver_email_notification(
                sale=sale,
                event=event,
                audience=NotificationLog.Audience.ADMIN,
                recipient_email=admin_email,
                subject=subject,
                message=store_msg,
            )
        )

    # 2. Notificar por Bot WhatsApp a números de tienda / caja
    for admin_phone in getattr(settings, 'NORTHLINE_NOTIFY_WHATSAPP_NUMBERS', []):
        logs.append(
            deliver_whatsapp_notification(
                sale=sale,
                event=event,
                audience=NotificationLog.Audience.ADMIN,
                raw_number=admin_phone,
                message=store_msg,
            )
        )

    # 3. Notificar al cliente (si proporcionó correo o si está habilitado WhatsApp saliente a clientes)
    if sale.customer_email:
        logs.append(
            deliver_email_notification(
                sale=sale,
                event=event,
                audience=NotificationLog.Audience.CUSTOMER,
                recipient_email=sale.customer_email,
                subject=subject,
                message=store_msg,
            )
        )

    if getattr(settings, 'NORTHLINE_NOTIFY_CUSTOMER_WHATSAPP', False) and sale.customer_phone:
        logs.append(
            deliver_whatsapp_notification(
                sale=sale,
                event=event,
                audience=NotificationLog.Audience.CUSTOMER,
                raw_number=sale.customer_phone,
                message=store_msg,
            )
        )

    # 4. Notificar a cada SOCIO propietario cuyos repuestos se hayan vendido en la orden
    if getattr(settings, 'NORTHLINE_NOTIFY_PARTNER_ON_SALE', True):
        notified_partner_ids: set[int] = set()
        for item in sale.items.all():
            owner = item.product_owner
            if (
                not owner
                or not owner.has_role(User.Role.SOCIO)
                or owner.id in notified_partner_ids
            ):
                continue
            notified_partner_ids.add(owner.id)
            p_subject, p_msg = format_sale_message(sale, event, partner=owner)

            if owner.email:
                logs.append(
                    deliver_email_notification(
                        sale=sale,
                        event=event,
                        audience=NotificationLog.Audience.PARTNER,
                        recipient_email=owner.email,
                        subject=p_subject,
                        message=p_msg,
                        partner=owner,
                    )
                )
            if owner.phone_whatsapp:
                logs.append(
                    deliver_whatsapp_notification(
                        sale=sale,
                        event=event,
                        audience=NotificationLog.Audience.PARTNER,
                        raw_number=owner.phone_whatsapp,
                        message=p_msg,
                        partner=owner,
                    )
                )

    return logs


def schedule_sale_notifications(sale_id: int, event: str) -> None:
    """Programa el envío tras confirmarse la transacción de base de datos."""
    transaction.on_commit(lambda: dispatch_sale_notifications(sale_id, event))
