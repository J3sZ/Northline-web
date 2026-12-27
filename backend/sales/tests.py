import io
import json
from decimal import Decimal
from unittest.mock import MagicMock, patch
from django.core import mail
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from accounting.models import AccountCategory, ExchangeRate, FinancialAccount
from accounts.models import User
from inventory.models import Brand, Category, Product
from sales.models import NotificationLog, Sale, SalePayment
from sales.notifications import normalize_whatsapp_number
from sales.services import confirm_sale_payment, create_sale


class SalesNotificationBotTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_bot',
            email='admin_bot@test.com',
            password='Password123!',
            role=User.Role.ADMINISTRADOR,
        )
        self.socio1 = User.objects.create_user(
            username='socio1_bot',
            email='socio1_bot@test.com',
            password='Password123!',
            role=User.Role.SOCIO,
            partner_code='S01',
            phone_whatsapp='+58 412-111-0001',
        )
        self.socio2 = User.objects.create_user(
            username='socio2_bot',
            email='socio2_bot@test.com',
            password='Password123!',
            role=User.Role.SOCIO,
            partner_code='S02',
            phone_whatsapp='+58 414-222-0002',
        )

        self.brand = Brand.objects.create(name='Kia', group_name='Línea Asiática')
        self.category = Category.objects.create(name='Frenos')
        self.p1 = Product.objects.create(
            owner=self.socio1,
            reference='PAD-01',
            name='Pastillas Socio 1',
            subtitle='Kia Rio',
            brand=self.brand,
            category=self.category,
            cost_usd=Decimal('20.00'),
            price_usd=Decimal('45.00'),
            stock_quantity=10,
        )
        self.p2 = Product.objects.create(
            owner=self.socio2,
            reference='ROT-02',
            name='Disco Socio 2',
            subtitle='Kia Cerato',
            brand=self.brand,
            category=self.category,
            cost_usd=Decimal('30.00'),
            price_usd=Decimal('60.00'),
            stock_quantity=10,
        )

        ExchangeRate.objects.create(rate_ves_per_usd=Decimal('55.0000'), is_active=True)
        self.usd_account = FinancialAccount.objects.create(
            name='Caja Bot USD',
            account_type=FinancialAccount.AccountType.CASH_USD,
            currency=FinancialAccount.Currency.USD,
        )
        AccountCategory.objects.create(
            code='4.1.01',
            name='Ventas',
            category_type=AccountCategory.CategoryType.INCOME,
        )

    def test_phone_normalization_for_venezuela(self):
        self.assertEqual(normalize_whatsapp_number('+58 412-555-1234'), '584125551234')
        self.assertEqual(normalize_whatsapp_number('0414-987-6543'), '584149876543')

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        NORTHLINE_NOTIFY_EMAILS=['ventas@northlineautoparts.com'],
        NORTHLINE_NOTIFY_WHATSAPP_NUMBERS=['+584120009999'],
        NORTHLINE_WHATSAPP_PROVIDER='CONSOLE',
        NORTHLINE_NOTIFY_CUSTOMER_WHATSAPP=True,
        NORTHLINE_NOTIFY_PARTNER_ON_SALE=True,
    )
    def test_confirmed_sale_notifies_admin_customer_and_partner_scoped(self):
        with self.captureOnCommitCallbacks(execute=True):
            sale = create_sale(
                items_data=[
                    {'product': self.p1, 'quantity': 1},
                    {'product': self.p2, 'quantity': 1},
                ],
                customer_name='María Pérez',
                customer_email='maria@cliente.com',
                customer_phone='0424-333-4455',
                channel=Sale.Channel.POS,
                created_by=self.admin,
                confirm_immediately=True,
                payments_data=[
                    {
                        'financial_account': self.usd_account,
                        'method': SalePayment.PaymentMethod.EFECTIVO_USD,
                        'amount_original': Decimal('105.00'),
                    }
                ],
            )

        # Correos: 1 admin + 1 cliente + 2 socios = 4 correos
        self.assertEqual(len(mail.outbox), 4)
        socio1_mail = next(m for m in mail.outbox if 'socio1_bot@test.com' in m.to)
        self.assertIn('S01-PAD-01', socio1_mail.body)
        self.assertNotIn('S02-ROT-02', socio1_mail.body)

        # WhatsApp logs: 1 admin + 1 cliente + 2 socios = 4 logs SENT
        wa_logs = NotificationLog.objects.filter(
            sale=sale, channel=NotificationLog.Channel.WHATSAPP
        )
        self.assertEqual(wa_logs.count(), 4)
        self.assertTrue(wa_logs.filter(recipient='584243334455', status=NotificationLog.Status.SENT).exists())
        s1_wa = wa_logs.get(partner=self.socio1)
        self.assertIn('S01-PAD-01', s1_wa.message)
        self.assertNotIn('S02-ROT-02', s1_wa.message)

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        NORTHLINE_NOTIFY_EMAILS=[],
        NORTHLINE_NOTIFY_WHATSAPP_NUMBERS=['584120009999'],
        NORTHLINE_WHATSAPP_PROVIDER='META_CLOUD',
        WHATSAPP_CLOUD_PHONE_NUMBER_ID='123456789',
        WHATSAPP_CLOUD_ACCESS_TOKEN='meta-secret-token',
        NORTHLINE_NOTIFY_PARTNER_ON_SALE=False,
    )
    def test_meta_cloud_bot_request_payload_and_headers(self):
        fake_resp = MagicMock()
        fake_resp.status = 200
        fake_resp.read.return_value = b'{"messages":[{"id":"wamid.123"}]}'
        fake_resp.__enter__.return_value = fake_resp

        with patch('sales.notifications.urlrequest.urlopen', return_value=fake_resp) as mocked:
            with self.captureOnCommitCallbacks(execute=True):
                sale = create_sale(
                    items_data=[{'product': self.p1, 'quantity': 1}],
                    customer_name='Cliente Meta',
                    channel=Sale.Channel.WEB_WHATSAPP,
                    confirm_immediately=False,
                )

        self.assertEqual(mocked.call_count, 1)
        req_obj = mocked.call_args[0][0]
        self.assertIn('graph.facebook.com', req_obj.full_url)
        self.assertEqual(req_obj.headers.get('Authorization'), 'Bearer meta-secret-token')
        sent_body = json.loads(req_obj.data.decode('utf-8'))
        self.assertEqual(sent_body['to'], '584120009999')
        self.assertIn(sale.order_number, sent_body['text']['body'])

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        NORTHLINE_NOTIFY_EMAILS=[],
        NORTHLINE_NOTIFY_WHATSAPP_NUMBERS=['584120009999'],
        NORTHLINE_WHATSAPP_PROVIDER='EVOLUTION',
        WHATSAPP_EVOLUTION_BASE_URL='http://127.0.0.1:8080',
        WHATSAPP_EVOLUTION_INSTANCE='northline',
        WHATSAPP_EVOLUTION_API_KEY='evo-key',
        NORTHLINE_NOTIFY_PARTNER_ON_SALE=False,
    )
    def test_bot_network_error_does_not_rollback_sale(self):
        with patch('sales.notifications.urlrequest.urlopen', side_effect=OSError('Connection refused')):
            with self.captureOnCommitCallbacks(execute=True):
                sale = create_sale(
                    items_data=[{'product': self.p1, 'quantity': 1}],
                    customer_name='Cliente Resiliente',
                    channel=Sale.Channel.POS,
                    created_by=self.admin,
                    confirm_immediately=True,
                    payments_data=[
                        {
                            'financial_account': self.usd_account,
                            'method': SalePayment.PaymentMethod.EFECTIVO_USD,
                            'amount_original': Decimal('45.00'),
                        }
                    ],
                )

        sale.refresh_from_db()
        self.assertEqual(sale.status, Sale.Status.PAID)
        log = NotificationLog.objects.get(sale=sale, channel=NotificationLog.Channel.WHATSAPP)
        self.assertEqual(log.status, NotificationLog.Status.FAILED)
        self.assertIn('Connection refused', log.error_message)

    @override_settings(
        WHATSAPP_BOT_VERIFY_TOKEN='verify-northline-secret',
        NORTHLINE_WHATSAPP_PROVIDER='CONSOLE',
        NORTHLINE_NOTIFY_WHATSAPP_NUMBERS=['584120009999'],
    )
    def test_whatsapp_bot_webhook_queries_sales_inventory_and_respects_rbac(self):
        # 1. Verificación Meta Cloud API (GET)
        verify_ok = self.client.get(
            '/api/sales/whatsapp-bot/webhook/?hub.mode=subscribe&hub.verify_token=verify-northline-secret&hub.challenge=123456'
        )
        self.assertEqual(verify_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(verify_ok.content.decode('utf-8'), '123456')

        # 2. Admin consulta ventas e inventario vía webhook POST
        with self.captureOnCommitCallbacks(execute=True):
            sale = create_sale(
                items_data=[
                    {'product': self.p1, 'quantity': 1},
                    {'product': self.p2, 'quantity': 1},
                ],
                customer_name='Cliente Bot Query',
                customer_email='cliente_bot@test.com',
                channel=Sale.Channel.POS,
                created_by=self.admin,
                confirm_immediately=True,
                payments_data=[
                    {
                        'financial_account': self.usd_account,
                        'method': SalePayment.PaymentMethod.EFECTIVO_USD,
                        'amount_original': Decimal('121.80'),
                    }
                ],
            )

        # Correo HTML de confirmación enviado al cliente
        cust_mail = next(m for m in mail.outbox if 'cliente_bot@test.com' in m.to)
        self.assertIn(sale.order_number, cust_mail.subject)
        self.assertTrue(len(cust_mail.alternatives) >= 1)

        # Consulta de inventario por número de tienda oficial
        bot_inv = self.client.post(
            '/api/sales/whatsapp-bot/webhook/?token=verify-northline-secret',
            {'from': '+58 412-000-9999', 'text': 'buscar PAD-01'},
            format='json',
        )
        self.assertEqual(bot_inv.status_code, status.HTTP_200_OK)
        self.assertTrue(bot_inv.data['replies'][0]['authorized'])
        self.assertIn('Pastillas Socio 1', bot_inv.data['replies'][0]['reply'])

        # Socio 1 consulta ventas e inventario y solo ve lo suyo (NO S02-ROT-02)
        self.client.force_authenticate(user=self.socio1)
        socio_sales = self.client.post(
            '/api/sales/whatsapp-bot/query/',
            {'text': 'ventas'},
            format='json',
        )
        self.assertEqual(socio_sales.status_code, status.HTTP_200_OK)
        self.assertIn('S01', socio_sales.data['reply'])

        socio_search = self.client.post(
            '/api/sales/whatsapp-bot/query/',
            {'text': 'buscar Disco Socio 2'},
            format='json',
        )
        self.assertEqual(socio_search.status_code, status.HTTP_200_OK)
        self.assertNotIn('ROT-02', socio_search.data['reply'])

        # Número no autorizado recibe rechazo sin exponer inventario
        self.client.force_authenticate(user=None)
        unauth_resp = self.client.post(
            '/api/sales/whatsapp-bot/webhook/?token=verify-northline-secret',
            {'from': '584991112233', 'text': 'ventas'},
            format='json',
        )
        self.assertEqual(unauth_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(unauth_resp.data['replies'][0]['authorized'])
        self.assertIn('no autorizado', unauth_resp.data['replies'][0]['reply'].lower())
