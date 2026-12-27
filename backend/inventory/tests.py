import io
from decimal import Decimal
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import load_workbook
from rest_framework import status
from rest_framework.test import APITestCase

from accounting.models import AccountCategory, ExchangeRate, FinancialAccount
from accounts.models import User
from inventory.models import Brand, Category, InventoryMovement, Product
from sales.models import SalePayment
from sales.services import create_sale


class PartnerInventoryAndReportsTests(APITestCase):
    def setUp(self):
        self.socio1 = User.objects.create_user(
            username='socio_uno',
            email='socio1@test.com',
            password='Password123!',
            role=User.Role.SOCIO,
            first_name='Andrés',
            last_name='Uno',
        )
        self.socio2 = User.objects.create_user(
            username='socio_dos',
            email='socio2@test.com',
            password='Password123!',
            role=User.Role.SOCIO,
            first_name='Beatriz',
            last_name='Dos',
            partner_code='BEA',
        )
        self.owner = User.objects.create_user(
            username='owner_rep',
            email='owner_rep@test.com',
            password='Password123!',
            role=User.Role.OWNER,
        )

        self.brand = Brand.objects.create(name='Kia', group_name='Línea Asiática')
        self.category = Category.objects.create(name='Motor y Filtros')

        ExchangeRate.objects.create(rate_ves_per_usd=Decimal('55.0000'), is_active=True)
        self.usd_account = FinancialAccount.objects.create(
            name='Caja USD Socios',
            account_type=FinancialAccount.AccountType.CASH_USD,
            currency=FinancialAccount.Currency.USD,
        )
        AccountCategory.objects.create(
            code='4.1.01',
            name='Ventas',
            category_type=AccountCategory.CategoryType.INCOME,
        )

    def test_socio_gets_auto_partner_code_and_sku_prefix(self):
        self.assertTrue(bool(self.socio1.partner_code))
        self.assertEqual(self.socio2.partner_code, 'BEA')

        # Socio 1 crea producto con referencia sin prefijo -> se antepone automáticamente su código
        self.client.force_authenticate(user=self.socio1)
        resp1 = self.client.post(
            '/api/inventory/products/',
            {
                'reference': 'HYU-35310-INJ',
                'name': 'Inyector Combustible',
                'subtitle': 'Kia Rio / Accent',
                'brand': self.brand.id,
                'category': self.category.id,
                'tier': Product.Tier.PREMIUM,
                'cost_usd': '20.00',
                'price_usd': '38.00',
                'stock_quantity': 6,
            },
            format='json',
        )
        self.assertEqual(resp1.status_code, status.HTTP_201_CREATED)
        expected_sku_1 = f'{self.socio1.partner_code}-HYU-35310-INJ'
        self.assertEqual(resp1.data['reference'], expected_sku_1)
        self.assertEqual(resp1.data['owner'], self.socio1.id)

        # Socio 2 puede usar exactamente el mismo código base sin colisión
        self.client.force_authenticate(user=self.socio2)
        resp2 = self.client.post(
            '/api/inventory/products/',
            {
                'reference': 'HYU-35310-INJ',
                'name': 'Inyector Combustible Socio 2',
                'subtitle': 'Kia Rio / Accent',
                'brand': self.brand.id,
                'category': self.category.id,
                'tier': Product.Tier.PREMIUM,
                'cost_usd': '21.00',
                'price_usd': '39.00',
                'stock_quantity': 4,
            },
            format='json',
        )
        self.assertEqual(resp2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp2.data['reference'], 'BEA-HYU-35310-INJ')

    def test_partner_isolation_and_scoped_printable_reports(self):
        p1 = Product.objects.create(
            owner=self.socio1,
            reference='KIA-111',
            name='Bobina Socio 1',
            subtitle='Kia Rio',
            brand=self.brand,
            category=self.category,
            cost_usd=Decimal('15.00'),
            price_usd=Decimal('30.00'),
            stock_quantity=5,
        )
        p2 = Product.objects.create(
            owner=self.socio2,
            reference='KIA-111',
            name='Bobina Socio 2',
            subtitle='Kia Rio',
            brand=self.brand,
            category=self.category,
            cost_usd=Decimal('18.00'),
            price_usd=Decimal('35.00'),
            stock_quantity=8,
        )

        # Venta mixta con 2 unidades de Socio 1 ($60) y 1 unidad de Socio 2 ($35)
        create_sale(
            items_data=[
                {'product': p1, 'quantity': 2},
                {'product': p2, 'quantity': 1},
            ],
            customer_name='Cliente Mixto',
            created_by=self.owner,
            confirm_immediately=True,
            payments_data=[
                {
                    'financial_account': self.usd_account,
                    'method': SalePayment.PaymentMethod.EFECTIVO_USD,
                    'amount_original': Decimal('95.00'),
                }
            ],
        )

        self.client.force_authenticate(user=self.socio1)

        # Socio 1 no puede ver producto ni ajustar stock de Socio 2
        self.assertEqual(
            self.client.get(f'/api/inventory/products/{p2.id}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                '/api/inventory/products/adjust-stock/',
                {'product_id': p2.id, 'quantity_delta': 2},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Socio 1 no puede pedir reporte de Socio 2
        self.assertEqual(
            self.client.get('/api/reports/partner/sales/?partner_code=BEA').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Reporte de inventario JSON + Print de Socio 1 solo muestra su producto (stock restante: 3)
        inv_rep = self.client.get('/api/reports/partner/inventory/')
        self.assertEqual(inv_rep.status_code, status.HTTP_200_OK)
        self.assertEqual(inv_rep.data['summary']['total_skus'], 1)
        self.assertEqual(inv_rep.data['summary']['total_units'], 3)
        self.assertEqual(inv_rep.data['items'][0]['reference'], p1.reference)

        inv_print = self.client.get('/api/reports/partner/inventory/print/')
        self.assertEqual(inv_print.status_code, status.HTTP_200_OK)
        inv_html = inv_print.content.decode('utf-8')
        self.assertIn(p1.reference, inv_html)
        self.assertNotIn(p2.reference, inv_html)

        # Reporte de ventas JSON + Print de Socio 1 solo muestra sus $60 (no los $35 de Socio 2)
        sales_rep = self.client.get('/api/reports/partner/sales/')
        self.assertEqual(sales_rep.status_code, status.HTTP_200_OK)
        self.assertEqual(sales_rep.data['summary']['units_sold'], 2)
        self.assertEqual(sales_rep.data['summary']['total_revenue_usd'], '60.00')
        self.assertEqual(sales_rep.data['summary']['total_gross_profit_usd'], '30.00')

        sales_print = self.client.get('/api/reports/partner/sales/print/')
        self.assertEqual(sales_print.status_code, status.HTTP_200_OK)
        sales_html = sales_print.content.decode('utf-8')
        self.assertIn(p1.reference, sales_html)
        self.assertNotIn(p2.reference, sales_html)

        # Vista de órdenes para Socio 1 solo incluye sus ítems y su subtotal
        orders_resp = self.client.get('/api/sales/orders/')
        self.assertEqual(orders_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(orders_resp.data['results'][0]['partner_subtotal_usd'], '60.00')
        self.assertEqual(len(orders_resp.data['results'][0]['items']), 1)

    def test_owner_auto_code_store_sku_and_excel_pdf_roundtrip(self):
        # Owner recibe código automático OW01
        self.assertTrue((self.owner.partner_code or '').startswith('OW'))

        # Producto con store_sku vacío autogenera y mantiene oem_code independiente
        p_auto = Product.objects.create(
            owner=self.owner,
            oem_code='58101-1WA35',
            name='Pastillas Auto SKU',
            subtitle='Kia Rio',
            brand=self.brand,
            category=self.category,
            cost_usd=Decimal('20.00'),
            price_usd=Decimal('40.00'),
            stock_quantity=3,
        )
        self.assertTrue(p_auto.reference.startswith(f'{self.owner.partner_code}-NL'))
        self.assertEqual(p_auto.oem_code, '58101-1WA35')
        self.assertEqual(p_auto.alt_oem_codes, '')

        # Descargar plantilla Excel dividida y estilizada como Socio 1
        self.client.force_authenticate(user=self.socio1)
        tpl_resp = self.client.get('/api/inventory/products/excel-template/')
        self.assertEqual(tpl_resp.status_code, status.HTTP_200_OK)
        wb = load_workbook(io.BytesIO(tpl_resp.content))
        self.assertIn('Inventario', wb.sheetnames)
        self.assertIn('Resumen BCV e IVA', wb.sheetnames)
        self.assertIn('Catálogo y Socios', wb.sheetnames)
        self.assertIn('Instrucciones', wb.sheetnames)
        self.assertEqual(wb['Listas'].sheet_state, 'hidden')

        # Llenar fila 5 (debajo del banner y encabezados agrupados en filas 1-4)
        ws = wb['Inventario']
        headers = [cell.value for cell in ws[4]]
        row_map = {
            'SKU Tienda (Opcional)': 'FRN-900',
            'Código OEM Principal': '99988-OEM',
            'OEM Alternativos (Opcional)': '99988-ALT1; 99988-ALT2, 99988-ALT1',
            '* Nombre del Repuesto': 'Pastillas Importadas Excel',
            'Compatibilidad / Modelos': 'Kia Cerato 2020',
            '* Marca': 'Kia',
            '* Categoría': 'Motor y Filtros',
            'Gama / Nivel': 'Premium',
            'Costo (USD)': 18.50,
            '* Precio Base en USD': 39.00,
            'Stock Actual': 7,
            'Stock Mínimo': 2,
            'Ubicación': 'EST-09',
            'Publicado': 'SI',
        }
        for col_label, val in row_map.items():
            ws.cell(row=5, column=headers.index(col_label) + 1, value=val)
        self.assertIn('3. COSTO Y PRECIO EN USD (DÓLAR CALLE)', [c.value for c in ws[3]])
        self.assertTrue(
            str(ws.cell(row=5, column=headers.index('Precio Base ($ REF BCV)') + 1).value).startswith('=IF(')
        )
        self.assertTrue(
            str(ws.cell(row=5, column=headers.index('IVA 16% ($ REF BCV)') + 1).value).startswith('=IF(')
        )

        out_buf = io.BytesIO()
        wb.save(out_buf)
        upload = SimpleUploadedFile(
            'carga.xlsx',
            out_buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        imp1 = self.client.post('/api/inventory/products/import-excel/', {'file': upload}, format='multipart')
        self.assertEqual(imp1.status_code, status.HTTP_200_OK)
        self.assertEqual(imp1.data['created'], 1)
        expected_ref = f'{self.socio1.partner_code}-FRN-900'
        prod = Product.objects.get(reference=expected_ref)
        self.assertEqual(prod.oem_code, '99988-OEM')
        self.assertEqual(prod.alt_oem_codes, '99988-ALT1, 99988-ALT2')
        self.assertEqual(prod.stock_quantity, 7)

        # Búsqueda en tienda pública e inventario encuentra el repuesto por OEM alternativo
        pub_search = self.client.get('/api/store/products/?q=99988-ALT2')
        self.assertEqual(pub_search.status_code, status.HTTP_200_OK)
        self.assertEqual(pub_search.data['count'], 1)
        self.assertEqual(pub_search.data['results'][0]['alt_oem_codes'], '99988-ALT1, 99988-ALT2')
        inv_search = self.client.get('/api/inventory/products/?q=99988-ALT2')
        self.assertEqual(inv_search.status_code, status.HTTP_200_OK)
        self.assertEqual(inv_search.data['count'], 1)

        # Exportar Excel con datos (with_data=true) incluye el producto en fila 5
        exp_resp = self.client.get('/api/inventory/products/excel-template/?with_data=true')
        self.assertEqual(exp_resp.status_code, status.HTTP_200_OK)
        wb_exp = load_workbook(io.BytesIO(exp_resp.content))
        self.assertEqual(wb_exp['Inventario'].cell(row=5, column=1).value, 'FRN-900')

        # Segunda subida actualiza stock de 7 a 12 y precio a 41.00
        ws.cell(row=5, column=headers.index('* Precio Base en USD') + 1, value=41.00)
        ws.cell(row=5, column=headers.index('Stock Actual') + 1, value=12)
        out_buf2 = io.BytesIO()
        wb.save(out_buf2)
        upload2 = SimpleUploadedFile(
            'actualiza.xlsx',
            out_buf2.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        imp2 = self.client.post('/api/inventory/products/import-excel/', {'file': upload2}, format='multipart')
        self.assertEqual(imp2.status_code, status.HTTP_200_OK)
        self.assertEqual(imp2.data['updated'], 1)
        prod.refresh_from_db()
        self.assertEqual(prod.stock_quantity, 12)
        self.assertEqual(prod.price_usd, Decimal('41.00'))
        self.assertTrue(
            InventoryMovement.objects.filter(
                product=prod,
                quantity_delta=5,
                reference_doc='IMPORT-EXCEL',
            ).exists()
        )

        # Descargar PDF del inventario
        pdf_resp = self.client.get('/api/reports/partner/inventory/pdf/')
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-'))

    def test_dynamic_category_and_brand_crud_and_storefront_sync(self):
        # Socio no puede crear marcas ni categorías (solo administración/owner/dev)
        self.client.force_authenticate(user=self.socio1)
        forbidden_cat = self.client.post(
            '/api/inventory/categories/',
            {'name': 'Eléctrico'},
            format='json',
        )
        self.assertEqual(forbidden_cat.status_code, status.HTTP_403_FORBIDDEN)
        forbidden_brand = self.client.post(
            '/api/inventory/brands/',
            {'name': 'Toyota'},
            format='json',
        )
        self.assertEqual(forbidden_brand.status_code, status.HTTP_403_FORBIDDEN)

        # Owner crea categoría y marca dinámicas y modifica sus campos
        self.client.force_authenticate(user=self.owner)
        create_cat = self.client.post(
            '/api/inventory/categories/',
            {
                'name': 'Eléctrico',
                'title': 'Sistema Eléctrico',
                'count_label': 'Alternadores y sensores',
                'description': 'Componentes de encendido e inyección.',
                'display_order': 2,
            },
            format='json',
        )
        self.assertEqual(create_cat.status_code, status.HTTP_201_CREATED)
        cat_id = create_cat.data['id']

        patch_cat = self.client.patch(
            f'/api/inventory/categories/{cat_id}/',
            {'title': 'Eléctrico Automotriz', 'display_order': 1},
            format='json',
        )
        self.assertEqual(patch_cat.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_cat.data['title'], 'Eléctrico Automotriz')

        create_brand = self.client.post(
            '/api/inventory/brands/',
            {
                'name': 'Toyota',
                'group_name': 'Línea Asiática',
                'tagline': 'Motores y suspensión 4x4',
                'models_summary': 'Corolla · Hilux',
                'status': Brand.Status.COMING_SOON,
                'display_order': 3,
            },
            format='json',
        )
        self.assertEqual(create_brand.status_code, status.HTTP_201_CREATED)
        brand_id = create_brand.data['id']

        # Tienda pública muestra categoría nueva y marca en upcoming_brands
        pub_cats = self.client.get('/api/store/categories/')
        self.assertEqual(pub_cats.status_code, status.HTTP_200_OK)
        self.assertTrue(any(c['name'] == 'Eléctrico' and c['title'] == 'Eléctrico Automotriz' for c in pub_cats.data))

        pub_brands_before = self.client.get('/api/store/brands/')
        self.assertTrue(any(b['name'] == 'Toyota' for b in pub_brands_before.data['upcoming_brands']))
        self.assertFalse(any(b['name'] == 'Toyota' for b in pub_brands_before.data['brands']))

        # Activar marca -> pasa a brands activas y aparece en hoja Listas del Excel
        self.assertEqual(
            self.client.patch(
                f'/api/inventory/brands/{brand_id}/',
                {'status': Brand.Status.ACTIVE},
                format='json',
            ).status_code,
            status.HTTP_200_OK,
        )
        pub_brands_after = self.client.get('/api/store/brands/')
        self.assertTrue(any(b['name'] == 'Toyota' for b in pub_brands_after.data['brands']))

        tpl_resp = self.client.get('/api/inventory/products/excel-template/')
        wb = load_workbook(io.BytesIO(tpl_resp.content))
        self.assertIn('Listas', wb.sheetnames)
        list_brands = [wb['Listas'].cell(row=r, column=1).value for r in range(1, wb['Listas'].max_row + 1)]
        list_cats = [wb['Listas'].cell(row=r, column=2).value for r in range(1, wb['Listas'].max_row + 1)]
        self.assertIn('Toyota', list_brands)
        self.assertIn('Eléctrico', list_cats)

        # No permite eliminar marca o categoría si tiene repuestos vinculados (retorna 400 legible)
        Product.objects.create(
            owner=self.owner,
            name='Alternador Corolla',
            subtitle='Toyota Corolla 1.8',
            brand_id=brand_id,
            category_id=cat_id,
            cost_usd=Decimal('80.00'),
            price_usd=Decimal('130.00'),
            stock_quantity=2,
        )
        del_busy_cat = self.client.delete(f'/api/inventory/categories/{cat_id}/')
        self.assertEqual(del_busy_cat.status_code, status.HTTP_400_BAD_REQUEST)
        del_busy_brand = self.client.delete(f'/api/inventory/brands/{brand_id}/')
        self.assertEqual(del_busy_brand.status_code, status.HTTP_400_BAD_REQUEST)

        # Sí permite eliminar categoría y marca sin productos asociados
        unused_cat = self.client.post('/api/inventory/categories/', {'name': 'Temporal Cat'}, format='json')
        unused_brand = self.client.post('/api/inventory/brands/', {'name': 'Temporal Brand'}, format='json')
        self.assertEqual(
            self.client.delete(f'/api/inventory/categories/{unused_cat.data["id"]}/').status_code,
            status.HTTP_204_NO_CONTENT,
        )
        self.assertEqual(
            self.client.delete(f'/api/inventory/brands/{unused_brand.data["id"]}/').status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_multibrand_oem_auto_fitment_vehicle_search_and_price_modes(self):
        from accounting.models import AccountingConfig

        hyundai = Brand.objects.create(name='Hyundai', status=Brand.Status.ACTIVE)
        gm = Brand.objects.create(name='General Motors', status=Brand.Status.COMING_SOON)
        jeep = Brand.objects.create(name='Jeep', status=Brand.Status.ACTIVE)

        cfg = AccountingConfig.get_solo()
        cfg.bcv_gap_percent = Decimal('25.00')
        cfg.save(update_fields=['bcv_gap_percent'])

        # 1. Endpoint lookup-oem detecta múltiples marcas y vehículos reales para NGK 7090
        self.client.force_authenticate(user=self.owner)
        lookup_resp = self.client.post(
            '/api/inventory/products/lookup-oem/',
            {'oem_code': '7090', 'name': 'Bujía NGK 7090'},
            format='json',
        )
        self.assertEqual(lookup_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(lookup_resp.data['found'])
        self.assertIn('Hyundai', lookup_resp.data['matched_brand_names'])
        self.assertIn('Chevrolet Optra', lookup_resp.data['compatible_vehicles'])

        # 2. Crear repuesto con múltiples marcas (incluyendo COMING_SOON) y auto-completado por OEM 7090
        create_resp = self.client.post(
            '/api/inventory/products/',
            {
                'oem_code': '7090',
                'name': 'Bujía NGK G-Power 7090',
                'subtitle': 'Kia · Hyundai · Optra · Jeep',
                'brands': [self.brand.id, hyundai.id, gm.id, jeep.id],
                'category': self.category.id,
                'cost_usd': '3.50',
                'price_usd': '8.00',
                'stock_quantity': 40,
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(set(create_resp.data['brand_names']), {'Kia', 'Hyundai', 'General Motors', 'Jeep'})
        self.assertIn('Hyundai Elantra', create_resp.data['compatible_vehicles'])

        # 3. Tienda pública filtra por cualquiera de las marcas y muestra streetPriceUsd vs refBcvPriceUsd
        self.client.force_authenticate(user=None)
        for brand_filter in ['Kia', 'Hyundai', 'General Motors', 'Jeep']:
            r = self.client.get(f'/api/store/products/?marca={brand_filter}')
            self.assertEqual(r.status_code, status.HTTP_200_OK)
            self.assertTrue(any(p['name'] == 'Bujía NGK G-Power 7090' for p in r.data['results']))

        # 4. Cliente busca su carro + año ("Elantra 2009" u "Optra 2008") y encuentra la bujía
        for car_q in ['Elantra 2009', 'Optra 2008', 'Lancer 2010']:
            sr = self.client.get(f'/api/store/products/?q={car_q}')
            self.assertEqual(sr.status_code, status.HTTP_200_OK)
            item = next(p for p in sr.data['results'] if p['oem_code'] == '7090')
            self.assertEqual(item['streetPriceUsd'], 8.0)
            self.assertEqual(item['refBcvPriceUsd'], 10.0)
            self.assertEqual(item['priceUsd'], 10.0)
            self.assertEqual(set(item['brands']), {'Kia', 'Hyundai', 'General Motors', 'Jeep'})

        # 5. Excel exporta e importa múltiples marcas separadas por coma + Vehículos Compatibles
        self.client.force_authenticate(user=self.owner)
        exp_resp = self.client.get('/api/inventory/products/excel-template/?with_data=true')
        self.assertEqual(exp_resp.status_code, status.HTTP_200_OK)
        wb = load_workbook(io.BytesIO(exp_resp.content))
        ws = wb['Inventario']
        headers = [c.value for c in ws[4]]
        row5_brands = ws.cell(row=5, column=headers.index('* Marca') + 1).value
        self.assertIn('Kia', row5_brands)
        self.assertIn('Hyundai', row5_brands)
        self.assertIn('Hyundai Elantra', ws.cell(row=5, column=headers.index('Vehículos Compatibles (Opcional)') + 1).value)
