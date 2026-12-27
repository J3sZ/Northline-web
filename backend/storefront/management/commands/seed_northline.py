from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction

from accounting.models import AccountCategory, ExchangeRate, FinancialAccount, LedgerEntry
from accounting.services import create_ledger_entry
from accounts.models import User
from inventory.models import Brand, Category, InventoryMovement, Product, Supplier
from sales.models import Sale, SalePayment
from sales.services import create_sale


class Command(BaseCommand):
    help = 'Inicializa datos de prueba de Northline Auto Parts (roles, catálogo, inventario, cajas y contabilidad).'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write('Sembrando datos iniciales de Northline Auto Parts...')

        # 1. Usuarios por cada rol requerido
        users_spec = [
            {
                'username': 'dev_northline',
                'email': 'dev@northlineautoparts.com',
                'first_name': 'Dev',
                'last_name': 'Northline',
                'role': User.Role.DEV,
                'phone_whatsapp': '+584120000001',
                'equity_percentage': Decimal('0.00'),
            },
            {
                'username': 'owner_northline',
                'email': 'owner@northlineautoparts.com',
                'first_name': 'Director',
                'last_name': 'Owner',
                'role': User.Role.OWNER,
                'phone_whatsapp': '+584120000002',
                'equity_percentage': Decimal('60.00'),
            },
            {
                'username': 'admin_northline',
                'email': 'admin@northlineautoparts.com',
                'first_name': 'Laura',
                'last_name': 'Administración',
                'role': User.Role.ADMINISTRADOR,
                'phone_whatsapp': '+584120000003',
                'equity_percentage': Decimal('0.00'),
            },
            {
                'username': 'socio_northline',
                'email': 'socio@northlineautoparts.com',
                'first_name': 'Andrés',
                'last_name': 'Socio',
                'role': User.Role.SOCIO,
                'partner_code': 'S01',
                'phone_whatsapp': '+584120000004',
                'equity_percentage': Decimal('40.00'),
            },
            {
                'username': 'cajero_northline',
                'email': 'cajero@northlineautoparts.com',
                'first_name': 'Miguel',
                'last_name': 'Caja',
                'role': User.Role.CAJERO,
                'phone_whatsapp': '+584120000005',
                'equity_percentage': Decimal('0.00'),
            },
            {
                'username': 'cliente_demo',
                'email': 'cliente@northlineautoparts.com',
                'first_name': 'Carlos',
                'last_name': 'Mendoza',
                'role': User.Role.CLIENTE,
                'phone_whatsapp': '+584120000006',
                'cedula_rif': 'V-19876543',
                'city': 'Caracas',
                'equity_percentage': Decimal('0.00'),
            },
        ]

        created_users = {}
        for spec in users_spec:
            user, created = User.objects.get_or_create(
                email=spec['email'],
                defaults={**spec},
            )
            if created:
                user.set_password('Northline2026!')
                user.save()
            elif spec.get('partner_code') and not user.partner_code:
                user.partner_code = spec['partner_code']
                user.save()
            created_users[spec['role']] = user

        # 2. Marcas activas + expansión 2027
        brands_data = [
            ('Kia', 'Línea Asiática', 'Motores, frenos y suspensión', 'Rio · Cerato · Sportage · Picanto', Brand.Status.ACTIVE, 1),
            ('Hyundai', 'Línea Asiática', 'Repuestos OEM y reemplazo', 'Accent · Elantra · Tucson · Santa Fe', Brand.Status.ACTIVE, 2),
            ('Dodge', 'Grupo Chrysler', 'Motor, enfriamiento y tren delantero', 'Caliber · Journey · Charger · RAM', Brand.Status.ACTIVE, 3),
            ('Jeep', 'Grupo Chrysler', '4x4, amortiguación y chasis', 'Grand Cherokee · Wrangler · Compass', Brand.Status.ACTIVE, 4),
            ('Chrysler', 'Grupo Chrysler', 'Componentes Mopar y compatibles', 'Chrysler 300 · 200 · Town & Country', Brand.Status.ACTIVE, 5),
            ('General Motors', 'Expansión 2027', 'Próxima incorporación Chevrolet / GM', 'Aveo · Optra · Silverado · Tahoe', Brand.Status.COMING_SOON, 10),
            ('Ford', 'Expansión 2027', 'Próxima incorporación línea Ford', 'Fiesta · EcoSport · Explorer · F-150', Brand.Status.COMING_SOON, 11),
            ('Mitsubishi', 'Expansión 2027', 'Próxima incorporación línea Mitsubishi', 'Lancer · Montero · Signo · L200', Brand.Status.COMING_SOON, 12),
        ]
        brand_map = {}
        for name, group_name, tagline, models_summary, b_status, order in brands_data:
            obj, _ = Brand.objects.get_or_create(
                name=name,
                defaults={
                    'group_name': group_name,
                    'tagline': tagline,
                    'models_summary': models_summary,
                    'status': b_status,
                    'display_order': order,
                },
            )
            brand_map[name] = obj

        # 3. Categorías destacadas
        categories_data = [
            (
                'Frenos',
                'Sistema de Frenos',
                'Pastillas cerámicas, discos ventilados y componentes hidráulicos de alta disipación térmica.',
                'Kits delanteros y traseros',
                '/images/cat-brakes.jpg',
                1,
            ),
            (
                'Motor y Filtros',
                'Motor y Filtros',
                'Filtros de aceite y aire, kits de distribución y bombas de agua con tolerancias OEM.',
                'Mantenimiento preventivo',
                '/images/cat-engine.jpg',
                2,
            ),
            (
                'Suspensión y Dirección',
                'Suspensión y Dirección',
                'Amortiguadores presurizados, mesetas y terminales diseñados para vías exigentes.',
                'Estabilidad y confort 4x2 / 4x4',
                '/images/cat-suspension.jpg',
                3,
            ),
        ]
        cat_map = {}
        for name, title, desc, label, img_url, order in categories_data:
            obj, _ = Category.objects.get_or_create(
                name=name,
                defaults={
                    'title': title,
                    'description': desc,
                    'count_label': label,
                    'image_url': img_url,
                    'display_order': order,
                },
            )
            cat_map[name] = obj

        # 4. Los 8 productos del catálogo con costos reales, ubicación e inventario inicial
        products_data = [
            ('KIA-58101-CER', '58101-1WA35', 'Pastillas de Freno Cerámicas Delanteras', 'Kia Rio / Cerato / Sportage 2016–2023', 'Kia', 'Frenos', Product.Tier.PREMIUM, Decimal('26.00'), Decimal('48.00'), 18, 'A-01', '/images/prod-brake-pads.jpg', 100),
            ('HYU-51712-D20', '51712-3X000', 'Disco de Freno Ventilado Delantero', 'Hyundai Elantra / Tucson 2015–2022', 'Hyundai', 'Frenos', Product.Tier.ESTANDAR, Decimal('31.00'), Decimal('54.00'), 12, 'A-02', '/images/prod-brake-rotor.jpg', 92),
            ('HYU-26320-3C3', '26320-3C30A', 'Filtro de Aceite Tipo Cartucho', 'Hyundai Santa Fe / Kia Sorento V6', 'Hyundai', 'Motor y Filtros', Product.Tier.ECONOMICA, Decimal('6.50'), Decimal('14.50'), 30, 'B-01', '/images/prod-oil-filter.jpg', 85),
            ('KIA-24312-KT2', '24312-26050', 'Kit Correa de Tiempo y Tensor', 'Kia Picanto / Rio / Accent 1.4L–1.6L', 'Kia', 'Motor y Filtros', Product.Tier.ESTANDAR, Decimal('44.00'), Decimal('78.00'), 10, 'B-03', '/images/prod-timing-kit.jpg', 95),
            ('MOP-51844-W99', '05047138AC', 'Bomba de Agua de Alto Caudal', 'Dodge Journey / Jeep Compass 2.4L', 'Dodge', 'Motor y Filtros', Product.Tier.PREMIUM, Decimal('49.00'), Decimal('86.00'), 8, 'B-05', '/images/prod-water-pump.jpg', 90),
            ('JEE-68224-SHK', '68069671AC', 'Amortiguador Delantero Presurizado', 'Jeep Grand Cherokee / Wrangler 4x4', 'Jeep', 'Suspensión y Dirección', Product.Tier.PREMIUM, Decimal('66.00'), Decimal('112.00'), 10, 'C-01', '/images/prod-shock-absorber.jpg', 98),
            ('DOD-47664-ARM', '05105040AI', 'Meseta Inferior con Rótula', 'Dodge Caliber / Jeep Patriot 2.0L–2.4L', 'Dodge', 'Suspensión y Dirección', Product.Tier.ESTANDAR, Decimal('39.00'), Decimal('69.00'), 9, 'C-02', '/images/prod-control-arm.jpg', 82),
            ('CHR-51837-TIE', '68028831AA', 'Terminal de Dirección Exterior', 'Chrysler 300 / Dodge Charger', 'Chrysler', 'Suspensión y Dirección', Product.Tier.ECONOMICA, Decimal('11.50'), Decimal('24.00'), 16, 'C-04', '/images/prod-tie-rod.jpg', 78),
        ]

        product_map = {}
        dev_user = created_users[User.Role.DEV]
        owner_user = created_users[User.Role.OWNER]
        socio_user = created_users[User.Role.SOCIO]

        for ref, oem, name, sub, b_name, c_name, tier, cost, price, stock, loc, img, rank in products_data:
            prod, created = Product.objects.get_or_create(
                reference=ref,
                defaults={
                    'owner': owner_user,
                    'oem_code': oem,
                    'name': name,
                    'subtitle': sub,
                    'brand': brand_map[b_name],
                    'category': cat_map[c_name],
                    'tier': tier,
                    'cost_usd': cost,
                    'price_usd': price,
                    'stock_quantity': stock,
                    'min_stock_alert': 3,
                    'warehouse_location': loc,
                    'image_url': img,
                    'featured_rank': rank,
                    'is_active': True,
                },
            )
            if not created and prod.owner_id is None:
                prod.owner = owner_user
                prod.save(update_fields=['owner'])
            if created:
                InventoryMovement.objects.create(
                    product=prod,
                    movement_type=InventoryMovement.MovementType.INITIAL,
                    quantity_delta=stock,
                    previous_stock=0,
                    new_stock=stock,
                    unit_cost_usd=cost,
                    reference_doc='CARGA-INICIAL-MVP',
                    notes='Inventario inicial Northline Auto Parts',
                    created_by=dev_user,
                )
            product_map[ref] = prod

        # Productos propios del Socio Andrés (prefijo SKU automático S01-)
        partner_products_data = [
            ('S01-KIA-27301-BOB', '27301-2B010', 'Bobina de Encendido Directa', 'Kia Rio / Hyundai Accent 1.6L', 'Kia', 'Motor y Filtros', Product.Tier.PREMIUM, Decimal('19.00'), Decimal('36.00'), 14, 'SOC-01', '/images/prod-timing-kit.jpg', 88),
            ('S01-JEP-53022-TER', '53022160AA', 'Cuerpo de Termostato Aluminio', 'Jeep Grand Cherokee / Dodge Durango', 'Jeep', 'Motor y Filtros', Product.Tier.ESTANDAR, Decimal('22.00'), Decimal('42.00'), 7, 'SOC-02', '/images/prod-water-pump.jpg', 80),
        ]
        for ref, oem, name, sub, b_name, c_name, tier, cost, price, stock, loc, img, rank in partner_products_data:
            p_prod, p_created = Product.objects.get_or_create(
                reference=ref,
                defaults={
                    'owner': socio_user,
                    'oem_code': oem,
                    'name': name,
                    'subtitle': sub,
                    'brand': brand_map[b_name],
                    'category': cat_map[c_name],
                    'tier': tier,
                    'cost_usd': cost,
                    'price_usd': price,
                    'stock_quantity': stock,
                    'min_stock_alert': 3,
                    'warehouse_location': loc,
                    'image_url': img,
                    'featured_rank': rank,
                    'is_active': True,
                },
            )
            if p_created:
                InventoryMovement.objects.create(
                    product=p_prod,
                    movement_type=InventoryMovement.MovementType.INITIAL,
                    quantity_delta=stock,
                    previous_stock=0,
                    new_stock=stock,
                    unit_cost_usd=cost,
                    reference_doc='CARGA-SOCIO-S01',
                    notes='Inventario inicial Socio S01',
                    created_by=socio_user,
                )
            product_map[ref] = p_prod

        # 5. Proveedor base
        Supplier.objects.get_or_create(
            name='Importadora Automotriz del Norte C.A.',
            defaults={
                'rif_tax_id': 'J-40123456-7',
                'contact_name': 'Roberto Díaz',
                'phone': '+584140000099',
                'city': 'Valencia, Carabobo',
            },
        )

        # 6. Tasa de cambio, Cajas/Bancos y Plan de Cuentas
        if not ExchangeRate.objects.exists():
            ExchangeRate.objects.create(
                rate_ves_per_usd=Decimal('55.0000'),
                source=ExchangeRate.Source.BCV,
                is_active=True,
                notes='Tasa referencial inicial MVP',
                created_by=dev_user,
            )

        accounts_spec = [
            ('Caja Principal USD', FinancialAccount.AccountType.CASH_USD, FinancialAccount.Currency.USD),
            ('Zelle Northline USD', FinancialAccount.AccountType.ZELLE, FinancialAccount.Currency.USD),
            ('Banco Nacional / Pago Móvil (Bs)', FinancialAccount.AccountType.BANK_VES, FinancialAccount.Currency.VES),
            ('Binance USDT', FinancialAccount.AccountType.BINANCE, FinancialAccount.Currency.USD),
        ]
        acc_map = {}
        for acc_name, acc_type, currency in accounts_spec:
            acc, _ = FinancialAccount.objects.get_or_create(
                name=acc_name,
                defaults={
                    'account_type': acc_type,
                    'currency': currency,
                    'initial_balance': Decimal('0.00'),
                    'current_balance': Decimal('0.00'),
                },
            )
            acc_map[acc_name] = acc

        categories_acc = [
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
        acc_cat_map = {}
        for code, cname, ctype in categories_acc:
            cat_obj, _ = AccountCategory.objects.get_or_create(
                code=code, defaults={'name': cname, 'category_type': ctype}
            )
            acc_cat_map[code] = cat_obj

        # 7. Aporte inicial de socio y venta demo confirmada (si no existen asientos aún)
        if not LedgerEntry.objects.exists():
            create_ledger_entry(
                entry_type=LedgerEntry.EntryType.EQUITY_IN,
                category=acc_cat_map['3.1.01'],
                financial_account=acc_map['Caja Principal USD'],
                amount_original=Decimal('1500.00'),
                description='Aporte inicial operativo de capital',
                source_module=LedgerEntry.SourceModule.PARTNER,
                reference_code='APORTE-INI-01',
                partner=created_users[User.Role.SOCIO],
                created_by=created_users[User.Role.OWNER],
            )

        if not Sale.objects.exists():
            create_sale(
                items_data=[
                    {'product': product_map['KIA-58101-CER'], 'quantity': 1},
                    {'product': product_map['HYU-26320-3C3'], 'quantity': 2},
                    {'product': product_map['S01-KIA-27301-BOB'], 'quantity': 1},
                ],
                customer_name='Taller Mecánico Los Chaguaramos',
                channel=Sale.Channel.POS,
                customer_phone='+584121112233',
                customer_cedula_rif='J-30999888-1',
                shipping_carrier=Sale.ShippingCarrier.RETIRO_TIENDA,
                created_by=created_users[User.Role.CAJERO],
                confirm_immediately=True,
                payments_data=[
                    {
                        'financial_account': acc_map['Zelle Northline USD'],
                        'method': SalePayment.PaymentMethod.ZELLE,
                        'amount_original': Decimal('113.00'),
                        'reference_number': 'ZEL-884120',
                    }
                ],
            )

        self.stdout.write(
            self.style.SUCCESS(
                'Seed Northline completado: 6 roles, 5 marcas activas (+3 2027), 8 repuestos, cajas y venta demo.'
            )
        )
