from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from rest_framework.authtoken.models import Token

from accounting.models import FinancialAccount, LedgerEntry
from accounts.models import User
from inventory.models import InventoryMovement, Product, Purchase, PurchaseItem, Supplier
from sales.models import NotificationLog, Sale, SaleItem, SalePayment
from storefront.bootstrap import ensure_base_structure


class Command(BaseCommand):
    help = (
        'Elimina todos los productos, ventas, movimientos, contabilidad y usuarios de prueba, '
        'dejando la estructura base (marcas, categorías, cajas en $0.00 y plan de cuentas) lista desde 0.'
    )

    @transaction.atomic
    def handle(self, *args, **options):
        NotificationLog.objects.all().delete()
        SalePayment.objects.all().delete()
        SaleItem.objects.all().delete()
        Sale.objects.all().delete()

        PurchaseItem.objects.all().delete()
        Purchase.objects.all().delete()
        InventoryMovement.objects.all().delete()
        Product.objects.all().delete()
        Supplier.objects.all().delete()

        LedgerEntry.objects.all().delete()
        FinancialAccount.objects.update(
            initial_balance=Decimal('0.00'),
            current_balance=Decimal('0.00'),
        )

        Token.objects.all().delete()
        User.objects.all().delete()

        ensure_base_structure(only_when_empty=False)

        self.stdout.write(
            self.style.SUCCESS(
                'Base reiniciada desde 0: 0 productos, 0 ventas, 0 asientos, 0 usuarios; marcas, categorías, cajas en $0.00 y plan de cuentas listos.'
            )
        )
