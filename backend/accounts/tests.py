from decimal import Decimal
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounting.models import AccountCategory, ExchangeRate, FinancialAccount
from accounts.models import User
from inventory.models import Brand, Category, Product


class NorthlineRBACTests(APITestCase):
    def setUp(self):
        self.dev = User.objects.create_user(
            username='dev1', email='dev@test.com', password='Password123!', role=User.Role.DEV
        )
        self.owner = User.objects.create_user(
            username='owner1', email='owner@test.com', password='Password123!', role=User.Role.OWNER
        )
        self.admin = User.objects.create_user(
            username='admin1', email='admin@test.com', password='Password123!', role=User.Role.ADMINISTRADOR
        )
        self.socio = User.objects.create_user(
            username='socio1', email='socio@test.com', password='Password123!', role=User.Role.SOCIO
        )
        self.cajero = User.objects.create_user(
            username='cajero1', email='cajero@test.com', password='Password123!', role=User.Role.CAJERO
        )
        self.cliente = User.objects.create_user(
            username='cliente1', email='cliente@test.com', password='Password123!', role=User.Role.CLIENTE
        )

        self.brand = Brand.objects.create(name='Kia', group_name='Línea Asiática')
        self.category = Category.objects.create(name='Frenos')
        self.product = Product.objects.create(
            reference='KIA-TEST-01',
            name='Pastillas Kia Prueba',
            subtitle='Kia Rio',
            brand=self.brand,
            category=self.category,
            tier=Product.Tier.PREMIUM,
            cost_usd=Decimal('20.00'),
            price_usd=Decimal('45.00'),
            stock_quantity=10,
        )
        self.usd_account = FinancialAccount.objects.create(
            name='Caja USD Test',
            account_type=FinancialAccount.AccountType.CASH_USD,
            currency=FinancialAccount.Currency.USD,
        )
        self.equity_cat = AccountCategory.objects.create(
            code='3.2.99',
            name='Retiros Test',
            category_type=AccountCategory.CategoryType.EQUITY,
        )
        self.expense_cat = AccountCategory.objects.create(
            code='5.3.99',
            name='Gastos Test',
            category_type=AccountCategory.CategoryType.EXPENSE,
        )
        ExchangeRate.objects.create(rate_ves_per_usd=Decimal('55.0000'), is_active=True)

    def test_public_registration_always_assigns_cliente_role(self):
        resp = self.client.post(
            reverse('auth-register'),
            {
                'name': 'Usuario Intruso',
                'email': 'intruso@test.com',
                'password': 'Password123!',
                'role': 'DEV',
                'partner_code': 'CL99',
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['user']['role'], User.Role.CLIENTE)
        self.assertIsNone(resp.data['user']['partner_code'])

        # Código SKU exclusivo de Socio y Owner; los demás roles quedan en None
        self.assertIsNotNone(self.owner.partner_code)
        self.assertIsNotNone(self.socio.partner_code)
        self.assertIsNone(self.cliente.partner_code)
        self.assertIsNone(self.cajero.partner_code)
        self.assertIsNone(self.admin.partner_code)
        self.assertIsNone(self.dev.partner_code)

        # Ni siquiera un Admin/Owner creando un Cliente con partner_code le asigna código
        self.client.force_authenticate(user=self.owner)
        admin_create_client = self.client.post(
            '/api/users/',
            {
                'username': 'cliente_sin_sku',
                'email': 'cliente_sin_sku@test.com',
                'password': 'Password123!',
                'role': User.Role.CLIENTE,
                'partner_code': 'X99',
            },
            format='json',
        )
        self.assertEqual(admin_create_client.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(admin_create_client.data['partner_code'])
        self.assertIn('token', resp.data)

    def test_login_works_with_email(self):
        resp = self.client.post(
            reverse('auth-login'),
            {'email': 'cajero@test.com', 'password': 'Password123!'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['user']['role'], User.Role.CAJERO)

    def test_cliente_blocked_from_internal_modules(self):
        self.client.force_authenticate(user=self.cliente)
        self.assertEqual(self.client.get('/api/inventory/products/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get('/api/accounting/summary/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get('/api/sales/orders/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get('/api/users/').status_code, status.HTTP_403_FORBIDDEN)

    def test_cajero_hides_costs_and_blocks_accounting(self):
        self.client.force_authenticate(user=self.cajero)
        inv_resp = self.client.get('/api/inventory/products/')
        self.assertEqual(inv_resp.status_code, status.HTTP_200_OK)
        self.assertNotIn('cost_usd', inv_resp.data['results'][0])

        # Cajero no puede acceder a contabilidad ni ajustar stock
        self.assertEqual(self.client.get('/api/accounting/summary/').status_code, status.HTTP_403_FORBIDDEN)
        adj_resp = self.client.post(
            '/api/inventory/products/adjust-stock/',
            {'product_id': self.product.id, 'quantity_delta': 5},
            format='json',
        )
        self.assertEqual(adj_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_socio_can_audit_accounting_but_cannot_mutate(self):
        self.client.force_authenticate(user=self.socio)
        self.assertEqual(self.client.get('/api/accounting/summary/').status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get('/api/inventory/valuation/').status_code, status.HTTP_200_OK)

        # Socio es solo lectura
        post_resp = self.client.post(
            '/api/accounting/ledger/',
            {
                'entry_type': 'EXPENSE',
                'category_id': self.expense_cat.id,
                'financial_account_id': self.usd_account.id,
                'amount_original': '10.00',
                'description': 'Intento socio',
            },
            format='json',
        )
        self.assertEqual(post_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_cannot_record_partner_equity_and_owner_can(self):
        payload = {
            'entry_type': 'EQUITY_IN',
            'category_id': self.equity_cat.id,
            'financial_account_id': self.usd_account.id,
            'amount_original': '500.00',
            'description': 'Aporte capital',
            'partner_id': self.socio.id,
        }
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.post('/api/accounting/ledger/', payload, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.owner)
        ok_resp = self.client.post('/api/accounting/ledger/', payload, format='json')
        self.assertEqual(ok_resp.status_code, status.HTTP_201_CREATED)
        self.usd_account.refresh_from_db()
        self.assertEqual(self.usd_account.current_balance, Decimal('500.00'))

    def test_admin_role_escalation_protection(self):
        self.client.force_authenticate(user=self.admin)
        resp = self.client.post(
            '/api/users/',
            {
                'username': 'fake_owner',
                'email': 'fakeowner@test.com',
                'password': 'Password123!',
                'role': User.Role.OWNER,
            },
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_api_docs_protected_from_clients(self):
        # En producción (DEBUG=False), Swagger/Schema no se exponen (404)
        self.assertEqual(self.client.get('/api/docs/').status_code, status.HTTP_404_NOT_FOUND)

    @override_settings(DEBUG=True)
    def test_api_docs_requires_management_role_in_debug(self):
        from django.urls import clear_url_caches
        import importlib
        import northline_core.urls as root_urls
        importlib.reload(root_urls)
        clear_url_caches()
        try:
            self.assertIn(
                self.client.get('/api/docs/').status_code,
                {status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN},
            )
            self.client.force_authenticate(user=self.cliente)
            self.assertEqual(self.client.get('/api/docs/').status_code, status.HTTP_403_FORBIDDEN)
            self.client.force_authenticate(user=self.admin)
            self.assertEqual(self.client.get('/api/docs/').status_code, status.HTTP_200_OK)
        finally:
            pass

    def test_create_staff_user_command_for_owner_and_dev(self):
        from django.core.management import call_command

        call_command(
            'create_staff_user',
            email='nuevo_owner@test.com',
            role='OWNER',
            name='Pedro Owner',
            password='Password123!',
        )
        u = User.objects.get(email='nuevo_owner@test.com')
        self.assertEqual(u.role, User.Role.OWNER)
        self.assertTrue((u.partner_code or '').startswith('OW'))
        self.assertTrue(u.is_staff)
        self.assertFalse(u.is_superuser)
        self.assertTrue(u.check_password('Password123!'))

        call_command(
            'create_staff_user',
            email='nuevo_dev@test.com',
            role='DEV',
            name='Dev Real',
            password='Password123!',
        )
        d = User.objects.get(email='nuevo_dev@test.com')
        self.assertEqual(d.role, User.Role.DEV)
        self.assertTrue(d.is_superuser)

    def test_multi_role_assignment_rbac_and_partner_code_preservation(self):
        from django.core.management import call_command

        # 1. Owner recibe también el rol DEV vía create_staff_user sin perder su código OW y manteniendo su clave
        call_command(
            'create_staff_user',
            email='owner@test.com',
            roles=['OWNER', 'DEV'],
        )
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.has_role(User.Role.OWNER))
        self.assertTrue(self.owner.has_role(User.Role.DEV))
        self.assertTrue(self.owner.is_superuser)
        self.assertTrue((self.owner.partner_code or '').startswith('OW'))
        self.assertTrue(self.owner.check_password('Password123!'))

        # 2. Desde API, un DEV puede asignar múltiples roles (ej. SOCIO + ADMINISTRADOR) y generar código Socio
        self.client.force_authenticate(user=self.owner)
        multi_resp = self.client.post(
            '/api/users/',
            {
                'username': 'socio_admin_multi',
                'email': 'multi@test.com',
                'password': 'Password123!',
                'roles': [User.Role.SOCIO, User.Role.ADMINISTRADOR],
            },
            format='json',
        )
        self.assertEqual(multi_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(set(multi_resp.data['roles']), {User.Role.ADMINISTRADOR, User.Role.SOCIO})
        self.assertTrue((multi_resp.data['partner_code'] or '').startswith('S'))

        # El usuario multi-rol SOCIO + ADMINISTRADOR puede operar inventario completo y módulo contable
        multi_user = User.objects.get(email='multi@test.com')
        self.client.force_authenticate(user=multi_user)
        self.assertEqual(self.client.get('/api/inventory/products/').status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.post(
                '/api/accounting/ledger/',
                {
                    'entry_type': 'EXPENSE',
                    'category_id': self.expense_cat.id,
                    'financial_account_id': self.usd_account.id,
                    'amount_original': '15.00',
                    'description': 'Gasto multi-rol',
                },
                format='json',
            ).status_code,
            status.HTTP_201_CREATED,
        )

        # 3. Seguridad: un usuario con rol solo OWNER (sin DEV) sigue bloqueado de asignar DEV
        pure_owner = User.objects.create_user(
            username='pure_owner',
            email='pure_owner@test.com',
            password='Password123!',
            role=User.Role.OWNER,
        )
        self.client.force_authenticate(user=pure_owner)
        esc_resp = self.client.post(
            '/api/users/',
            {
                'username': 'intruso_dev',
                'email': 'intrusodev@test.com',
                'password': 'Password123!',
                'roles': [User.Role.OWNER, User.Role.DEV],
            },
            format='json',
        )
        self.assertEqual(esc_resp.status_code, status.HTTP_400_BAD_REQUEST)
