from decimal import Decimal
from rest_framework import status
from rest_framework.test import APITestCase

from accounting.models import AccountCategory, ExchangeRate, FinancialAccount, LedgerEntry
from accounts.models import User
from inventory.models import Brand, Category, InventoryMovement, Product, Supplier
from sales.models import Sale, SalePayment


class NorthlineEndToEndBusinessFlowTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_flow',
            email='admin_flow@test.com',
            password='Password123!',
            role=User.Role.ADMINISTRADOR,
        )
        self.cajero = User.objects.create_user(
            username='cajero_flow',
            email='cajero_flow@test.com',
            password='Password123!',
            role=User.Role.CAJERO,
        )
        self.cliente = User.objects.create_user(
            username='cliente_flow',
            email='cliente_flow@test.com',
            password='Password123!',
            role=User.Role.CLIENTE,
            phone_whatsapp='+584129998877',
        )

        self.kia = Brand.objects.create(name='Kia', group_name='Línea Asiática')
        self.dodge = Brand.objects.create(name='Dodge', group_name='Grupo Chrysler')
        self.cat_frenos = Category.objects.create(name='Frenos')
        self.cat_motor = Category.objects.create(name='Motor y Filtros')

        self.prod_pads = Product.objects.create(
            reference='KIA-58101-CER',
            name='Pastillas Cerámicas',
            subtitle='Kia Rio',
            brand=self.kia,
            category=self.cat_frenos,
            tier=Product.Tier.PREMIUM,
            cost_usd=Decimal('25.00'),
            price_usd=Decimal('48.00'),
            stock_quantity=10,
        )
        self.prod_pump = Product.objects.create(
            reference='MOP-51844-W99',
            name='Bomba de Agua',
            subtitle='Dodge Journey',
            brand=self.dodge,
            category=self.cat_motor,
            tier=Product.Tier.PREMIUM,
            cost_usd=Decimal('45.00'),
            price_usd=Decimal('86.00'),
            stock_quantity=5,
        )

        ExchangeRate.objects.create(rate_ves_per_usd=Decimal('50.0000'), is_active=True)
        self.usd_account = FinancialAccount.objects.create(
            name='Zelle Northline',
            account_type=FinancialAccount.AccountType.ZELLE,
            currency=FinancialAccount.Currency.USD,
        )
        self.ves_account = FinancialAccount.objects.create(
            name='Banco Pago Móvil Bs',
            account_type=FinancialAccount.AccountType.BANK_VES,
            currency=FinancialAccount.Currency.VES,
        )
        self.supplier = Supplier.objects.create(name='Proveedor Norte C.A.')
        AccountCategory.objects.create(
            code='4.1.01',
            name='Ventas',
            category_type=AccountCategory.CategoryType.INCOME,
        )

    def test_public_storefront_filters_and_hides_cost(self):
        resp = self.client.get('/api/store/products/?marca=Kia&ordering=price_asc')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 1)
        item = resp.data['results'][0]
        self.assertEqual(item['reference'], 'KIA-58101-CER')
        self.assertNotIn('cost_usd', item)

    def test_web_checkout_then_cashier_confirm_and_cancel_reversal(self):
        # 1. Cliente realiza checkout web con formulario completo de envío -> pedido PENDING
        self.client.force_authenticate(user=self.cliente)
        checkout_resp = self.client.post(
            '/api/store/checkout/',
            {
                'customer_name': 'Distribuidora Los Próceres C.A.',
                'customer_cedula_rif': 'J-40123456-7',
                'customer_phone': '0414-555-7788',
                'shipping_carrier': Sale.ShippingCarrier.MRW,
                'shipping_agency_number': '0105',
                'shipping_address': 'Av. Francisco de Miranda, Chacao, Caracas',
                'items': [
                    {'product_id': self.prod_pads.id, 'quantity': 2},
                ],
            },
            format='json',
        )
        self.assertEqual(checkout_resp.status_code, status.HTTP_201_CREATED)
        order_num = checkout_resp.data['order_number']
        status_token = checkout_resp.data['status_token']
        self.assertIn('https://wa.me/', checkout_resp.data['whatsapp_url'])
        self.assertIn(order_num, checkout_resp.data['whatsapp_url'])
        wa_msg = checkout_resp.data['whatsapp_message']
        self.assertIn(order_num, wa_msg)
        self.assertIn('Pastillas Cerámicas', wa_msg)
        self.assertIn('$111.36 REF BCV', wa_msg)
        self.assertIn('Pago Divisa (USD): $96.00 + IVA (16.00%) $15.36 + IGTF (3%) $3.34 = *$114.70 USD*', wa_msg)
        self.assertEqual(checkout_resp.data['divisa_total_with_iva_usd'], '111.36')
        self.assertEqual(checkout_resp.data['divisa_igtf_usd'], '3.34')
        self.assertEqual(checkout_resp.data['divisa_total_with_igtf_usd'], '114.70')
        self.assertIn('Agencia de envío: MRW', wa_msg)
        self.assertIn('N° de Agencia: 0105', wa_msg)

        # Token público firmado reporta estado PENDING para pausar carrito
        st_pending = self.client.get(f'/api/store/order-status/?token={status_token}')
        self.assertEqual(st_pending.status_code, status.HTTP_200_OK)
        self.assertEqual(st_pending.data['status'], Sale.Status.PENDING)
        self.assertEqual(
            self.client.get('/api/store/order-status/?token=invalido').status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Cliente no puede descargar guía PDF administrativa
        sale = Sale.objects.get(order_number=order_num)
        self.assertEqual(
            self.client.get(f'/api/sales/orders/{sale.id}/shipping-guide-pdf/').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.prod_pads.refresh_from_db()
        self.assertEqual(self.prod_pads.stock_quantity, 10)

        # Cliente puede consultar su pedido
        my_orders = self.client.get('/api/store/my-orders/')
        self.assertEqual(my_orders.status_code, status.HTTP_200_OK)
        self.assertEqual(my_orders.data['count'], 1)
        self.assertEqual(my_orders.data['results'][0]['shipping_agency_number'], '0105')

        # 2. Cajero confirma pago mixto ($46 Zelle + 2500 Bs Pago Móvil @ 50 = $50 -> Total $96)
        self.client.force_authenticate(user=self.cajero)
        guide_pdf = self.client.get(f'/api/sales/orders/{sale.id}/shipping-guide-pdf/')
        self.assertEqual(guide_pdf.status_code, status.HTTP_200_OK)
        self.assertEqual(guide_pdf['Content-Type'], 'application/pdf')
        self.assertTrue(guide_pdf.content.startswith(b'%PDF-'))
        confirm_resp = self.client.post(
            f'/api/sales/orders/{sale.id}/confirm-payment/',
            {
                'payments': [
                    {
                        'financial_account_id': self.usd_account.id,
                        'method': SalePayment.PaymentMethod.ZELLE,
                        'amount_original': '46.00',
                    },
                    {
                        'financial_account_id': self.ves_account.id,
                        'method': SalePayment.PaymentMethod.PAGO_MOVIL,
                        'amount_original': '2500.00',
                        'exchange_rate': '50.0000',
                        'reference_number': 'PM-9988',
                    },
                ]
            },
            format='json',
        )
        self.assertEqual(confirm_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(confirm_resp.data['status'], Sale.Status.PAID)
        # Zelle ($46.00 divisa) genera 3% IGTF = $1.38; Pago Móvil (Bs.) exento (0%)
        self.assertEqual(confirm_resp.data['igtf_usd'], '1.38')
        self.assertEqual(confirm_resp.data['total_with_igtf_usd'], '97.38')

        st_paid = self.client.get(f'/api/store/order-status/?token={status_token}')
        self.assertEqual(st_paid.status_code, status.HTTP_200_OK)
        self.assertEqual(st_paid.data['status'], Sale.Status.PAID)

        self.prod_pads.refresh_from_db()
        self.assertEqual(self.prod_pads.stock_quantity, 8)
        self.usd_account.refresh_from_db()
        self.ves_account.refresh_from_db()
        self.assertEqual(self.usd_account.current_balance, Decimal('47.38'))
        self.assertEqual(self.ves_account.current_balance, Decimal('2500.00'))

        # 3. Administrador anula la venta -> stock y saldos bancarios regresan a 0
        self.client.force_authenticate(user=self.admin)
        cancel_resp = self.client.post(
            f'/api/sales/orders/{sale.id}/cancel/',
            {'reason': 'Cliente canceló envío'},
            format='json',
        )
        self.assertEqual(cancel_resp.status_code, status.HTTP_200_OK)
        st_cancelled = self.client.get(f'/api/store/order-status/?token={status_token}')
        self.assertEqual(st_cancelled.status_code, status.HTTP_200_OK)
        self.assertEqual(st_cancelled.data['status'], Sale.Status.CANCELLED)
        self.prod_pads.refresh_from_db()
        self.usd_account.refresh_from_db()
        self.ves_account.refresh_from_db()
        self.assertEqual(self.prod_pads.stock_quantity, 10)
        self.assertEqual(self.usd_account.current_balance, Decimal('0.00'))
        self.assertEqual(self.ves_account.current_balance, Decimal('0.00'))
        self.assertTrue(
            InventoryMovement.objects.filter(
                product=self.prod_pads, movement_type=InventoryMovement.MovementType.IN_RETURN
            ).exists()
        )
        self.assertTrue(
            LedgerEntry.objects.filter(source_module=LedgerEntry.SourceModule.REVERSAL).exists()
        )

    def test_purchase_receive_increments_stock_and_records_expense(self):
        self.client.force_authenticate(user=self.admin)
        create_resp = self.client.post(
            '/api/inventory/purchases/',
            {
                'supplier': self.supplier.id,
                'invoice_number': 'FAC-001',
                'items': [
                    {
                        'product': self.prod_pump.id,
                        'quantity': 5,
                        'unit_cost_usd': '40.00',
                    }
                ],
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        purchase_id = create_resp.data['id']

        rec_resp = self.client.post(
            f'/api/inventory/purchases/{purchase_id}/receive/',
            {'financial_account_id': self.usd_account.id},
            format='json',
        )
        self.assertEqual(rec_resp.status_code, status.HTTP_200_OK)
        self.prod_pump.refresh_from_db()
        self.usd_account.refresh_from_db()
        self.assertEqual(self.prod_pump.stock_quantity, 10)
        # Costo promedio ponderado: (5*45 + 5*40) / 10 = 42.50
        self.assertEqual(self.prod_pump.cost_usd, Decimal('42.50'))
        self.assertEqual(self.usd_account.current_balance, Decimal('-200.00'))

    def test_checkout_rejects_quantity_exceeding_stock(self):
        resp = self.client.post(
            '/api/store/checkout/',
            {
                'customer_name': 'Prueba Stock',
                'items': [{'product_id': self.prod_pump.id, 'quantity': 99}],
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
