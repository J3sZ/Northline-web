from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounting.models import AccountCategory, FinancialAccount, LedgerEntry
from accounting.services import (
    IGTF_COLLECTED_CATEGORY_CODE,
    calculate_igtf_amount,
    calculate_iva_and_ves,
    compute_usd_equivalent,
    create_ledger_entry,
    get_active_exchange_rate,
    get_igtf_rate_percent,
    get_or_create_system_category,
    is_divisa_payment,
)
from inventory.models import InventoryMovement, Product
from .models import NotificationLog, Sale, SaleItem, SalePayment
from .notifications import schedule_sale_notifications


@transaction.atomic
def create_sale(
    *,
    items_data: list[dict],
    customer_name: str,
    channel: str = Sale.Channel.POS,
    customer=None,
    customer_phone: str = '',
    customer_email: str = '',
    customer_cedula_rif: str = '',
    shipping_carrier: str = Sale.ShippingCarrier.RETIRO_TIENDA,
    shipping_city: str = '',
    shipping_address: str = '',
    shipping_agency_number: str = '',
    discount_usd: Decimal = Decimal('0.00'),
    shipping_cost_usd: Decimal = Decimal('0.00'),
    notes: str = '',
    created_by=None,
    payments_data: list[dict] | None = None,
    confirm_immediately: bool = False,
) -> Sale:
    """
    Crea una venta o pedido web validando existencia en inventario.
    Si confirm_immediately=True (típico en POS), descuenta inventario y asienta ingreso contable.
    """
    if not items_data:
        raise ValidationError('La venta debe incluir al menos un repuesto.')

    sale = Sale.objects.create(
        channel=channel,
        status=Sale.Status.PENDING,
        customer=customer,
        customer_name=customer_name.strip() or 'Consumidor Final',
        customer_phone=customer_phone.strip(),
        customer_email=customer_email.strip(),
        customer_cedula_rif=customer_cedula_rif.strip(),
        shipping_carrier=shipping_carrier,
        shipping_city=shipping_city.strip(),
        shipping_address=shipping_address.strip(),
        shipping_agency_number=shipping_agency_number.strip(),
        discount_usd=Decimal(discount_usd or '0.00'),
        shipping_cost_usd=Decimal(shipping_cost_usd or '0.00'),
        exchange_rate_used=get_active_exchange_rate(),
        notes=notes.strip(),
        created_by=created_by,
    )

    for entry in items_data:
        product_obj = entry.get('product')
        product_id = product_obj.pk if isinstance(product_obj, Product) else entry.get('product_id')
        qty = int(entry.get('quantity', 0))
        if qty <= 0:
            raise ValidationError('La cantidad debe ser al menos 1.')

        product = Product.objects.select_for_update().get(pk=product_id, is_active=True)
        if product.stock_quantity < qty:
            raise ValidationError(
                f'Stock insuficiente para {product.name} ({product.reference}). '
                f'Disponible: {product.stock_quantity}, solicitado: {qty}.'
            )

        unit_price = (
            Decimal(entry['unit_price_usd'])
            if entry.get('unit_price_usd') is not None
            else product.price_usd
        )

        SaleItem.objects.create(
            sale=sale,
            product=product,
            product_owner=product.owner,
            partner_code=product.partner_code,
            product_name=product.name,
            product_reference=product.reference,
            quantity=qty,
            unit_price_usd=unit_price,
            unit_cost_usd=product.cost_usd,
        )

    sale.refresh_from_db()

    if confirm_immediately:
        sale = confirm_sale_payment(
            sale=sale,
            payments_data=payments_data or [],
            actor=created_by,
        )
    elif channel == Sale.Channel.WEB_WHATSAPP:
        schedule_sale_notifications(sale.pk, NotificationLog.Event.NEW_WEB_ORDER)

    return sale


@transaction.atomic
def confirm_sale_payment(
    *,
    sale: Sale,
    payments_data: list[dict],
    actor=None,
) -> Sale:
    """
    Confirma el pago de una venta/pedido:
    1. Bloquea venta y productos
    2. Descuenta stock y genera Kardex (OUT_SALE)
    3. Registra pagos y crea asientos contables de ingreso (INCOME)
    """
    locked_sale = Sale.objects.select_for_update().get(pk=sale.pk)
    if locked_sale.status != Sale.Status.PENDING:
        raise ValidationError(
            f'Solo se pueden confirmar ventas pendientes (estado actual: {locked_sale.get_status_display()}).'
        )

    items = list(locked_sale.items.select_related('product'))
    if not items:
        raise ValidationError('La venta no tiene ítems.')

    for item in items:
        product = Product.objects.select_for_update().get(pk=item.product_id)
        if product.stock_quantity < item.quantity:
            raise ValidationError(
                f'Stock insuficiente al confirmar {product.reference}. '
                f'Disponible: {product.stock_quantity}, requerido: {item.quantity}.'
            )
        prev_stock = product.stock_quantity
        new_stock = prev_stock - item.quantity
        product.stock_quantity = new_stock
        product.save(update_fields=['stock_quantity', 'updated_at'])

        InventoryMovement.objects.create(
            product=product,
            movement_type=InventoryMovement.MovementType.OUT_SALE,
            quantity_delta=-item.quantity,
            previous_stock=prev_stock,
            new_stock=new_stock,
            unit_cost_usd=item.unit_cost_usd,
            reference_doc=locked_sale.order_number,
            notes=f'Venta {locked_sale.get_channel_display()} - {locked_sale.customer_name}',
            created_by=actor,
        )

    if not payments_data:
        default_account = FinancialAccount.objects.filter(is_active=True).order_by('id').first()
        if not default_account:
            raise ValidationError(
                'No existe ninguna cuenta financiera activa para registrar el ingreso.'
            )
        rate = get_active_exchange_rate()
        iva_calc = calculate_iva_and_ves(locked_sale.total_usd, rate=rate)
        amount_orig = (
            iva_calc['total_with_iva_usd']
            if default_account.currency == FinancialAccount.Currency.USD
            else iva_calc['total_with_iva_ves']
        )
        payments_data = [
            {
                'financial_account': default_account,
                'method': (
                    SalePayment.PaymentMethod.EFECTIVO_USD
                    if default_account.currency == FinancialAccount.Currency.USD
                    else SalePayment.PaymentMethod.PAGO_MOVIL
                ),
                'amount_original': amount_orig,
                'exchange_rate': rate,
            }
        ]

    income_cat = get_or_create_system_category(
        '4.1.01', 'Ingresos por Ventas de Repuestos', AccountCategory.CategoryType.INCOME
    )
    igtf_cat = get_or_create_system_category(
        IGTF_COLLECTED_CATEGORY_CODE,
        'IGTF 3% Cobrado / Por Pagar (SENIAT)',
        AccountCategory.CategoryType.INCOME,
    )

    total_paid_usd = Decimal('0.00')
    total_igtf_usd = Decimal('0.00')
    for pay in payments_data:
        acc_obj = pay.get('financial_account')
        acc_id = acc_obj.pk if isinstance(acc_obj, FinancialAccount) else pay.get('financial_account_id')
        account = FinancialAccount.objects.select_for_update().get(pk=acc_id, is_active=True)
        amount_orig = Decimal(pay['amount_original']).quantize(Decimal('0.01'))
        rate = Decimal(pay.get('exchange_rate') or get_active_exchange_rate())
        amount_usd, applied_rate = compute_usd_equivalent(account.currency, amount_orig, rate)
        total_paid_usd += amount_usd

        method = pay.get('method') or (
            SalePayment.PaymentMethod.EFECTIVO_USD
            if account.currency == FinancialAccount.Currency.USD
            else SalePayment.PaymentMethod.PAGO_MOVIL
        )
        ref_num = (pay.get('reference_number') or '').strip()

        is_divisa = is_divisa_payment(method=method, currency=account.currency)
        apply_igtf = pay.get('apply_igtf', True)
        igtf_pct = get_igtf_rate_percent() if (is_divisa and apply_igtf) else Decimal('0.00')
        igtf_orig = calculate_igtf_amount(amount_orig, is_divisa=(is_divisa and apply_igtf), igtf_percent=igtf_pct)
        igtf_usd = calculate_igtf_amount(amount_usd, is_divisa=(is_divisa and apply_igtf), igtf_percent=igtf_pct)
        total_igtf_usd += igtf_usd

        SalePayment.objects.create(
            sale=locked_sale,
            financial_account=account,
            method=method,
            currency=account.currency,
            amount_original=amount_orig,
            exchange_rate=applied_rate,
            amount_usd=amount_usd,
            igtf_percent=igtf_pct,
            igtf_amount_original=igtf_orig,
            igtf_amount_usd=igtf_usd,
            reference_number=ref_num,
            recorded_by=actor,
        )

        # Si el método es crédito, no entra dinero a caja todavía
        if method != SalePayment.PaymentMethod.CREDITO:
            create_ledger_entry(
                entry_type=LedgerEntry.EntryType.INCOME,
                category=income_cat,
                financial_account=account,
                amount_original=amount_orig,
                exchange_rate=applied_rate,
                description=f'Cobro venta {locked_sale.order_number} ({method})',
                source_module=LedgerEntry.SourceModule.SALE,
                source_id=locked_sale.pk,
                reference_code=ref_num or locked_sale.order_number,
                created_by=actor,
            )
            if igtf_orig > 0:
                create_ledger_entry(
                    entry_type=LedgerEntry.EntryType.INCOME,
                    category=igtf_cat,
                    financial_account=account,
                    amount_original=igtf_orig,
                    exchange_rate=applied_rate,
                    description=f'IGTF {igtf_pct}% por pago en divisa {locked_sale.order_number} ({method})',
                    source_module=LedgerEntry.SourceModule.SALE,
                    source_id=locked_sale.pk,
                    reference_code=ref_num or locked_sale.order_number,
                    created_by=actor,
                )

    locked_sale.igtf_usd = total_igtf_usd.quantize(Decimal('0.01'))
    locked_sale.status = Sale.Status.PAID
    locked_sale.confirmed_by = actor
    locked_sale.confirmed_at = timezone.now()
    locked_sale.save(
        update_fields=['igtf_usd', 'status', 'confirmed_by', 'confirmed_at', 'updated_at']
    )
    schedule_sale_notifications(locked_sale.pk, NotificationLog.Event.SALE_CONFIRMED)
    return locked_sale


@transaction.atomic
def cancel_sale(*, sale: Sale, actor=None, reason: str = '') -> Sale:
    """
    Anula una venta; si ya estaba pagada o despachada, devuelve el stock y reversa ingresos.
    """
    locked_sale = Sale.objects.select_for_update().get(pk=sale.pk)
    if locked_sale.status == Sale.Status.CANCELLED:
        raise ValidationError('La venta ya se encuentra anulada.')

    was_deducted = locked_sale.status in {
        Sale.Status.PAID,
        Sale.Status.SHIPPED,
        Sale.Status.DELIVERED,
    }

    if was_deducted:
        for item in locked_sale.items.select_related('product'):
            product = Product.objects.select_for_update().get(pk=item.product_id)
            prev_stock = product.stock_quantity
            new_stock = prev_stock + item.quantity
            product.stock_quantity = new_stock
            product.save(update_fields=['stock_quantity', 'updated_at'])

            InventoryMovement.objects.create(
                product=product,
                movement_type=InventoryMovement.MovementType.IN_RETURN,
                quantity_delta=item.quantity,
                previous_stock=prev_stock,
                new_stock=new_stock,
                unit_cost_usd=item.unit_cost_usd,
                reference_doc=locked_sale.order_number,
                notes=f'Anulación venta {locked_sale.order_number}: {reason}'.strip(': '),
                created_by=actor,
            )

        reversal_cat = get_or_create_system_category(
            '5.9.01', 'Reversos y Devoluciones de Ventas', AccountCategory.CategoryType.EXPENSE
        )
        igtf_cat = get_or_create_system_category(
            IGTF_COLLECTED_CATEGORY_CODE,
            'IGTF 3% Cobrado / Por Pagar (SENIAT)',
            AccountCategory.CategoryType.INCOME,
        )
        for payment in locked_sale.payments.select_related('financial_account'):
            if payment.method == SalePayment.PaymentMethod.CREDITO:
                continue
            create_ledger_entry(
                entry_type=LedgerEntry.EntryType.EXPENSE,
                category=reversal_cat,
                financial_account=payment.financial_account,
                amount_original=payment.amount_original,
                exchange_rate=payment.exchange_rate,
                description=f'Reverso por anulación de venta {locked_sale.order_number}',
                source_module=LedgerEntry.SourceModule.REVERSAL,
                source_id=locked_sale.pk,
                reference_code=locked_sale.order_number,
                created_by=actor,
            )
            if payment.igtf_amount_original > 0:
                create_ledger_entry(
                    entry_type=LedgerEntry.EntryType.EXPENSE,
                    category=igtf_cat,
                    financial_account=payment.financial_account,
                    amount_original=payment.igtf_amount_original,
                    exchange_rate=payment.exchange_rate,
                    description=f'Reverso IGTF {payment.igtf_percent}% por anulación de venta {locked_sale.order_number}',
                    source_module=LedgerEntry.SourceModule.REVERSAL,
                    source_id=locked_sale.pk,
                    reference_code=locked_sale.order_number,
                    created_by=actor,
                )

    locked_sale.status = Sale.Status.CANCELLED
    if reason:
        locked_sale.notes = f'{locked_sale.notes}\n[ANULADA]: {reason}'.strip()
    locked_sale.save(update_fields=['status', 'notes', 'updated_at'])
    return locked_sale
