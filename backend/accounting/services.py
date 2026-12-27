from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    AccountCategory,
    AccountingConfig,
    ExchangeRate,
    FinancialAccount,
    LedgerEntry,
)


DIVISA_PAYMENT_METHODS = {'EFECTIVO_USD', 'ZELLE', 'BINANCE_USDT'}
VES_PAYMENT_METHODS = {'PAGO_MOVIL', 'PUNTO_VENTA', 'TRANSFERENCIA_BS'}
IGTF_COLLECTED_CATEGORY_CODE = '2.1.02'
IGTF_EXPENSE_CATEGORY_CODE = '5.2.05'


def get_active_exchange_rate_record() -> ExchangeRate | None:
    return ExchangeRate.objects.filter(is_active=True).order_by('-effective_date', '-id').first()


def get_active_exchange_rate() -> Decimal:
    latest = get_active_exchange_rate_record()
    if latest:
        return latest.rate_ves_per_usd
    return Decimal(str(getattr(settings, 'NORTHLINE_DEFAULT_EXCHANGE_RATE', '55.00')))


def get_iva_rate_percent() -> Decimal:
    return AccountingConfig.get_solo().iva_rate_percent


def get_bcv_gap_percent() -> Decimal:
    return AccountingConfig.get_solo().bcv_gap_percent


def get_igtf_rate_percent() -> Decimal:
    return AccountingConfig.get_solo().igtf_rate_percent


def is_divisa_payment(*, method: str | None = None, currency: str | None = None) -> bool:
    """Determina si un pago se realiza en divisa/cripto sujeto al 3% IGTF."""
    m = (method or '').upper()
    c = (currency or '').upper()
    if m == 'CREDITO' or m in VES_PAYMENT_METHODS:
        return False
    return m in DIVISA_PAYMENT_METHODS or c == FinancialAccount.Currency.USD


def calculate_igtf_amount(
    amount: Decimal, *, is_divisa: bool = True, igtf_percent: Decimal | None = None
) -> Decimal:
    if not is_divisa:
        return Decimal('0.00')
    base = Decimal(amount).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    if base <= 0:
        return Decimal('0.00')
    pct = Decimal(igtf_percent if igtf_percent is not None else get_igtf_rate_percent())
    return (base * pct / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def apply_bcv_gap(street_usd: Decimal, gap_percent: Decimal | None = None) -> Decimal:
    base = Decimal(street_usd).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    gap = Decimal(gap_percent if gap_percent is not None else get_bcv_gap_percent())
    return (base * (Decimal('1') + (gap / Decimal('100')))).quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP
    )


def to_ves(amount_usd: Decimal, rate: Decimal | None = None) -> Decimal:
    active_rate = Decimal(rate or get_active_exchange_rate())
    return (Decimal(amount_usd) * active_rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def calculate_iva_and_ves(
    base_usd: Decimal,
    *,
    rate: Decimal | None = None,
    iva_percent: Decimal | None = None,
) -> dict:
    base = Decimal(base_usd).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    active_rate = Decimal(rate or get_active_exchange_rate())
    pct = Decimal(iva_percent if iva_percent is not None else get_iva_rate_percent())
    iva_usd = (base * pct / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    total_usd = (base + iva_usd).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return {
        'base_usd': base,
        'iva_percent': pct,
        'iva_usd': iva_usd,
        'total_with_iva_usd': total_usd,
        'exchange_rate': active_rate,
        'base_ves': to_ves(base, active_rate),
        'iva_ves': to_ves(iva_usd, active_rate),
        'total_with_iva_ves': to_ves(total_usd, active_rate),
    }


def compute_usd_equivalent(
    currency: str, amount_original: Decimal, exchange_rate: Decimal | None = None
) -> tuple[Decimal, Decimal]:
    amount_original = Decimal(amount_original).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    if currency == FinancialAccount.Currency.USD:
        return amount_original, Decimal('1.0000')
    rate = Decimal(exchange_rate or get_active_exchange_rate())
    if rate <= 0:
        raise ValidationError('La tasa de cambio debe ser mayor que cero.')
    amount_usd = (amount_original / rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return amount_usd, rate


@transaction.atomic
def create_ledger_entry(
    *,
    entry_type: str,
    category: AccountCategory,
    financial_account: FinancialAccount,
    amount_original: Decimal,
    description: str,
    created_by=None,
    exchange_rate: Decimal | None = None,
    target_account: FinancialAccount | None = None,
    source_module: str = LedgerEntry.SourceModule.MANUAL,
    source_id: int | None = None,
    reference_code: str = '',
    partner=None,
    occurred_at=None,
) -> LedgerEntry:
    """
    Registra un asiento contable y actualiza atómicamente los saldos de las cuentas afectadas.
    """
    account = FinancialAccount.objects.select_for_update().get(pk=financial_account.pk)
    amount_original = Decimal(amount_original).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    if amount_original <= 0:
        raise ValidationError('El monto del asiento contable debe ser mayor a cero.')

    amount_usd, applied_rate = compute_usd_equivalent(
        account.currency, amount_original, exchange_rate
    )

    dest_account = None
    if entry_type == LedgerEntry.EntryType.TRANSFER:
        if not target_account or target_account.pk == account.pk:
            raise ValidationError(
                'Una transferencia requiere una cuenta destino distinta a la cuenta origen.'
            )
        dest_account = FinancialAccount.objects.select_for_update().get(pk=target_account.pk)

    if entry_type in {LedgerEntry.EntryType.INCOME, LedgerEntry.EntryType.EQUITY_IN}:
        account.current_balance += amount_original
        account.save(update_fields=['current_balance'])
    elif entry_type in {LedgerEntry.EntryType.EXPENSE, LedgerEntry.EntryType.EQUITY_OUT}:
        account.current_balance -= amount_original
        account.save(update_fields=['current_balance'])
    elif entry_type == LedgerEntry.EntryType.TRANSFER:
        account.current_balance -= amount_original
        account.save(update_fields=['current_balance'])
        if dest_account.currency == account.currency:
            dest_increment = amount_original
        elif dest_account.currency == FinancialAccount.Currency.USD:
            dest_increment = amount_usd
        else:
            rate_to_ves = Decimal(exchange_rate or get_active_exchange_rate())
            dest_increment = (amount_usd * rate_to_ves).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )
        dest_account.current_balance += dest_increment
        dest_account.save(update_fields=['current_balance'])
    else:
        raise ValidationError(f'Tipo de asiento no soportado: {entry_type}')

    entry = LedgerEntry.objects.create(
        entry_type=entry_type,
        category=category,
        financial_account=account,
        target_account=dest_account,
        currency=account.currency,
        amount_original=amount_original,
        exchange_rate=applied_rate,
        amount_usd=amount_usd,
        source_module=source_module,
        source_id=source_id,
        reference_code=reference_code,
        description=description[:255],
        partner=partner,
        created_by=created_by,
        occurred_at=occurred_at or timezone.now(),
    )
    return entry


def get_or_create_system_category(code: str, name: str, category_type: str) -> AccountCategory:
    category, _ = AccountCategory.objects.get_or_create(
        code=code,
        defaults={
            'name': name,
            'category_type': category_type,
        },
    )
    return category


def get_financial_summary(start_date=None, end_date=None) -> dict:
    from sales.models import Sale, SalePayment

    entries = LedgerEntry.objects.all()
    sales_qs = Sale.objects.filter(
        status__in=[Sale.Status.PAID, Sale.Status.SHIPPED, Sale.Status.DELIVERED]
    )

    if start_date:
        entries = entries.filter(occurred_at__date__gte=start_date)
        sales_qs = sales_qs.filter(created_at__date__gte=start_date)
    if end_date:
        entries = entries.filter(occurred_at__date__lte=end_date)
        sales_qs = sales_qs.filter(created_at__date__lte=end_date)

    # Los recaudos IGTF por pagar al SENIAT (2.1.02) entran a caja pero no son utilidad operativa
    operating_entries = entries.exclude(category__code=IGTF_COLLECTED_CATEGORY_CODE)
    total_income_usd = (
        operating_entries.filter(entry_type=LedgerEntry.EntryType.INCOME).aggregate(
            total=Sum('amount_usd')
        )['total']
        or Decimal('0.00')
    )
    total_expenses_usd = (
        operating_entries.filter(entry_type=LedgerEntry.EntryType.EXPENSE).aggregate(
            total=Sum('amount_usd')
        )['total']
        or Decimal('0.00')
    )
    equity_in_usd = (
        entries.filter(entry_type=LedgerEntry.EntryType.EQUITY_IN).aggregate(
            total=Sum('amount_usd')
        )['total']
        or Decimal('0.00')
    )
    equity_out_usd = (
        entries.filter(entry_type=LedgerEntry.EntryType.EQUITY_OUT).aggregate(
            total=Sum('amount_usd')
        )['total']
        or Decimal('0.00')
    )

    sales_agg = sales_qs.aggregate(
        revenue=Sum('total_usd'),
        cogs=Sum('total_cost_usd'),
        igtf=Sum('igtf_usd'),
    )
    sales_revenue_usd = sales_agg['revenue'] or Decimal('0.00')
    total_cogs_usd = sales_agg['cogs'] or Decimal('0.00')
    sales_igtf_usd = (sales_agg['igtf'] or Decimal('0.00')).quantize(Decimal('0.01'))
    divisa_paid_base_usd = (
        SalePayment.objects.filter(sale__in=sales_qs, igtf_amount_usd__gt=0).aggregate(
            total=Sum('amount_usd')
        )['total']
        or Decimal('0.00')
    ).quantize(Decimal('0.01'))
    igtf_paid_expense_usd = (
        entries.filter(
            entry_type=LedgerEntry.EntryType.EXPENSE,
            category__code=IGTF_EXPENSE_CATEGORY_CODE,
        ).aggregate(total=Sum('amount_usd'))['total']
        or Decimal('0.00')
    ).quantize(Decimal('0.01'))
    gross_profit_usd = (sales_revenue_usd - total_cogs_usd).quantize(Decimal('0.01'))
    net_operating_result_usd = (total_income_usd - total_expenses_usd).quantize(Decimal('0.01'))

    latest_record = get_active_exchange_rate_record()
    active_rate = get_active_exchange_rate()
    config = AccountingConfig.get_solo()
    sales_iva = calculate_iva_and_ves(
        sales_revenue_usd, rate=active_rate, iva_percent=config.iva_rate_percent
    )
    sales_total_with_taxes_usd = (
        sales_iva['total_with_iva_usd'] + sales_igtf_usd
    ).quantize(Decimal('0.01'))

    accounts_data = []
    total_cash_usd_equivalent = Decimal('0.00')
    total_cash_ves_equivalent = Decimal('0.00')
    for acc in FinancialAccount.objects.filter(is_active=True).order_by('id'):
        if acc.currency == FinancialAccount.Currency.USD:
            eq_usd = acc.current_balance
            eq_ves = to_ves(acc.current_balance, active_rate)
        else:
            eq_usd = (acc.current_balance / active_rate).quantize(
                Decimal('0.01'), rounding=ROUND_HALF_UP
            )
            eq_ves = acc.current_balance.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        total_cash_usd_equivalent += eq_usd
        total_cash_ves_equivalent += eq_ves
        accounts_data.append(
            {
                'id': acc.id,
                'name': acc.name,
                'account_type': acc.account_type,
                'currency': acc.currency,
                'current_balance': str(acc.current_balance),
                'equivalent_usd': str(eq_usd),
                'equivalent_ves': str(eq_ves),
            }
        )

    return {
        'generated_at': timezone.localtime().strftime('%Y-%m-%d %H:%M:%S'),
        'exchange_rate_ves_per_usd': str(active_rate),
        'exchange_rate_source': latest_record.source if latest_record else 'DEFAULT',
        'exchange_rate_source_label': (
            latest_record.get_source_display()
            if latest_record
            else 'Tasa referencial predeterminada'
        ),
        'exchange_rate_effective_date': (
            timezone.localtime(latest_record.effective_date).strftime('%Y-%m-%d %H:%M')
            if latest_record
            else ''
        ),
        'auto_sync_bcv': config.auto_sync_bcv,
        'iva_rate_percent': str(config.iva_rate_percent),
        'bcv_gap_percent': str(config.bcv_gap_percent),
        'igtf_rate_percent': str(config.igtf_rate_percent),
        'sales_confirmed_count': sales_qs.count(),
        'sales_revenue_usd': str(sales_revenue_usd),
        'sales_iva_16_usd': str(sales_iva['iva_usd']),
        'sales_total_with_iva_usd': str(sales_iva['total_with_iva_usd']),
        'sales_revenue_ves': str(sales_iva['base_ves']),
        'sales_iva_16_ves': str(sales_iva['iva_ves']),
        'sales_total_with_iva_ves': str(sales_iva['total_with_iva_ves']),
        'divisa_paid_base_usd': str(divisa_paid_base_usd),
        'sales_igtf_3_usd': str(sales_igtf_usd),
        'sales_igtf_3_ves': str(to_ves(sales_igtf_usd, active_rate)),
        'sales_total_with_iva_and_igtf_usd': str(sales_total_with_taxes_usd),
        'sales_total_with_iva_and_igtf_ves': str(to_ves(sales_total_with_taxes_usd, active_rate)),
        'igtf_paid_expense_usd': str(igtf_paid_expense_usd),
        'igtf_paid_expense_ves': str(to_ves(igtf_paid_expense_usd, active_rate)),
        'igtf_net_seniat_usd': str(sales_igtf_usd),
        'igtf_net_seniat_ves': str(to_ves(sales_igtf_usd, active_rate)),
        'total_cogs_usd': str(total_cogs_usd),
        'total_cogs_ves': str(to_ves(total_cogs_usd, active_rate)),
        'gross_profit_usd': str(gross_profit_usd),
        'gross_profit_ves': str(to_ves(gross_profit_usd, active_rate)),
        'total_income_usd': str(total_income_usd),
        'total_income_ves': str(to_ves(total_income_usd, active_rate)),
        'total_expenses_usd': str(total_expenses_usd),
        'total_expenses_ves': str(to_ves(total_expenses_usd, active_rate)),
        'net_cashflow_usd': str(net_operating_result_usd),
        'net_cashflow_ves': str(to_ves(net_operating_result_usd, active_rate)),
        'partner_equity_in_usd': str(equity_in_usd),
        'partner_equity_in_ves': str(to_ves(equity_in_usd, active_rate)),
        'partner_equity_out_usd': str(equity_out_usd),
        'partner_equity_out_ves': str(to_ves(equity_out_usd, active_rate)),
        'total_treasury_usd_equivalent': str(total_cash_usd_equivalent.quantize(Decimal('0.01'))),
        'total_treasury_ves_equivalent': str(total_cash_ves_equivalent.quantize(Decimal('0.01'))),
        'accounts': accounts_data,
    }


def build_financial_statement_pdf(
    summary: dict,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
) -> bytes:
    import io
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor('#0B1F3A')
    crimson = colors.HexColor('#C8102E')
    subtle_bg = colors.HexColor('#F8FAFC')
    silver = colors.HexColor('#C0C5CE')

    period_label = (
        f'Período: {start_date or "Inicio"} a {end_date or "Hoy"}'
        if (start_date or end_date)
        else 'Período: Histórico Completo'
    )
    rate_str = summary.get('exchange_rate_ves_per_usd', '0.0000')
    iva_pct = summary.get('iva_rate_percent', '16.00')
    igtf_pct = summary.get('igtf_rate_percent', '3.00')

    story = []
    banner = Table(
        [
            [
                'NORTHLINE AUTO PARTS · ESTADO FINANCIERO',
                f'Generado: {summary.get("generated_at", "")}',
            ]
        ],
        colWidths=[4.9 * inch, 2.5 * inch],
    )
    banner.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, -1), navy),
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.white),
                ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (0, 0), 12),
                ('FONTSIZE', (1, 0), (1, 0), 8.5),
                ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 10),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
                ('LEFTPADDING', (0, 0), (-1, -1), 12),
                ('RIGHTPADDING', (0, 0), (-1, -1), 12),
                ('LINEBELOW', (0, 0), (-1, -1), 2.5, crimson),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f'<b>{period_label}</b> · Tasa BCV aplicada: <b>{rate_str} Bs/USD</b> '
            f'({summary.get("exchange_rate_source_label", "")}) · IVA: <b>{iva_pct}%</b> · '
            f'IGTF Divisas: <b>{igtf_pct}%</b>',
            styles['Normal'],
        )
    )
    story.append(Spacer(1, 10))

    statement_rows = [
        ['Concepto del Estado Financiero', 'Monto USD ($ REF BCV)', 'Conversión Total (Bs.)'],
        ['Ventas Netas Base (REF BCV)', f"${summary['sales_revenue_usd']}", f"Bs. {summary['sales_revenue_ves']}"],
        [f'IVA Calculado ({iva_pct}%)', f"${summary['sales_iva_16_usd']}", f"Bs. {summary['sales_iva_16_ves']}"],
        ['Total Facturado con IVA (REF BCV)', f"${summary['sales_total_with_iva_usd']}", f"Bs. {summary['sales_total_with_iva_ves']}"],
        [f'IGTF Divisas Recaudado ({igtf_pct}% / SENIAT)', f"${summary.get('sales_igtf_3_usd', '0.00')}", f"Bs. {summary.get('sales_igtf_3_ves', '0.00')}"],
        ['Total Facturado con IVA + IGTF', f"${summary.get('sales_total_with_iva_and_igtf_usd', summary['sales_total_with_iva_usd'])}", f"Bs. {summary.get('sales_total_with_iva_and_igtf_ves', summary['sales_total_with_iva_ves'])}"],
        ['Costo de Mercancía Vendida (COGS)', f"${summary['total_cogs_usd']}", f"Bs. {summary['total_cogs_ves']}"],
        ['Utilidad Bruta Comercial', f"${summary['gross_profit_usd']}", f"Bs. {summary['gross_profit_ves']}"],
        ['Ingresos Operativos en Caja', f"${summary['total_income_usd']}", f"Bs. {summary['total_income_ves']}"],
        ['Egresos y Gastos Operativos', f"${summary['total_expenses_usd']}", f"Bs. {summary['total_expenses_ves']}"],
        [f'IGTF Pagado en Egresos/Compras ({igtf_pct}%)', f"${summary.get('igtf_paid_expense_usd', '0.00')}", f"Bs. {summary.get('igtf_paid_expense_ves', '0.00')}"],
        ['Flujo Neto Operativo', f"${summary['net_cashflow_usd']}", f"Bs. {summary['net_cashflow_ves']}"],
        ['Aportes de Socios', f"${summary['partner_equity_in_usd']}", f"Bs. {summary['partner_equity_in_ves']}"],
        ['Retiros / Dividendos de Socios', f"${summary['partner_equity_out_usd']}", f"Bs. {summary['partner_equity_out_ves']}"],
        ['Tesorería Total Consolidada', f"${summary['total_treasury_usd_equivalent']}", f"Bs. {summary['total_treasury_ves_equivalent']}"],
    ]
    stmt_table = Table(statement_rows, colWidths=[3.5 * inch, 1.95 * inch, 1.95 * inch], repeatRows=1)
    stmt_table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), navy),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, subtle_bg]),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#EEF2F7')),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('LINEABOVE', (0, -1), (-1, -1), 1.2, navy),
                ('BOX', (0, 0), (-1, -1), 0.75, silver),
                ('INNERGRID', (0, 0), (-1, -1), 0.4, silver),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('LEFTPADDING', (0, 0), (-1, -1), 8),
                ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(stmt_table)
    story.append(Spacer(1, 14))

    story.append(Paragraph('<b>Desglose por Cajas y Cuentas Bancarias</b>', styles['Heading4']))
    story.append(Spacer(1, 4))
    acc_rows = [['Cuenta / Caja', 'Moneda', 'Saldo Original', 'Equivalente USD', 'Conversión Bs.']]
    for acc in summary.get('accounts', []):
        bal_str = (
            f"${acc['current_balance']}"
            if acc['currency'] == 'USD'
            else f"Bs. {acc['current_balance']}"
        )
        acc_rows.append(
            [
                acc['name'],
                acc['currency'],
                bal_str,
                f"${acc['equivalent_usd']}",
                f"Bs. {acc['equivalent_ves']}",
            ]
        )
    acc_table = Table(acc_rows, colWidths=[2.5 * inch, 0.75 * inch, 1.35 * inch, 1.35 * inch, 1.45 * inch], repeatRows=1)
    acc_table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), navy),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8.5),
                ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, subtle_bg]),
                ('BOX', (0, 0), (-1, -1), 0.75, silver),
                ('INNERGRID', (0, 0), (-1, -1), 0.4, silver),
                ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                ('LEFTPADDING', (0, 0), (-1, -1), 7),
                ('RIGHTPADDING', (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(acc_table)

    doc.build(story)
    return buf.getvalue()
