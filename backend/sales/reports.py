from decimal import Decimal
from html import escape
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsPartnerOrManagement
from accounting.services import (
    apply_bcv_gap,
    calculate_iva_and_ves,
    get_active_exchange_rate,
    get_bcv_gap_percent,
    get_igtf_rate_percent,
    get_iva_rate_percent,
    to_ves,
)
from inventory.excel_pdf import build_inventory_pdf
from inventory.models import Product
from sales.models import Sale, SaleItem


def _resolve_partner_scope(request) -> User | None:
    """
    Si el usuario es SOCIO, lo restringe estrictamente a sus propios productos.
    Si es ADMINISTRADOR/OWNER/DEV, permite filtrar por ?partner_code= o ?owner_id= o ver todos (None).
    """
    user = request.user
    req_code = (request.query_params.get('partner_code') or '').strip().upper()
    req_owner_id = request.query_params.get('owner_id')

    if user.role == User.Role.SOCIO and not user.is_superuser:
        if req_code and req_code != (user.partner_code or '').upper():
            raise PermissionDenied('No tienes permiso para consultar reportes de otro socio.')
        if req_owner_id and str(req_owner_id) != str(user.id):
            raise PermissionDenied('No tienes permiso para consultar reportes de otro socio.')
        return user

    if req_owner_id:
        return User.objects.filter(pk=req_owner_id).first()
    if req_code:
        return User.objects.filter(partner_code__iexact=req_code).first()
    return None


def _build_inventory_report_data(request, partner: User | None) -> dict:
    products = Product.objects.select_related('brand', 'category', 'owner').all()
    if partner is not None:
        products = products.filter(owner=partner)
    elif request.query_params.get('partner_code') or request.query_params.get('owner_id'):
        products = products.none()

    only_active = request.query_params.get('active_only', 'true').lower()
    if only_active in {'1', 'true', 'yes'}:
        products = products.filter(is_active=True)

    rows = []
    total_units = 0
    low_stock_count = 0
    total_cost_val = Decimal('0.00')
    total_retail_val = Decimal('0.00')

    for p in products.order_by('reference'):
        cost_val = (p.cost_usd * p.stock_quantity).quantize(Decimal('0.01'))
        retail_val = (p.price_usd * p.stock_quantity).quantize(Decimal('0.01'))
        total_units += p.stock_quantity
        if p.is_low_stock:
            low_stock_count += 1
        total_cost_val += cost_val
        total_retail_val += retail_val
        rows.append(
            {
                'id': p.id,
                'reference': p.reference,
                'oem_code': p.oem_code,
                'alt_oem_codes': p.alt_oem_codes,
                'name': p.name,
                'brand': p.brand.name,
                'category': p.category.name,
                'tier': p.tier,
                'partner_code': p.partner_code,
                'owner_name': p.owner.display_name if p.owner else 'Northline',
                'warehouse_location': p.warehouse_location,
                'stock_quantity': p.stock_quantity,
                'min_stock_alert': p.min_stock_alert,
                'is_low_stock': p.is_low_stock,
                'cost_usd': str(p.cost_usd),
                'price_usd': str(p.price_usd),
                'stock_cost_valuation_usd': str(cost_val),
                'stock_retail_valuation_usd': str(retail_val),
            }
        )

    active_rate = get_active_exchange_rate()
    iva_pct = get_iva_rate_percent()
    gap_pct = get_bcv_gap_percent()
    retail_ref_bcv_val = apply_bcv_gap(total_retail_val, gap_percent=gap_pct)
    retail_calc = calculate_iva_and_ves(retail_ref_bcv_val, rate=active_rate, iva_percent=iva_pct)

    return {
        'generated_at': timezone.localtime().strftime('%Y-%m-%d %H:%M:%S'),
        'exchange_rate_ves_per_usd': str(active_rate),
        'iva_rate_percent': str(iva_pct),
        'bcv_gap_percent': str(gap_pct),
        'partner': (
            {
                'id': partner.id,
                'name': partner.display_name,
                'partner_code': partner.partner_code or '',
                'email': partner.email,
            }
            if partner
            else None
        ),
        'summary': {
            'total_skus': len(rows),
            'total_units': total_units,
            'low_stock_count': low_stock_count,
            'total_cost_valuation_usd': str(total_cost_val),
            'total_cost_valuation_ves': str(to_ves(total_cost_val, active_rate)),
            'total_street_retail_usd': str(total_retail_val),
            'total_retail_valuation_usd': str(retail_ref_bcv_val),
            'total_retail_iva_16_usd': str(retail_calc['iva_usd']),
            'total_retail_with_iva_usd': str(retail_calc['total_with_iva_usd']),
            'total_retail_valuation_ves': str(retail_calc['base_ves']),
            'total_retail_iva_16_ves': str(retail_calc['iva_ves']),
            'total_retail_with_iva_ves': str(retail_calc['total_with_iva_ves']),
        },
        'items': rows,
    }


def _build_sales_report_data(request, partner: User | None) -> dict:
    items_qs = SaleItem.objects.select_related('sale', 'product', 'product_owner').all()
    if partner is not None:
        items_qs = items_qs.filter(product_owner=partner)
    elif request.query_params.get('partner_code') or request.query_params.get('owner_id'):
        items_qs = items_qs.none()

    status_filter = request.query_params.get('status', 'CONFIRMED').upper()
    if status_filter == 'CONFIRMED':
        items_qs = items_qs.filter(
            sale__status__in=[Sale.Status.PAID, Sale.Status.SHIPPED, Sale.Status.DELIVERED]
        )
    elif status_filter != 'ALL':
        items_qs = items_qs.filter(sale__status=status_filter)

    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    if start_date:
        items_qs = items_qs.filter(sale__created_at__date__gte=start_date)
    if end_date:
        items_qs = items_qs.filter(sale__created_at__date__lte=end_date)

    rows = []
    sale_ids = set()
    units_sold = 0
    total_revenue = Decimal('0.00')
    total_cost = Decimal('0.00')

    for item in items_qs.order_by('-sale__created_at', '-id'):
        sale_ids.add(item.sale_id)
        line_cost = (item.unit_cost_usd * item.quantity).quantize(Decimal('0.01'))
        line_profit = (item.line_total_usd - line_cost).quantize(Decimal('0.01'))
        units_sold += item.quantity
        total_revenue += item.line_total_usd
        total_cost += line_cost
        rows.append(
            {
                'sale_id': item.sale_id,
                'order_number': item.sale.order_number,
                'sale_date': timezone.localtime(item.sale.created_at).strftime('%Y-%m-%d %H:%M'),
                'channel': item.sale.get_channel_display(),
                'status': item.sale.get_status_display(),
                'customer_name': item.sale.customer_name,
                'product_reference': item.product_reference,
                'product_name': item.product_name,
                'partner_code': item.partner_code,
                'quantity': item.quantity,
                'unit_price_usd': str(item.unit_price_usd),
                'line_total_usd': str(item.line_total_usd),
                'unit_cost_usd': str(item.unit_cost_usd),
                'line_cost_usd': str(line_cost),
                'gross_profit_usd': str(line_profit),
            }
        )

    gross_profit = (total_revenue - total_cost).quantize(Decimal('0.01'))
    active_rate = get_active_exchange_rate()
    iva_pct = get_iva_rate_percent()
    igtf_pct = get_igtf_rate_percent()
    rev_calc = calculate_iva_and_ves(total_revenue, rate=active_rate, iva_percent=iva_pct)

    # IGTF proporcional cuando la venta recibió pagos en divisas
    total_igtf_usd = Decimal('0.00')
    seen_sales = {}
    for item in items_qs:
        seen_sales.setdefault(item.sale_id, item.sale)
    if partner is None:
        total_igtf_usd = sum(
            (s.igtf_usd for s in seen_sales.values()), Decimal('0.00')
        ).quantize(Decimal('0.01'))
    else:
        for sid, s in seen_sales.items():
            if s.igtf_usd > 0 and s.total_usd > 0:
                partner_share = sum(
                    (Decimal(r['line_total_usd']) for r in rows if r['sale_id'] == sid),
                    Decimal('0.00'),
                )
                total_igtf_usd += (s.igtf_usd * (partner_share / s.total_usd)).quantize(Decimal('0.01'))
    total_igtf_usd = total_igtf_usd.quantize(Decimal('0.01'))
    total_with_iva_and_igtf_usd = (rev_calc['total_with_iva_usd'] + total_igtf_usd).quantize(
        Decimal('0.01')
    )

    return {
        'generated_at': timezone.localtime().strftime('%Y-%m-%d %H:%M:%S'),
        'exchange_rate_ves_per_usd': str(active_rate),
        'iva_rate_percent': str(iva_pct),
        'igtf_rate_percent': str(igtf_pct),
        'filters': {
            'status': status_filter,
            'start_date': start_date or '',
            'end_date': end_date or '',
        },
        'partner': (
            {
                'id': partner.id,
                'name': partner.display_name,
                'partner_code': partner.partner_code or '',
                'email': partner.email,
            }
            if partner
            else None
        ),
        'summary': {
            'orders_count': len(sale_ids),
            'lines_count': len(rows),
            'units_sold': units_sold,
            'total_revenue_usd': str(total_revenue),
            'total_iva_16_usd': str(rev_calc['iva_usd']),
            'total_with_iva_usd': str(rev_calc['total_with_iva_usd']),
            'total_igtf_3_usd': str(total_igtf_usd),
            'total_igtf_3_ves': str(to_ves(total_igtf_usd, active_rate)),
            'total_with_iva_and_igtf_usd': str(total_with_iva_and_igtf_usd),
            'total_with_iva_and_igtf_ves': str(to_ves(total_with_iva_and_igtf_usd, active_rate)),
            'total_revenue_ves': str(rev_calc['base_ves']),
            'total_iva_16_ves': str(rev_calc['iva_ves']),
            'total_with_iva_ves': str(rev_calc['total_with_iva_ves']),
            'total_cost_usd': str(total_cost),
            'total_cost_ves': str(to_ves(total_cost, active_rate)),
            'total_gross_profit_usd': str(gross_profit),
            'total_gross_profit_ves': str(to_ves(gross_profit, active_rate)),
        },
        'items': rows,
    }


def _render_printable_html(*, title: str, subtitle: str, summary_cards: list[tuple[str, str]], headers: list[str], table_rows: list[list[str]], generated_at: str) -> str:
    cards_html = ''.join(
        f'<div class="card"><div class="card-label">{escape(lbl)}</div><div class="card-val">{escape(val)}</div></div>'
        for lbl, val in summary_cards
    )
    ths = ''.join(f'<th>{escape(h)}</th>' for h in headers)
    trs = ''.join(
        '<tr>' + ''.join(f'<td>{escape(str(cell))}</td>' for cell in row) + '</tr>'
        for row in table_rows
    ) or f'<tr><td colspan="{len(headers)}" class="empty">Sin registros para los filtros seleccionados.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escape(title)} — Northline Auto Parts</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: Arial, Helvetica, sans-serif; color: #0B1F3A; margin: 0; padding: 24px; background: #fff; }}
    .topbar {{ background: #0B1F3A; color: #fff; padding: 16px 20px; border-radius: 6px; display: flex; justify-content: space-between; align-items: center; gap: 16px; }}
    .brand {{ font-size: 18px; font-weight: 700; letter-spacing: 0.5px; }}
    .subtitle {{ color: #C0C5CE; font-size: 13px; margin-top: 4px; }}
    .btn-print {{ background: #C8102E; color: #fff; border: none; padding: 10px 16px; border-radius: 5px; font-weight: 700; cursor: pointer; font-size: 13px; }}
    .meta {{ margin: 14px 0 18px; font-size: 12px; color: #475569; }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin-bottom: 20px; }}
    .card {{ border: 1px solid #C0C5CE; border-radius: 6px; padding: 12px 14px; background: #F8FAFC; }}
    .card-label {{ font-size: 11px; text-transform: uppercase; color: #475569; font-weight: 700; }}
    .card-val {{ font-size: 18px; font-weight: 700; color: #0B1F3A; margin-top: 4px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
    th {{ background: #0B1F3A; color: #fff; text-align: left; padding: 9px 10px; font-weight: 700; }}
    td {{ border-bottom: 1px solid #E2E8F0; padding: 8px 10px; vertical-align: top; }}
    tr:nth-child(even) td {{ background: #F8FAFC; }}
    .empty {{ text-align: center; padding: 24px; color: #64748B; }}
    @media print {{
      body {{ padding: 0; }}
      .no-print {{ display: none !important; }}
      .topbar {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
      th {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    }}
  </style>
</head>
<body>
  <div class="topbar">
    <div>
      <div class="brand">NORTHLINE AUTO PARTS · {escape(title)}</div>
      <div class="subtitle">{escape(subtitle)}</div>
    </div>
    <button class="btn-print no-print" onclick="window.print()">Imprimir / Guardar PDF</button>
  </div>
  <div class="meta">Generado: {escape(generated_at)} · northlineautoparts.com</div>
  <div class="cards">{cards_html}</div>
  <table>
    <thead><tr>{ths}</tr></thead>
    <tbody>{trs}</tbody>
  </table>
</body>
</html>"""


class PartnerInventoryReportView(APIView):
    permission_classes = [IsPartnerOrManagement]

    def get(self, request):
        partner = _resolve_partner_scope(request)
        data = _build_inventory_report_data(request, partner)
        return Response(data, status=status.HTTP_200_OK)


class PartnerInventoryPrintView(APIView):
    permission_classes = [IsPartnerOrManagement]

    def get(self, request):
        partner = _resolve_partner_scope(request)
        data = _build_inventory_report_data(request, partner)
        partner_info = data['partner']
        subtitle = (
            f"Socio: {partner_info['name']} · Código SKU: {partner_info['partner_code'] or 'N/A'}"
            if partner_info
            else 'Consolidado General de Inventario'
        )
        s = data['summary']
        summary_cards = [
            ('SKUs Activos', str(s['total_skus'])),
            ('Unidades en Stock', str(s['total_units'])),
            ('Costo Total (USD)', f"${s['total_cost_valuation_usd']}"),
            ('Venta Base ($ REF BCV)', f"${s['total_retail_valuation_usd']}"),
            (f"IVA ({data['iva_rate_percent']}%)", f"${s['total_retail_iva_16_usd']}"),
            ('Venta + IVA ($ REF BCV)', f"${s['total_retail_with_iva_usd']}"),
            (f"Total en Bs. ({data['exchange_rate_ves_per_usd']})", f"Bs. {s['total_retail_with_iva_ves']}"),
        ]
        headers = [
            'SKU',
            'Repuesto',
            'Marca',
            'Categoría',
            'Stock',
            'Ubicación',
            'Costo USD',
            'Precio USD',
            'Valuación Costo',
        ]
        rows = [
            [
                r['reference'],
                r['name'],
                r['brand'],
                r['category'],
                r['stock_quantity'],
                r['warehouse_location'] or '-',
                f"${r['cost_usd']}",
                f"${r['price_usd']}",
                f"${r['stock_cost_valuation_usd']}",
            ]
            for r in data['items']
        ]
        html = _render_printable_html(
            title='Reporte de Inventario',
            subtitle=subtitle,
            summary_cards=summary_cards,
            headers=headers,
            table_rows=rows,
            generated_at=data['generated_at'],
        )
        return HttpResponse(html, content_type='text/html; charset=utf-8')


class PartnerInventoryPdfView(APIView):
    permission_classes = [IsPartnerOrManagement]

    def get(self, request):
        partner = _resolve_partner_scope(request)
        qs = Product.objects.filter(is_active=True)
        if partner is not None:
            qs = qs.filter(owner=partner)
            subtitle = f'Propietario: {partner.display_name} · Código SKU: {partner.partner_code or "N/A"}'
        elif request.query_params.get('partner_code') or request.query_params.get('owner_id'):
            qs = qs.none()
            subtitle = 'Sin coincidencias para el socio consultado'
        else:
            subtitle = 'Consolidado General de Inventario'
        pdf_bytes = build_inventory_pdf(
            products_qs=qs,
            title='Reporte de Inventario',
            subtitle=subtitle,
            include_costs=True,
        )
        resp = HttpResponse(pdf_bytes, content_type='application/pdf')
        resp['Content-Disposition'] = 'attachment; filename="reporte_inventario_northline.pdf"'
        return resp


class PartnerSalesReportView(APIView):
    permission_classes = [IsPartnerOrManagement]

    def get(self, request):
        partner = _resolve_partner_scope(request)
        data = _build_sales_report_data(request, partner)
        return Response(data, status=status.HTTP_200_OK)


class PartnerSalesPrintView(APIView):
    permission_classes = [IsPartnerOrManagement]

    def get(self, request):
        partner = _resolve_partner_scope(request)
        data = _build_sales_report_data(request, partner)
        partner_info = data['partner']
        subtitle = (
            f"Socio: {partner_info['name']} · Código SKU: {partner_info['partner_code'] or 'N/A'}"
            if partner_info
            else 'Consolidado General de Ventas por Ítem'
        )
        s = data['summary']
        summary_cards = [
            ('Órdenes', str(s['orders_count'])),
            ('Unidades Vendidas', str(s['units_sold'])),
            ('Ingresos Base ($ REF BCV)', f"${s['total_revenue_usd']}"),
            (f"IVA ({data['iva_rate_percent']}%)", f"${s['total_iva_16_usd']}"),
            (f"IGTF Divisas ({data.get('igtf_rate_percent', '3.00')}%)", f"${s.get('total_igtf_3_usd', '0.00')}"),
            ('Total c/ IVA ($ REF BCV)', f"${s['total_with_iva_usd']}"),
            (f"Conversión Total Bs. ({data['exchange_rate_ves_per_usd']})", f"Bs. {s['total_with_iva_ves']}"),
            ('Utilidad Bruta (USD)', f"${s['total_gross_profit_usd']}"),
        ]
        headers = [
            'Fecha',
            'N° Pedido',
            'Estado',
            'Cliente',
            'SKU',
            'Repuesto',
            'Cant.',
            'P. Unit.',
            'Venta USD',
            'Utilidad USD',
        ]
        rows = [
            [
                r['sale_date'],
                r['order_number'],
                r['status'],
                r['customer_name'],
                r['product_reference'],
                r['product_name'],
                r['quantity'],
                f"${r['unit_price_usd']}",
                f"${r['line_total_usd']}",
                f"${r['gross_profit_usd']}",
            ]
            for r in data['items']
        ]
        html = _render_printable_html(
            title='Reporte de Ventas por Socio',
            subtitle=subtitle,
            summary_cards=summary_cards,
            headers=headers,
            table_rows=rows,
            generated_at=data['generated_at'],
        )
        return HttpResponse(html, content_type='text/html; charset=utf-8')
