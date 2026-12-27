from django.core.management.base import BaseCommand
from django.db import transaction

from storefront.bootstrap import ensure_base_structure


class Command(BaseCommand):
    help = (
        'Inicializa la estructura base (marcas, categorías, cajas en $0.00 y plan de cuentas) '
        'solo si la base de datos está vacía, sin crear usuarios ni productos demo.'
    )

    @transaction.atomic
    def handle(self, *args, **options):
        ensure_base_structure(only_when_empty=True)
        self.stdout.write(
            self.style.SUCCESS('Estructura base verificada (sin datos de demostración).')
        )
