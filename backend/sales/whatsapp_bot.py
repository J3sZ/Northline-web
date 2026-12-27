import re
from decimal import Decimal
from django.conf import settings
from django.db.models import F, Q, Sum
from django.utils import timezone

from accounting.services import (
    apply_bcv_gap,
    calculate_igtf_amount,
    calculate_iva_and_ves,
    get_active_exchange_rate,
    get_bcv_gap_percent,
    get_financial_summary,
    get_igtf_rate_percent,
    get_iva_rate_percent,
)
from accounts.models import User
from inventory.models import Product
from .models import Sale
from .notifications import normalize_whatsapp_number


def authorize_bot_sender(
    raw_phone: str = '',
    *,
    actor_user: User | None = None,
) -> dict:
    """
    Valida quién ejecuta la consulta del bot y determina su alcance RBAC.
    Permite usuarios internos con phone_whatsapp registrado o números oficiales en NORTHLINE_NOTIFY_WHATSAPP_NUMBERS.
    """
    if actor_user is not None and actor_user.is_authenticated and actor_user.is_active:
        if actor_user.is_internal_staff:
            return {
                'authorized': True,
                'user': actor_user,
                'is_management': actor_user.is_management,
                'is_restricted_socio': actor_user.is_restricted_socio,
                'is_cashier_only': actor_user.is_cashier_only,
                'sender_label': f'{actor_user.display_name} ({actor_user.get_roles_display()})',
            }

    norm = normalize_whatsapp_number(raw_phone)
    if not norm:
        return {'authorized': False, 'user': None, 'sender_label': 'Desconocido'}

    for candidate in User.objects.filter(is_active=True).exclude(phone_whatsapp=''):
        if candidate.is_internal_staff and normalize_whatsapp_number(candidate.phone_whatsapp) == norm:
            return {
                'authorized': True,
                'user': candidate,
                'is_management': candidate.is_management,
                'is_restricted_socio': candidate.is_restricted_socio,
                'is_cashier_only': candidate.is_cashier_only,
                'sender_label': f'{candidate.display_name} ({candidate.get_roles_display()})',
            }

    allowed_store_phones = {
        normalize_whatsapp_number(num)
        for num in getattr(settings, 'NORTHLINE_NOTIFY_WHATSAPP_NUMBERS', [])
    }
    allowed_store_phones.discard('')
    if norm in allowed_store_phones:
        return {
            'authorized': True,
            'user': None,
            'is_management': True,
            'is_restricted_socio': False,
            'is_cashier_only': False,
            'sender_label': f'Número Oficial Tienda ({norm})',
        }

    return {'authorized': False, 'user': None, 'sender_label': norm}


def _help_message(auth: dict) -> str:
    lines = [
        '*BOT NORTHLINE AUTO PARTS · COMANDOS*',
        f'Sesión: {auth["sender_label"]}',
        '',
        '• *tasa* / *bcv* — Tasa BCV, brecha divisa, IVA e IGTF',
        '• *ventas* — Ventas de hoy, acumuladas y pedidos pendientes',
        '• *pendientes* — Últimos pedidos web esperando pago',
        '• *pedido NL-2026-00001* — Detalle completo de una orden',
        '• *inventario* — Resumen de SKUs, stock bajo y valuación',
        '• *buscar <repuesto / OEM / carro año>* — Stock y precios (ej. _buscar Elantra 2009_ o _buscar 7090_)',
    ]
    if auth['is_management']:
        lines.append('• *cajas* / *balance* — Saldos en cajas USD/Bs y tesorería')
    lines.append('')
    lines.append('_Tip: también puedes escribir directamente el código OEM o carro/año._')
    return '\n'.join(lines)


def _reply_rate() -> str:
    rate = get_active_exchange_rate()
    gap = get_bcv_gap_percent()
    iva = get_iva_rate_percent()
    igtf = get_igtf_rate_percent()
    sample_ref = apply_bcv_gap(Decimal('100.00'), gap)
    sample_bcv = calculate_iva_and_ves(sample_ref, rate=rate, iva_percent=iva)
    sample_div = calculate_iva_and_ves(Decimal('100.00'), rate=rate, iva_percent=iva)
    div_igtf = calculate_igtf_amount(sample_div['total_with_iva_usd'], is_divisa=True, igtf_percent=igtf)
    return '\n'.join(
        [
            '*TASA BCV Y PARÁMETROS FISCALES*',
            f'• Tasa BCV vigente: *1 USD = {rate:,.4f} Bs.*',
            f'• Brecha Pago Divisa vs BCV: *{gap:.2f}%*',
            f'• IVA: *{iva:.2f}%* · IGTF Divisas: *{igtf:.2f}%*',
            '',
            f'Ejemplo repuesto base $100 USD:',
            f'• REF BCV + IVA: *${sample_bcv["total_with_iva_usd"]:.2f}* (Bs. {sample_bcv["total_with_iva_ves"]:,.2f})',
            f'• Pago Divisa (+IVA +IGTF): *${sample_div["total_with_iva_usd"] + div_igtf:.2f} USD*',
        ]
    )


def _reply_sales(auth: dict) -> str:
    today = timezone.localdate()
    confirmed_statuses = [Sale.Status.PAID, Sale.Status.SHIPPED, Sale.Status.DELIVERED]
    sales_qs = Sale.objects.filter(status__in=confirmed_statuses)
    pending_qs = Sale.objects.filter(status=Sale.Status.PENDING)
    user = auth['user']

    if auth['is_restricted_socio'] and user is not None:
        sales_qs = sales_qs.filter(items__product_owner=user).distinct()
        pending_qs = pending_qs.filter(items__product_owner=user).distinct()
        today_qs = sales_qs.filter(created_at__date=today)
        from .models import SaleItem

        today_items = SaleItem.objects.filter(sale__in=today_qs, product_owner=user)
        all_items = SaleItem.objects.filter(sale__in=sales_qs, product_owner=user)
        today_rev = sum((i.line_total_usd for i in today_items), Decimal('0.00'))
        total_rev = sum((i.line_total_usd for i in all_items), Decimal('0.00'))
        scope_note = f' (Socio {user.partner_code or user.display_name})'
    else:
        today_qs = sales_qs.filter(created_at__date=today)
        today_rev = today_qs.aggregate(t=Sum('total_usd'))['t'] or Decimal('0.00')
        total_rev = sales_qs.aggregate(t=Sum('total_usd'))['t'] or Decimal('0.00')
        scope_note = ''

    rev_calc = calculate_iva_and_ves(total_rev)
    today_calc = calculate_iva_and_ves(today_rev)
    return '\n'.join(
        [
            f'*RESUMEN DE VENTAS{scope_note.upper()}*',
            f'• Hoy ({today}): *{today_qs.count()} ventas* · Base ${today_rev:,.2f} · c/IVA *${today_calc["total_with_iva_usd"]:,.2f}*',
            f'• Acumulado confirmadas: *{sales_qs.count()} ventas* ({sales_qs.filter(channel=Sale.Channel.POS).count()} POS / {sales_qs.filter(channel=Sale.Channel.WEB_WHATSAPP).count()} Web)',
            f'• Base acumulada: ${total_rev:,.2f} · Total c/IVA: *${rev_calc["total_with_iva_usd"]:,.2f}* (Bs. {rev_calc["total_with_iva_ves"]:,.2f})',
            f'• Pedidos pendientes de pago: *{pending_qs.count()}*',
        ]
    )


def _reply_pending(auth: dict) -> str:
    qs = Sale.objects.filter(status=Sale.Status.PENDING).order_by('-created_at')
    if auth['is_restricted_socio'] and auth['user'] is not None:
        qs = qs.filter(items__product_owner=auth['user']).distinct()
    orders = list(qs[:5])
    if not orders:
        return '*PEDIDOS PENDIENTES*\nNo hay pedidos pendientes de cobro en este momento.'

    lines = [f'*PEDIDOS PENDIENTES ({qs.count()} totales, últimos {len(orders)}):*']
    for o in orders:
        calc = calculate_iva_and_ves(o.total_usd)
        lines.append(
            f'• *{o.order_number}* · {o.customer_name} ({o.get_shipping_carrier_display()}) — '
            f'c/IVA *${calc["total_with_iva_usd"]:.2f}* (Bs. {calc["total_with_iva_ves"]:,.2f})'
        )
    return '\n'.join(lines)


def _reply_order_detail(auth: dict, order_query: str) -> str:
    code = order_query.strip().lstrip('#').upper()
    qs = Sale.objects.prefetch_related('items').filter(order_number__iexact=code)
    if auth['is_restricted_socio'] and auth['user'] is not None:
        qs = qs.filter(items__product_owner=auth['user']).distinct()
    sale = qs.first()
    if not sale:
        return f'No se encontró el pedido *{code}* dentro de tu alcance.'

    calc = calculate_iva_and_ves(sale.total_usd)
    lines = [
        f'*PEDIDO {sale.order_number}*',
        f'• Estado: *{sale.get_status_display()}* ({sale.get_channel_display()})',
        f'• Cliente: {sale.customer_name} {f"· {sale.customer_phone}" if sale.customer_phone else ""}',
        f'• Envío: {sale.get_shipping_carrier_display()}'
        + (f' Ag. {sale.shipping_agency_number}' if sale.shipping_agency_number else '')
        + (f' · Guía {sale.tracking_number}' if sale.tracking_number else ''),
        '',
        '*Repuestos:*',
    ]
    items = list(sale.items.all())
    if auth['is_restricted_socio'] and auth['user'] is not None:
        items = [i for i in items if i.product_owner_id == auth['user'].id]
    for it in items:
        lines.append(f'- {it.quantity}x {it.product_name} ({it.product_reference}) = ${it.line_total_usd:.2f}')
    lines.append('')
    lines.append(f'Total c/IVA: *${calc["total_with_iva_usd"]:.2f}* (Bs. {calc["total_with_iva_ves"]:,.2f})')
    if sale.igtf_usd and sale.igtf_usd > 0:
        lines.append(f'IGTF recaudado: +${sale.igtf_usd:.2f} USD')
    return '\n'.join(lines)


def _reply_inventory(auth: dict) -> str:
    qs = Product.objects.filter(is_active=True)
    if auth['is_restricted_socio'] and auth['user'] is not None:
        qs = qs.filter(owner=auth['user'])

    active_skus = qs.count()
    units = qs.aggregate(u=Sum('stock_quantity'))['u'] or 0
    low_qs = qs.filter(stock_quantity__lte=F('min_stock_alert')).order_by('stock_quantity', 'name')
    retail_val = sum((p.price_usd * p.stock_quantity for p in qs), Decimal('0.00'))

    lines = [
        '*ESTADO DE INVENTARIO*',
        f'• SKUs activos: *{active_skus}* · Unidades en stock: *{units}*',
        f'• Valuación venta base (Divisa): *${retail_val:,.2f} USD*',
    ]
    if not auth['is_cashier_only']:
        cost_val = sum((p.cost_usd * p.stock_quantity for p in qs), Decimal('0.00'))
        lines.append(f'• Costo inventario: ${cost_val:,.2f} · Margen bruto proyectado: *${retail_val - cost_val:,.2f}*')

    low_list = list(low_qs[:6])
    lines.append(f'• Alertas de stock bajo: *{low_qs.count()}*')
    if low_list:
        for p in low_list:
            lines.append(f'  - *{p.reference}* · {p.name}: *{p.stock_quantity} uds* (mín. {p.min_stock_alert})')
    return '\n'.join(lines)


def _reply_product_search(auth: dict, query: str) -> str:
    clean = query.strip()
    if not clean:
        return 'Indica qué deseas buscar. Ejemplo: *buscar bujia 7090* o *buscar Elantra 2009*.'

    qs = (
        Product.objects.select_related('brand', 'category')
        .prefetch_related('compatible_brands')
        .filter(is_active=True)
    )
    if auth['is_restricted_socio'] and auth['user'] is not None:
        qs = qs.filter(owner=auth['user'])

    text_tokens = []
    year_tokens = []
    for tok in clean.split():
        if tok.isdigit() and len(tok) == 4 and 1960 <= int(tok) <= 2035:
            year_tokens.append(int(tok))
        else:
            text_tokens.append(tok)

    for tok in text_tokens:
        qs = qs.filter(
            Q(name__icontains=tok)
            | Q(reference__icontains=tok)
            | Q(store_sku__icontains=tok)
            | Q(oem_code__icontains=tok)
            | Q(alt_oem_codes__icontains=tok)
            | Q(subtitle__icontains=tok)
            | Q(compatible_vehicles__icontains=tok)
            | Q(brand__name__icontains=tok)
            | Q(compatible_brands__name__icontains=tok)
        )

    matches = list(qs.distinct())
    if year_tokens:
        filtered = []
        for p in matches:
            haystack = ' '.join([p.name, p.subtitle, p.compatible_vehicles, p.oem_code, p.alt_oem_codes])
            ranges = [
                (int(a), int(b))
                for a, b in re.findall(r'\b(19\d{2}|20\d{2})\s*[-–]\s*(19\d{2}|20\d{2})\b', haystack)
            ]
            if all(str(yr) in haystack or any(lo <= yr <= hi for lo, hi in ranges) for yr in year_tokens):
                filtered.append(p)
        matches = filtered

    if not matches:
        return f'No se encontraron repuestos para *"{clean}"*.'

    rate = get_active_exchange_rate()
    gap = get_bcv_gap_percent()
    iva = get_iva_rate_percent()
    igtf = get_igtf_rate_percent()

    lines = [f'*RESULTADOS PARA "{clean}" ({len(matches)} encontrados):*']
    for p in matches[:5]:
        ref_bcv = apply_bcv_gap(p.price_usd, gap)
        bcv_calc = calculate_iva_and_ves(ref_bcv, rate=rate, iva_percent=iva)
        div_calc = calculate_iva_and_ves(p.price_usd, rate=rate, iva_percent=iva)
        div_igtf = calculate_igtf_amount(div_calc['total_with_iva_usd'], is_divisa=True, igtf_percent=igtf)
        div_tot = div_calc['total_with_iva_usd'] + div_igtf
        brands_txt = ', '.join(p.brand_names)
        loc = f' · Ubic: {p.warehouse_location}' if p.warehouse_location else ''
        lines.append(
            f'• *{p.name}* (`{p.reference}`)\n'
            f'  Stock: *{p.stock_quantity} uds*{loc} · Marcas: {brands_txt}\n'
            + (f'  OEM: {p.oem_code}\n' if p.oem_code else '')
            + f'  REF BCV c/IVA: *${bcv_calc["total_with_iva_usd"]:.2f}* (Bs. {bcv_calc["total_with_iva_ves"]:,.2f})\n'
            + f'  Pago Divisa (IVA+IGTF): *${div_tot:.2f} USD*'
        )
    if len(matches) > 5:
        lines.append(f'_...y {len(matches) - 5} resultados más en el panel web._')
    return '\n'.join(lines)


def _reply_balances(auth: dict) -> str:
    if not auth['is_management']:
        return 'Este comando está restringido al rol Administrador, Owner o Dev.'
    s = get_financial_summary()
    lines = [
        '*SALDOS EN CAJAS Y TESORERÍA*',
        f'• Tasa BCV: {s["exchange_rate_ves_per_usd"]} Bs/USD',
        f'• Tesorería Consolidada: *${s["total_treasury_usd_equivalent"]} USD* (Bs. {s["total_treasury_ves_equivalent"]})',
        '',
    ]
    for acc in s['accounts']:
        cur_prefix = 'Bs. ' if acc['currency'] == 'VES' else '$'
        lines.append(
            f'• *{acc["name"]}* ({acc["currency"]}): {cur_prefix}{acc["current_balance"]} '
            f'(eq. ${acc["equivalent_usd"]} USD)'
        )
    return '\n'.join(lines)


def process_whatsapp_bot_query(
    *,
    sender_phone: str = '',
    text: str = '',
    actor_user: User | None = None,
) -> dict:
    """Procesa un mensaje de consulta dirigido al Bot de WhatsApp con control RBAC."""
    auth = authorize_bot_sender(sender_phone, actor_user=actor_user)
    if not auth['authorized']:
        return {
            'authorized': False,
            'command': 'unauthorized',
            'sender': auth['sender_label'],
            'reply': (
                'Acceso no autorizado al Bot interno de Northline Auto Parts. '
                'Registra tu teléfono WhatsApp en Usuarios del panel para habilitar consultas.'
            ),
        }

    raw_text = (text or '').strip()
    lowered = raw_text.lstrip('/').strip().lower()

    if not lowered or lowered in {'ayuda', 'menu', 'menú', 'help', 'hola', 'inicio', 'comandos'}:
        return {
            'authorized': True,
            'command': 'help',
            'sender': auth['sender_label'],
            'reply': _help_message(auth),
        }

    if lowered in {'tasa', 'bcv', 'cambio', 'tasa bcv', 'dolar', 'dólar'}:
        return {
            'authorized': True,
            'command': 'tasa',
            'sender': auth['sender_label'],
            'reply': _reply_rate(),
        }

    if lowered in {'ventas', 'ventas hoy', 'venta', 'resumen', 'reporte'}:
        return {
            'authorized': True,
            'command': 'ventas',
            'sender': auth['sender_label'],
            'reply': _reply_sales(auth),
        }

    if lowered in {'pendientes', 'pedidos', 'pedidos pendientes', 'ordenes', 'órdenes'}:
        return {
            'authorized': True,
            'command': 'pendientes',
            'sender': auth['sender_label'],
            'reply': _reply_pending(auth),
        }

    if lowered in {'inventario', 'stock', 'stock bajo', 'agotados'}:
        return {
            'authorized': True,
            'command': 'inventario',
            'sender': auth['sender_label'],
            'reply': _reply_inventory(auth),
        }

    if lowered in {'cajas', 'balance', 'cuentas', 'tesoreria', 'tesorería', 'contabilidad'}:
        return {
            'authorized': True,
            'command': 'cajas',
            'sender': auth['sender_label'],
            'reply': _reply_balances(auth),
        }

    # Pedido específico: "pedido NL-2026-00001" o "#NL-2026-00001"
    m_order = re.match(r'^(?:pedido|orden|#)\s*([A-Za-z0-9-]+)$', raw_text.lstrip('/'), re.I)
    if m_order:
        return {
            'authorized': True,
            'command': 'pedido',
            'sender': auth['sender_label'],
            'reply': _reply_order_detail(auth, m_order.group(1)),
        }
    if re.match(r'^NL-\d{4}-\d+$', raw_text.strip(), re.I):
        return {
            'authorized': True,
            'command': 'pedido',
            'sender': auth['sender_label'],
            'reply': _reply_order_detail(auth, raw_text.strip()),
        }

    # Búsqueda explícita o implícita por OEM/nombre/carro
    m_search = re.match(
        r'^(?:buscar|repuesto|stock|precio|oem|carro|pieza)\s+(.+)$',
        raw_text.lstrip('/'),
        re.I,
    )
    search_term = m_search.group(1) if m_search else raw_text.lstrip('/')
    return {
        'authorized': True,
        'command': 'buscar',
        'sender': auth['sender_label'],
        'reply': _reply_product_search(auth, search_term),
    }


def extract_inbound_webhook_messages(payload: dict) -> list[tuple[str, str]]:
    """
    Extrae pares (telefono, texto) desde payloads de:
    1) Meta WhatsApp Cloud API
    2) Evolution API (messages.upsert)
    3) Webhook genérico ({from/phone/sender, text/message/body})
    """
    messages: list[tuple[str, str]] = []
    if not isinstance(payload, dict):
        return messages

    # 1. Meta Cloud API
    if isinstance(payload.get('entry'), list):
        for entry in payload['entry']:
            for change in entry.get('changes', []) or []:
                val = change.get('value') or {}
                for msg in val.get('messages', []) or []:
                    sender = str(msg.get('from') or '')
                    body = ''
                    if isinstance(msg.get('text'), dict):
                        body = msg['text'].get('body') or ''
                    elif msg.get('button', {}).get('text'):
                        body = msg['button']['text']
                    if sender and body:
                        messages.append((sender, body))
        return messages

    # 2. Evolution API
    if 'data' in payload and isinstance(payload.get('data'), dict):
        data = payload['data']
        key = data.get('key') or {}
        if key.get('fromMe'):
            return messages
        remote = str(key.get('remoteJid') or data.get('remoteJid') or '')
        sender = remote.split('@', 1)[0]
        msg_obj = data.get('message') or {}
        body = (
            msg_obj.get('conversation')
            or (msg_obj.get('extendedTextMessage') or {}).get('text')
            or ''
        )
        if sender and body:
            messages.append((sender, body))
        return messages

    # 3. Genérico / WAHA / n8n
    sender = str(payload.get('from') or payload.get('phone') or payload.get('sender') or '')
    body = str(payload.get('text') or payload.get('message') or payload.get('body') or '')
    if sender and body:
        messages.append((sender, body))
    return messages


def get_whatsapp_bot_status_summary() -> dict:
    """Resumen seguro de configuración de WhatsApp Bot y correo SMTP (sin exponer secretos)."""
    provider = getattr(settings, 'NORTHLINE_WHATSAPP_PROVIDER', 'CONSOLE').upper()
    email_host = getattr(settings, 'EMAIL_HOST', '')
    email_user = getattr(settings, 'EMAIL_HOST_USER', '')
    email_configured = bool(email_host and email_user)

    wa_configured = (
        (provider == 'META_CLOUD' and bool(getattr(settings, 'WHATSAPP_CLOUD_PHONE_NUMBER_ID', '') and getattr(settings, 'WHATSAPP_CLOUD_ACCESS_TOKEN', '')))
        or (provider == 'EVOLUTION' and bool(getattr(settings, 'WHATSAPP_EVOLUTION_BASE_URL', '') and getattr(settings, 'WHATSAPP_EVOLUTION_API_KEY', '')))
        or (provider == 'WEBHOOK' and bool(getattr(settings, 'WHATSAPP_WEBHOOK_URL', '')))
        or provider == 'CONSOLE'
    )

    staff_phones = [
        {
            'id': u.id,
            'name': u.display_name,
            'roles': u.get_role_labels(),
            'phone': u.phone_whatsapp,
        }
        for u in User.objects.filter(is_active=True).exclude(phone_whatsapp='').order_by('id')
        if u.is_internal_staff
    ]

    return {
        'whatsapp_provider': provider,
        'whatsapp_provider_configured': wa_configured,
        'webhook_path': '/api/sales/whatsapp-bot/webhook/',
        'verify_token_configured': bool(getattr(settings, 'WHATSAPP_BOT_VERIFY_TOKEN', '')),
        'notify_whatsapp_numbers': list(getattr(settings, 'NORTHLINE_NOTIFY_WHATSAPP_NUMBERS', [])),
        'notify_customer_whatsapp': bool(getattr(settings, 'NORTHLINE_NOTIFY_CUSTOMER_WHATSAPP', False)),
        'notify_partner_on_sale': bool(getattr(settings, 'NORTHLINE_NOTIFY_PARTNER_ON_SALE', True)),
        'email_backend': getattr(settings, 'EMAIL_BACKEND', '').rsplit('.', 1)[-1],
        'email_smtp_configured': email_configured,
        'default_from_email': getattr(settings, 'DEFAULT_FROM_EMAIL', ''),
        'notify_emails': list(getattr(settings, 'NORTHLINE_NOTIFY_EMAILS', [])),
        'authorized_staff_phones': staff_phones,
        'commands': [
            'tasa',
            'ventas',
            'pendientes',
            'inventario',
            'buscar 7090',
            'buscar Elantra 2009',
            'cajas',
        ],
    }
