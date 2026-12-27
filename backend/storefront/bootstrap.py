from decimal import Decimal

from accounting.models import AccountCategory, ExchangeRate, FinancialAccount
from inventory.models import Brand, Category


DEFAULT_BRANDS = [
    ('Kia', 'Línea Asiática', 'Motores, frenos y suspensión', 'Rio · Cerato · Sportage · Picanto', Brand.Status.ACTIVE, 1),
    ('Hyundai', 'Línea Asiática', 'Repuestos OEM y reemplazo', 'Accent · Elantra · Tucson · Santa Fe', Brand.Status.ACTIVE, 2),
    ('Dodge', 'Grupo Chrysler', 'Motor, enfriamiento y tren delantero', 'Caliber · Journey · Charger · RAM', Brand.Status.ACTIVE, 3),
    ('Jeep', 'Grupo Chrysler', '4x4, amortiguación y chasis', 'Grand Cherokee · Wrangler · Compass', Brand.Status.ACTIVE, 4),
    ('Chrysler', 'Grupo Chrysler', 'Componentes Mopar y compatibles', 'Chrysler 300 · 200 · Town & Country', Brand.Status.ACTIVE, 5),
    ('General Motors', 'Expansión 2027', 'Próxima incorporación Chevrolet / GM', 'Aveo · Optra · Silverado · Tahoe', Brand.Status.COMING_SOON, 10),
    ('Ford', 'Expansión 2027', 'Próxima incorporación línea Ford', 'Fiesta · EcoSport · Explorer · F-150', Brand.Status.COMING_SOON, 11),
    ('Mitsubishi', 'Expansión 2027', 'Próxima incorporación línea Mitsubishi', 'Lancer · Montero · Signo · L200', Brand.Status.COMING_SOON, 12),
]

DEFAULT_CATEGORIES = [
    ('Frenos', 'Sistema de Frenos', 'Pastillas cerámicas, discos ventilados y componentes hidráulicos.', 'Kits delanteros y traseros', '/images/cat-brakes.jpg', 1),
    ('Motor y Filtros', 'Motor y Filtros', 'Filtros de aceite y aire, kits de distribución y bombas de agua.', 'Mantenimiento preventivo', '/images/cat-engine.jpg', 2),
    ('Suspensión y Dirección', 'Suspensión y Dirección', 'Amortiguadores presurizados, mesetas y terminales.', 'Estabilidad y confort 4x2 / 4x4', '/images/cat-suspension.jpg', 3),
]

DEFAULT_ACCOUNTS = [
    ('Caja Principal USD', FinancialAccount.AccountType.CASH_USD, FinancialAccount.Currency.USD),
    ('Zelle Northline USD', FinancialAccount.AccountType.ZELLE, FinancialAccount.Currency.USD),
    ('Banco Nacional / Pago Móvil (Bs)', FinancialAccount.AccountType.BANK_VES, FinancialAccount.Currency.VES),
    ('Binance USDT', FinancialAccount.AccountType.BINANCE, FinancialAccount.Currency.USD),
]

DEFAULT_ACCOUNT_CATEGORIES = [
    ('4.1.01', 'Ingresos por Ventas de Repuestos', AccountCategory.CategoryType.INCOME),
    ('2.1.02', 'IGTF 3% Cobrado / Por Pagar (SENIAT)', AccountCategory.CategoryType.INCOME),
    ('5.1.01', 'Compra de Mercancía / Repuestos', AccountCategory.CategoryType.EXPENSE),
    ('5.2.01', 'Fletes y Envíos Nacionales', AccountCategory.CategoryType.EXPENSE),
    ('5.2.05', 'IGTF 3% Pagado en Divisas (Gasto Fiscal)', AccountCategory.CategoryType.EXPENSE),
    ('5.3.01', 'Gastos Operativos y Servicios', AccountCategory.CategoryType.EXPENSE),
    ('3.1.01', 'Aportes de Capital de Socios', AccountCategory.CategoryType.EQUITY),
    ('3.2.01', 'Retiros y Distribución de Utilidades', AccountCategory.CategoryType.EQUITY),
    ('1.9.01', 'Transferencias entre Cajas / Cambio Divisa', AccountCategory.CategoryType.TRANSFER),
]


def ensure_base_structure(*, only_when_empty: bool = False) -> None:
    """
    Inicializa marcas, categorías, plan de cuentas, tasa y cajas en $0.00
    sin crear usuarios ni repuestos de demostración.
    """
    if not only_when_empty or not Brand.objects.exists():
        for name, group_name, tagline, models_summary, b_status, order in DEFAULT_BRANDS:
            Brand.objects.get_or_create(
                name=name,
                defaults={
                    'group_name': group_name,
                    'tagline': tagline,
                    'models_summary': models_summary,
                    'status': b_status,
                    'display_order': order,
                },
            )

    if not only_when_empty or not Category.objects.exists():
        for name, title, desc, label, img_url, order in DEFAULT_CATEGORIES:
            Category.objects.get_or_create(
                name=name,
                defaults={
                    'title': title,
                    'description': desc,
                    'count_label': label,
                    'image_url': img_url,
                    'display_order': order,
                },
            )

    if not ExchangeRate.objects.exists():
        ExchangeRate.objects.create(
            rate_ves_per_usd=Decimal('55.0000'),
            source=ExchangeRate.Source.BCV,
            is_active=True,
            notes='Tasa inicial',
        )

    if not only_when_empty or not FinancialAccount.objects.exists():
        for acc_name, acc_type, currency in DEFAULT_ACCOUNTS:
            FinancialAccount.objects.get_or_create(
                name=acc_name,
                defaults={
                    'account_type': acc_type,
                    'currency': currency,
                    'initial_balance': Decimal('0.00'),
                    'current_balance': Decimal('0.00'),
                },
            )

    for code, cname, ctype in DEFAULT_ACCOUNT_CATEGORIES:
        AccountCategory.objects.get_or_create(
            code=code, defaults={'name': cname, 'category_type': ctype}
        )
