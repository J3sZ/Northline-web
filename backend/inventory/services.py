from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounting.models import AccountCategory, FinancialAccount, LedgerEntry
from accounting.services import (
    IGTF_EXPENSE_CATEGORY_CODE,
    calculate_igtf_amount,
    create_ledger_entry,
    get_igtf_rate_percent,
    get_or_create_system_category,
)
from .models import InventoryMovement, Product, Purchase


@transaction.atomic
def adjust_product_stock(
    *,
    product: Product,
    quantity_delta: int,
    movement_type: str,
    reference_doc: str = '',
    notes: str = '',
    actor=None,
) -> InventoryMovement:
    if quantity_delta == 0:
        raise ValidationError('El ajuste de inventario no puede ser cero.')

    locked_product = Product.objects.select_for_update().get(pk=product.pk)
    previous_stock = locked_product.stock_quantity
    new_stock = previous_stock + quantity_delta

    if new_stock < 0:
        raise ValidationError(
            f'Stock insuficiente para {locked_product.reference}. Disponible: {previous_stock}.'
        )

    locked_product.stock_quantity = new_stock
    locked_product.save(update_fields=['stock_quantity', 'updated_at'])

    return InventoryMovement.objects.create(
        product=locked_product,
        movement_type=movement_type,
        quantity_delta=quantity_delta,
        previous_stock=previous_stock,
        new_stock=new_stock,
        unit_cost_usd=locked_product.cost_usd,
        reference_doc=reference_doc,
        notes=notes,
        created_by=actor,
    )


@transaction.atomic
def receive_purchase(
    *,
    purchase: Purchase,
    actor=None,
    financial_account: FinancialAccount | None = None,
    exchange_rate: Decimal | None = None,
    apply_igtf: bool = False,
) -> Purchase:
    """
    Confirma la recepción de una compra: incrementa el stock, actualiza costo unitario,
    registra Kardex y opcionalmente descuenta el egreso en Contabilidad si fue pagada.
    """
    locked_purchase = Purchase.objects.select_for_update().get(pk=purchase.pk)
    if locked_purchase.status == Purchase.Status.RECEIVED:
        raise ValidationError('Esta compra ya fue recibida en almacén.')
    if locked_purchase.status == Purchase.Status.CANCELLED:
        raise ValidationError('No se puede recibir una compra anulada.')

    items = list(locked_purchase.items.select_related('product'))
    if not items:
        raise ValidationError('La compra no contiene ítems.')

    for item in items:
        product = Product.objects.select_for_update().get(pk=item.product_id)
        prev_stock = product.stock_quantity
        new_stock = prev_stock + item.quantity

        # Costo promedio ponderado simple cuando había stock previo
        if prev_stock > 0 and product.cost_usd > 0:
            total_prev_val = product.cost_usd * prev_stock
            total_in_val = item.unit_cost_usd * item.quantity
            product.cost_usd = ((total_prev_val + total_in_val) / new_stock).quantize(
                Decimal('0.01')
            )
        else:
            product.cost_usd = item.unit_cost_usd

        product.stock_quantity = new_stock
        product.save(update_fields=['stock_quantity', 'cost_usd', 'updated_at'])

        InventoryMovement.objects.create(
            product=product,
            movement_type=InventoryMovement.MovementType.IN_PURCHASE,
            quantity_delta=item.quantity,
            previous_stock=prev_stock,
            new_stock=new_stock,
            unit_cost_usd=item.unit_cost_usd,
            reference_doc=locked_purchase.purchase_number,
            notes=f'Compra a {locked_purchase.supplier.name}',
            created_by=actor,
        )

    locked_purchase.recalculate_total()
    locked_purchase.status = Purchase.Status.RECEIVED
    locked_purchase.received_at = timezone.now()

    if financial_account is not None:
        expense_cat = get_or_create_system_category(
            '5.1.01', 'Compra de Mercancía / Repuestos', AccountCategory.CategoryType.EXPENSE
        )
        rate_applied = exchange_rate or Decimal('1.0000')
        if financial_account.currency == FinancialAccount.Currency.USD:
            amount_orig = locked_purchase.total_usd
        else:
            from accounting.services import get_active_exchange_rate
            rate_applied = exchange_rate or get_active_exchange_rate()
            amount_orig = (locked_purchase.total_usd * rate_applied).quantize(Decimal('0.01'))

        create_ledger_entry(
            entry_type=LedgerEntry.EntryType.EXPENSE,
            category=expense_cat,
            financial_account=financial_account,
            amount_original=amount_orig,
            exchange_rate=rate_applied,
            description=f'Pago compra {locked_purchase.purchase_number} ({locked_purchase.supplier.name})',
            source_module=LedgerEntry.SourceModule.PURCHASE,
            source_id=locked_purchase.pk,
            reference_code=locked_purchase.purchase_number,
            created_by=actor,
        )
        if apply_igtf and financial_account.currency == FinancialAccount.Currency.USD:
            igtf_pct = get_igtf_rate_percent()
            igtf_amt = calculate_igtf_amount(amount_orig, is_divisa=True, igtf_percent=igtf_pct)
            if igtf_amt > 0:
                igtf_exp_cat = get_or_create_system_category(
                    IGTF_EXPENSE_CATEGORY_CODE,
                    'IGTF 3% Pagado en Divisas (Gasto Fiscal)',
                    AccountCategory.CategoryType.EXPENSE,
                )
                create_ledger_entry(
                    entry_type=LedgerEntry.EntryType.EXPENSE,
                    category=igtf_exp_cat,
                    financial_account=financial_account,
                    amount_original=igtf_amt,
                    exchange_rate=rate_applied,
                    description=f'IGTF {igtf_pct}% pago en divisa compra {locked_purchase.purchase_number}',
                    source_module=LedgerEntry.SourceModule.PURCHASE,
                    source_id=locked_purchase.pk,
                    reference_code=locked_purchase.purchase_number,
                    created_by=actor,
                )
        locked_purchase.is_paid = True

    locked_purchase.save(update_fields=['status', 'received_at', 'is_paid', 'total_usd'])
    return locked_purchase
