from django.core.management.base import BaseCommand
from django.core.exceptions import ValidationError

from accounting.bcv import sync_bcv_exchange_rate


class Command(BaseCommand):
    help = 'Sincroniza automáticamente la tasa oficial USD del BCV y la activa en Northline.'

    def handle(self, *args, **options):
        try:
            rate = sync_bcv_exchange_rate()
        except ValidationError as exc:
            self.stderr.write(self.style.ERROR(exc.messages[0]))
            raise SystemExit(1)
        self.stdout.write(
            self.style.SUCCESS(
                f'Tasa BCV sincronizada: 1 USD = {rate.rate_ves_per_usd} Bs ({rate.notes})'
            )
        )
