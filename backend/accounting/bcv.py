from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import AccountingConfig, ExchangeRate


def _parse_rate_decimal(raw_val) -> Decimal:
    text = str(raw_val or '').strip().replace(' ', '')
    if ',' in text and '.' in text:
        text = text.replace('.', '').replace(',', '.')
    elif ',' in text:
        text = text.replace(',', '.')
    val = Decimal(text).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
    if val <= Decimal('1.0000'):
        raise InvalidOperation('Tasa fuera de rango')
    return val


def _http_get_text(url: str, timeout: int = 6) -> str:
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': 'NorthlineAutoParts/1.0 (+https://northlineautoparts.com)',
            'Accept': 'application/json, text/html;q=0.9',
        },
    )
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return resp.read().decode('utf-8', errors='ignore')


def fetch_live_bcv_rate() -> tuple[Decimal, str]:
    """
    Consulta la tasa oficial USD del Banco Central de Venezuela desde fuentes públicas
    (DolarAPI Venezuela oficial, PyDolarVE o portal oficial bcv.org.ve).
    """
    custom_url = os.environ.get('NORTHLINE_BCV_API_URL', '').strip()
    errors = []

    if custom_url:
        try:
            payload = json.loads(_http_get_text(custom_url, timeout=6))
            raw = payload.get('promedio') or payload.get('price') or payload.get('rate')
            return _parse_rate_decimal(raw), 'Fuente configurada'
        except Exception as exc:
            errors.append(f'custom: {exc}')

    # 1. DolarAPI Venezuela (BCV oficial)
    try:
        payload = json.loads(_http_get_text('https://ve.dolarapi.com/v1/dolares/oficial', timeout=6))
        raw = payload.get('promedio') or payload.get('venta') or payload.get('compra')
        return _parse_rate_decimal(raw), 'DolarAPI BCV Oficial'
    except Exception as exc:
        errors.append(f'dolarapi: {exc}')

    # 2. PyDolarVE monitor BCV
    try:
        payload = json.loads(_http_get_text('https://pydolarve.org/api/v2/dollar?monitor=bcv', timeout=6))
        monitors = payload.get('monitors') if isinstance(payload, dict) else None
        raw = (
            (monitors.get('usd') or {}).get('price')
            if isinstance(monitors, dict)
            else payload.get('price')
        )
        return _parse_rate_decimal(raw), 'PyDolarVE BCV'
    except Exception as exc:
        errors.append(f'pydolarve: {exc}')

    # 3. Portal oficial BCV
    try:
        html = _http_get_text('https://www.bcv.org.ve/', timeout=7)
        match = re.search(
            r'id=["\']dolar["\'].*?<strong>\s*([0-9.,]+)\s*</strong>',
            html,
            re.IGNORECASE | re.DOTALL,
        )
        if not match:
            raise ValueError('No se encontró el bloque USD en bcv.org.ve')
        return _parse_rate_decimal(match.group(1)), 'Portal Oficial BCV'
    except Exception as exc:
        errors.append(f'bcv.org.ve: {exc}')

    raise ValidationError(
        'No se pudo obtener automáticamente la tasa BCV en este momento. '
        'Puedes ingresarla manualmente mientras se restablece la conexión.'
    )


def sync_bcv_exchange_rate(*, actor=None, fetcher=None) -> ExchangeRate:
    """Obtiene la tasa BCV actual, la guarda como vigente y registra el resultado."""
    config = AccountingConfig.get_solo()
    get_rate = fetcher or fetch_live_bcv_rate
    try:
        rate_val, provider = get_rate()
    except ValidationError as exc:
        config.last_bcv_sync_at = timezone.now()
        config.last_bcv_sync_status = exc.messages[0][:250]
        config.save(update_fields=['last_bcv_sync_at', 'last_bcv_sync_status', 'updated_at'])
        raise

    rate_obj = ExchangeRate.objects.create(
        rate_ves_per_usd=rate_val,
        source=ExchangeRate.Source.BCV,
        is_active=True,
        notes=f'Sincronización automática ({provider})',
        created_by=actor,
    )
    config.last_bcv_sync_at = timezone.now()
    config.last_bcv_sync_status = f'OK: {rate_val} Bs/USD ({provider})'
    config.save(update_fields=['last_bcv_sync_at', 'last_bcv_sync_status', 'updated_at'])
    return rate_obj


def maybe_auto_sync_bcv_rate(max_age_hours: int = 6) -> bool:
    """
    Si el modo automático BCV está habilitado y han pasado más de `max_age_hours`,
    sincroniza de forma segura sin interrumpir la petición ante fallos de red.
    """
    if 'test' in sys.argv or getattr(settings, 'DISABLE_AUTO_BCV_SYNC', False):
        return False
    config = AccountingConfig.get_solo()
    if not config.auto_sync_bcv:
        return False
    now = timezone.now()
    if config.last_bcv_sync_at and (now - config.last_bcv_sync_at) < timedelta(hours=max_age_hours):
        return False
    try:
        sync_bcv_exchange_rate()
        return True
    except Exception:
        return False
