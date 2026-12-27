from decimal import Decimal
import io
from unittest.mock import patch
from openpyxl import load_workbook
from rest_framework import status
from rest_framework.test import APITestCase

from accounting.models import AccountCategory, AccountingConfig, ExchangeRate, FinancialAccount, LedgerEntry
from accounts.models import User
from inventory.models import Brand, Category, Product
from sales.models import Sale, SalePayment
from sales.services import create_sale


class BcvRateIvaAndFinancialStatementTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='owner_acc',
            email='owner_acc@test.com',
            password='Password123!',
            role=User.Role.OWNER,
        )
        self.brand = Brand.objects.create(name='Kia')
        self.category = Category.objects.create(name='Frenos')
        self.product = Product.objects.create(
            owner=self.owner,
            name='Disco Ventilado',
            subtitle='Kia Cerato',
            brand=self.brand,
            category=self.category,
            cost_usd=Decimal('60.00'),
            price_usd=Decimal('100.00'),
            stock_quantity=5,
        )
        self.usd_account = FinancialAccount.objects.create(
            name='Caja USD',
            account_type=FinancialAccount.AccountType.CASH_USD,
            currency=FinancialAccount.Currency.USD,
        )
        AccountCategory.objects.create(
            code='4.1.01',
            name='Ventas',
            category_type=AccountCategory.CategoryType.INCOME,
        )
        ExchangeRate.objects.create(rate_ves_per_usd=Decimal('50.0000'), is_active=True)
        create_sale(
            items_data=[{'product': self.product, 'quantity': 1}],
            customer_name='Cliente BCV',
            created_by=self.owner,
            confirm_immediately=True,
            payments_data=[
                {
                    'financial_account': self.usd_account,
                    'method': SalePayment.PaymentMethod.EFECTIVO_USD,
                    'amount_original': Decimal('100.00'),
                }
            ],
        )

    def test_manual_and_auto_bcv_rate_updates_store_and_financial_statement(self):
        # Tasa manual a 62.5000 Bs/USD
        self.client.force_authenticate(user=self.owner)
        manual_resp = self.client.post(
            '/api/accounting/exchange-rates/',
            {'rate_ves_per_usd': '62.5000', 'source': ExchangeRate.Source.MANUAL, 'is_active': True},
            format='json',
        )
        self.assertEqual(manual_resp.status_code, status.HTTP_201_CREATED)

        pub_rate = self.client.get('/api/store/rate/')
        self.assertEqual(pub_rate.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_rate.data['exchange_rate_ves_per_usd'], '62.5000')
        self.assertEqual(pub_rate.data['iva_rate_percent'], '16.00')

        # Resumen financiero refleja base $100, IVA 16% ($16), Total c/ IVA ($116) + IGTF 3% ($3 divisa) y Bs a 62.5000
        summary = self.client.get('/api/accounting/summary/')
        self.assertEqual(summary.status_code, status.HTTP_200_OK)
        self.assertEqual(summary.data['igtf_rate_percent'], '3.00')
        self.assertEqual(summary.data['sales_revenue_usd'], '100.00')
        self.assertEqual(summary.data['sales_iva_16_usd'], '16.00')
        self.assertEqual(summary.data['sales_total_with_iva_usd'], '116.00')
        self.assertEqual(summary.data['sales_total_with_iva_ves'], '7250.00')
        self.assertEqual(summary.data['sales_igtf_3_usd'], '3.00')
        self.assertEqual(summary.data['sales_total_with_iva_and_igtf_usd'], '119.00')
        self.assertEqual(summary.data['total_treasury_usd_equivalent'], '103.00')
        self.assertEqual(summary.data['total_treasury_ves_equivalent'], '6437.50')

        # Sincronización automática BCV simulada a 64.0000 Bs/USD
        with patch('accounting.bcv.fetch_live_bcv_rate', return_value=(Decimal('64.0000'), 'Mock BCV')):
            sync_resp = self.client.post('/api/accounting/exchange-rates/sync-bcv/', {}, format='json')
            self.assertEqual(sync_resp.status_code, status.HTTP_201_CREATED)
            self.assertEqual(sync_resp.data['rate']['rate_ves_per_usd'], '64.0000')

            cfg_resp = self.client.patch(
                '/api/accounting/exchange-rates/config/',
                {'auto_sync_bcv': True},
                format='json',
            )
            self.assertEqual(cfg_resp.status_code, status.HTTP_200_OK)
            self.assertTrue(AccountingConfig.get_solo().auto_sync_bcv)

        # Estado Financiero Imprimible y PDF
        print_resp = self.client.get('/api/accounting/financial-statement/print/')
        self.assertEqual(print_resp.status_code, status.HTTP_200_OK)
        html = print_resp.content.decode('utf-8')
        self.assertIn('64.0000', html)
        self.assertIn('$116.00', html)
        self.assertIn('$3.00', html)
        self.assertIn('$119.00', html)
        self.assertIn('7424.00', html)

        pdf_resp = self.client.get('/api/accounting/financial-statement/pdf/')
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))

        # Producto creado sin imagen no recibe imagen por defecto
        self.assertEqual(self.product.resolved_image, '')

    def test_bcv_street_gap_percent_calculates_storefront_ref_bcv_and_checkout(self):
        # Owner fija manualmente 25% de brecha entre pago divisa y BCV
        self.client.force_authenticate(user=self.owner)
        cfg_resp = self.client.patch(
            '/api/accounting/exchange-rates/config/',
            {'bcv_gap_percent': '25.00'},
            format='json',
        )
        self.assertEqual(cfg_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cfg_resp.data['bcv_gap_percent'], '25.00')

        # API pública expone la brecha y muestra precio REF BCV ($100 pago divisa + 25% = $125)
        pub_rate = self.client.get('/api/store/rate/')
        self.assertEqual(pub_rate.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_rate.data['bcv_gap_percent'], '25.00')

        pub_list = self.client.get('/api/store/products/')
        self.assertEqual(pub_list.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_list.data['results'][0]['priceUsd'], 125.0)

        pub_detail = self.client.get(f'/api/store/products/{self.product.reference}/')
        self.assertEqual(pub_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_detail.data['priceUsd'], 125.0)

        # En el inventario interno y Excel se conserva el precio base en USD (Pago Divisa)
        inv_resp = self.client.get('/api/inventory/products/')
        self.assertEqual(inv_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(inv_resp.data['results'][0]['price_usd'], '100.00')

        tpl_resp = self.client.get('/api/inventory/products/excel-template/?with_data=true')
        self.assertEqual(tpl_resp.status_code, status.HTTP_200_OK)
        wb = load_workbook(io.BytesIO(tpl_resp.content))
        self.assertAlmostEqual(float(wb['Resumen BCV e IVA']['B6'].value), 0.25, places=4)
        ws = wb['Inventario']
        headers = [cell.value for cell in ws[4]]
        self.assertEqual(
            float(ws.cell(row=5, column=headers.index('* Precio Base en USD') + 1).value),
            100.00,
        )

        # Pedido web toma como unit_price_usd el precio $ REF BCV ($125.00)
        self.client.force_authenticate(user=None)
        checkout_resp = self.client.post(
            '/api/store/checkout/',
            {
                'customer_name': 'Cliente Brecha C.A.',
                'customer_cedula_rif': 'J-99887766-1',
                'customer_phone': '+584120001122',
                'shipping_carrier': 'MRW',
                'shipping_agency_number': '1040',
                'shipping_address': 'Valencia',
                'items': [{'reference': self.product.reference, 'quantity': 1}],
            },
            format='json',
        )
        self.assertEqual(checkout_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(checkout_resp.data['total_usd'], '125.00')
        self.assertEqual(checkout_resp.data['iva_usd'], '20.00')
        self.assertEqual(checkout_resp.data['total_with_iva_usd'], '145.00')
        self.assertEqual(checkout_resp.data['divisa_total_with_iva_usd'], '116.00')
        self.assertEqual(checkout_resp.data['divisa_igtf_usd'], '3.48')
        self.assertEqual(checkout_resp.data['divisa_total_with_igtf_usd'], '119.48')
        self.assertIn('Pago Divisa (USD): $100.00 + IVA (16.00%) $16.00 + IGTF (3%) $3.48 = *$119.48 USD*', checkout_resp.data['whatsapp_message'])
        created_sale = Sale.objects.get(order_number=checkout_resp.data['order_number'])
        self.assertEqual(created_sale.items.first().unit_price_usd, Decimal('125.00'))

        # API de órdenes de venta devuelve montos con IVA incluido para reportar el cobro
        self.client.force_authenticate(user=self.owner)
        order_detail = self.client.get(f'/api/sales/orders/{created_sale.id}/')
        self.assertEqual(order_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(order_detail.data['iva_usd'], '20.00')
        self.assertEqual(order_detail.data['total_with_iva_usd'], '145.00')
        self.assertEqual(order_detail.data['divisa_total_with_iva_usd'], '116.00')

        # Confirmación de pago automática (sin payments explícitos) usa monto con IVA incluido ($145.00)
        confirm_default = self.client.post(
            f'/api/sales/orders/{created_sale.id}/confirm-payment/',
            {},
            format='json',
        )
        self.assertEqual(confirm_default.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(confirm_default.data['payments'][0]['amount_original']), Decimal('145.00'))

    def test_igtf_3_percent_on_divisa_payments_expenses_and_bs_exemption(self):
        self.client.force_authenticate(user=self.owner)
        ves_acc = FinancialAccount.objects.create(
            name='Banco Nacional Bs',
            account_type=FinancialAccount.AccountType.BANK_VES,
            currency=FinancialAccount.Currency.VES,
        )
        exp_cat = AccountCategory.objects.create(
            code='5.3.01',
            name='Gastos Operativos',
            category_type=AccountCategory.CategoryType.EXPENSE,
        )

        # Venta pagada en Bolívares queda exenta de IGTF (0%)
        bs_sale = create_sale(
            items_data=[{'product': self.product, 'quantity': 1}],
            customer_name='Cliente Pago Móvil',
            created_by=self.owner,
            confirm_immediately=True,
            payments_data=[
                {
                    'financial_account': ves_acc,
                    'method': SalePayment.PaymentMethod.PAGO_MOVIL,
                    'amount_original': Decimal('5000.00'),
                    'exchange_rate': Decimal('50.0000'),
                }
            ],
        )
        self.assertEqual(bs_sale.igtf_usd, Decimal('0.00'))

        # Egreso contable manual desde cuenta USD con apply_igtf=True carga +3% ($1.50) a 5.2.05
        ledger_resp = self.client.post(
            '/api/accounting/ledger/',
            {
                'entry_type': LedgerEntry.EntryType.EXPENSE,
                'category_id': exp_cat.id,
                'financial_account_id': self.usd_account.id,
                'amount_original': '50.00',
                'description': 'Pago servicio en divisa',
                'apply_igtf': True,
            },
            format='json',
        )
        self.assertEqual(ledger_resp.status_code, status.HTTP_201_CREATED)

        # Caja USD tenía 103.00 (100 venta + 3 IGTF) - 50.00 gasto - 1.50 IGTF = 51.50
        self.usd_account.refresh_from_db()
        self.assertEqual(self.usd_account.current_balance, Decimal('51.50'))

        summary = self.client.get('/api/accounting/summary/')
        self.assertEqual(summary.status_code, status.HTTP_200_OK)
        self.assertEqual(summary.data['sales_igtf_3_usd'], '3.00')
        self.assertEqual(summary.data['igtf_paid_expense_usd'], '1.50')
        self.assertEqual(summary.data['total_income_usd'], '200.00')
