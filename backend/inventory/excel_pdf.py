from decimal import Decimal, InvalidOperation
import io
import re
import unicodedata
from xml.sax.saxutils import escape
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from accounts.models import User
from accounting.services import (
    apply_bcv_gap,
    calculate_iva_and_ves,
    get_active_exchange_rate,
    get_bcv_gap_percent,
    get_iva_rate_percent,
)
from .models import Brand, Category, InventoryMovement, Product
from .oem_catalog import lookup_oem_compatibility, remember_product_fitment


EXCEL_COLUMNS = [
    {
        'key': 'codigo_tienda_sku',
        'label': 'SKU Tienda (Opcional)',
        'group': '1. IDENTIFICACIÓN Y CÓDIGOS',
        'group_color': '0B1F3A',
        'width': 22,
        'align': 'center',
        'num_format': '@',
    },
    {
        'key': 'codigo_oem',
        'label': 'Código OEM Principal',
        'group': '1. IDENTIFICACIÓN Y CÓDIGOS',
        'group_color': '0B1F3A',
        'width': 20,
        'align': 'center',
        'num_format': '@',
    },
    {
        'key': 'codigo_oem_alternativos',
        'label': 'OEM Alternativos (Opcional)',
        'group': '1. IDENTIFICACIÓN Y CÓDIGOS',
        'group_color': '0B1F3A',
        'width': 28,
        'align': 'left',
        'num_format': '@',
    },
    {
        'key': 'nombre',
        'label': '* Nombre del Repuesto',
        'group': '2. DESCRIPCIÓN Y CLASIFICACIÓN',
        'group_color': '1E3A5F',
        'width': 34,
        'align': 'left',
    },
    {
        'key': 'compatibilidad',
        'label': 'Compatibilidad / Modelos',
        'group': '2. DESCRIPCIÓN Y CLASIFICACIÓN',
        'group_color': '1E3A5F',
        'width': 34,
        'align': 'left',
    },
    {
        'key': 'vehiculos_compatibles',
        'label': 'Vehículos Compatibles (Opcional)',
        'group': '2. DESCRIPCIÓN Y CLASIFICACIÓN',
        'group_color': '1E3A5F',
        'width': 44,
        'align': 'left',
    },
    {
        'key': 'marca',
        'label': '* Marca',
        'group': '2. DESCRIPCIÓN Y CLASIFICACIÓN',
        'group_color': '1E3A5F',
        'width': 22,
        'align': 'center',
    },
    {
        'key': 'categoria',
        'label': '* Categoría',
        'group': '2. DESCRIPCIÓN Y CLASIFICACIÓN',
        'group_color': '1E3A5F',
        'width': 22,
        'align': 'center',
    },
    {
        'key': 'gama',
        'label': 'Gama / Nivel',
        'group': '2. DESCRIPCIÓN Y CLASIFICACIÓN',
        'group_color': '1E3A5F',
        'width': 15,
        'align': 'center',
    },
    {
        'key': 'costo_usd',
        'label': 'Costo (USD)',
        'group': '3. COSTO Y PRECIO EN USD (PAGO DIVISA)',
        'group_color': '14532D',
        'width': 16,
        'align': 'right',
        'num_format': '$#,##0.00',
    },
    {
        'key': 'precio_usd',
        'label': '* Precio Base en USD',
        'group': '3. COSTO Y PRECIO EN USD (PAGO DIVISA)',
        'group_color': '14532D',
        'width': 24,
        'align': 'right',
        'num_format': '$#,##0.00',
    },
    {
        'key': 'stock',
        'label': 'Stock Actual',
        'group': '4. STOCK, ALMACÉN Y PUBLICACIÓN',
        'group_color': '991B1B',
        'width': 13,
        'align': 'center',
        'num_format': '#,##0',
    },
    {
        'key': 'stock_minimo',
        'label': 'Stock Mínimo',
        'group': '4. STOCK, ALMACÉN Y PUBLICACIÓN',
        'group_color': '991B1B',
        'width': 14,
        'align': 'center',
        'num_format': '#,##0',
    },
    {
        'key': 'ubicacion',
        'label': 'Ubicación',
        'group': '4. STOCK, ALMACÉN Y PUBLICACIÓN',
        'group_color': '991B1B',
        'width': 16,
        'align': 'center',
    },
    {
        'key': 'publicado',
        'label': 'Publicado',
        'group': '4. STOCK, ALMACÉN Y PUBLICACIÓN',
        'group_color': '991B1B',
        'width': 12,
        'align': 'center',
    },
]

OWNER_COLUMN_SPEC = {
    'key': 'codigo_propietario',
    'label': 'Cód. Propietario (Opcional)',
    'group': '4. STOCK, ALMACÉN Y PUBLICACIÓN',
    'group_color': '991B1B',
    'width': 22,
    'align': 'center',
    'num_format': '@',
}

FORMULA_COLUMNS_SPEC = [
    {
        'key': '_calc_ref_bcv_usd',
        'label': 'Precio Base ($ REF BCV)',
        'group': '5. CÁLCULO AUTOMÁTICO (SOLO LECTURA)',
        'group_color': '475569',
        'width': 22,
        'align': 'right',
        'num_format': '$#,##0.00',
    },
    {
        'key': '_calc_iva_usd',
        'label': 'IVA 16% ($ REF BCV)',
        'group': '5. CÁLCULO AUTOMÁTICO (SOLO LECTURA)',
        'group_color': '475569',
        'width': 19,
        'align': 'right',
        'num_format': '$#,##0.00',
    },
    {
        'key': '_calc_total_iva_usd',
        'label': 'Total c/ IVA ($ REF BCV)',
        'group': '5. CÁLCULO AUTOMÁTICO (SOLO LECTURA)',
        'group_color': '475569',
        'width': 22,
        'align': 'right',
        'num_format': '$#,##0.00',
    },
    {
        'key': '_calc_total_ves',
        'label': 'Total en Bs. (Tasa BCV)',
        'group': '5. CÁLCULO AUTOMÁTICO (SOLO LECTURA)',
        'group_color': '475569',
        'width': 22,
        'align': 'right',
        'num_format': '"Bs. "#,##0.00',
    },
]


def _normalize_header_token(raw: str) -> str:
    text = unicodedata.normalize('NFKD', str(raw or ''))
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().strip().lstrip('*').strip()
    text = re.sub(r'\s+', ' ', text)
    return text


_EXCEL_HEADER_ALIASES = {
    'codigo_tienda_sku': 'codigo_tienda_sku',
    'sku tienda (opcional)': 'codigo_tienda_sku',
    'sku tienda': 'codigo_tienda_sku',
    'codigo_oem': 'codigo_oem',
    'codigo oem principal': 'codigo_oem',
    'codigo oem': 'codigo_oem',
    'codigo_oem_alternativos': 'codigo_oem_alternativos',
    'oem alternativos (opcional)': 'codigo_oem_alternativos',
    'oem alternativos': 'codigo_oem_alternativos',
    'nombre': 'nombre',
    'nombre del repuesto': 'nombre',
    'compatibilidad': 'compatibilidad',
    'compatibilidad / modelos': 'compatibilidad',
    'vehiculos_compatibles': 'vehiculos_compatibles',
    'vehiculos compatibles (opcional)': 'vehiculos_compatibles',
    'vehiculos compatibles': 'vehiculos_compatibles',
    'marca': 'marca',
    'marca(s)': 'marca',
    'categoria': 'categoria',
    'gama': 'gama',
    'gama / nivel': 'gama',
    'costo_usd': 'costo_usd',
    'costo (usd)': 'costo_usd',
    'precio_usd': 'precio_usd',
    'precio base en usd': 'precio_usd',
    'precio base ($ ref bcv)': 'precio_usd',
    'precio base': 'precio_usd',
    'stock': 'stock',
    'stock actual': 'stock',
    'stock_minimo': 'stock_minimo',
    'stock minimo': 'stock_minimo',
    'ubicacion': 'ubicacion',
    'publicado': 'publicado',
    'codigo_propietario': 'codigo_propietario',
    'cod. propietario (opcional)': 'codigo_propietario',
    'cod propietario': 'codigo_propietario',
    'codigo propietario': 'codigo_propietario',
}


def build_inventory_excel_template(
    *,
    user: User,
    include_owner_column: bool = False,
    existing_products=None,
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = 'Inventario'
    ws.views.sheetView[0].showGridLines = True

    active_rate = float(get_active_exchange_rate())
    iva_pct = float(get_iva_rate_percent())
    gap_pct = float(get_bcv_gap_percent())
    generated_str = timezone.localtime().strftime('%Y-%m-%d %H:%M')

    import_cols = list(EXCEL_COLUMNS)
    if include_owner_column:
        import_cols.append(OWNER_COLUMN_SPEC)
    all_cols = import_cols + FORMULA_COLUMNS_SPEC
    total_cols = len(all_cols)
    last_col_letter = get_column_letter(total_cols)

    col_pos = {spec['key']: idx for idx, spec in enumerate(all_cols, start=1)}
    col_letter_map = {key: get_column_letter(idx) for key, idx in col_pos.items()}

    thin_side = Side(style='thin', color='CBD5E1')
    med_crimson = Side(style='medium', color='C8102E')
    med_navy = Side(style='medium', color='0B1F3A')
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    navy_fill = PatternFill(start_color='0B1F3A', end_color='0B1F3A', fill_type='solid')
    subbanner_fill = PatternFill(start_color='F1F5F9', end_color='F1F5F9', fill_type='solid')
    header_fill = PatternFill(start_color='0F294A', end_color='0F294A', fill_type='solid')
    formula_header_fill = PatternFill(start_color='334155', end_color='334155', fill_type='solid')
    formula_cell_fill = PatternFill(start_color='F8FAFC', end_color='F8FAFC', fill_type='solid')
    zebra_fill = PatternFill(start_color='F8FAFC', end_color='F8FAFC', fill_type='solid')
    white_fill = PatternFill(start_color='FFFFFF', end_color='FFFFFF', fill_type='solid')

    # Fila 1: Banner principal Northline
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=total_cols)
    banner_cell = ws.cell(
        row=1,
        column=1,
        value='NORTHLINE AUTO PARTS · PLANTILLA MAESTRA DE INVENTARIO',
    )
    banner_cell.fill = navy_fill
    banner_cell.font = Font(name='Calibri', size=14, bold=True, color='FFFFFF')
    banner_cell.alignment = Alignment(horizontal='left', vertical='center', indent=1)
    ws.row_dimensions[1].height = 30

    # Fila 2: Barra contextual dividida con usuario, BCV e IVA
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=total_cols)
    owner_badge = user.partner_code or 'Casa Matriz'
    info_cell = ws.cell(
        row=2,
        column=1,
        value=(
            f'Usuario: {user.display_name} ({owner_badge})   |   '
            f'Tasa BCV: {active_rate:,.4f} Bs/USD   |   '
            f'Brecha Divisa vs BCV: {gap_pct:.2f}%   |   '
            f'IVA: {iva_pct:.2f}%   |   '
            f'Ingresa costos y precios en USD (Pago Divisa) · La sección 5 calcula $ REF BCV + IVA + Bs.'
        ),
    )
    info_cell.fill = subbanner_fill
    info_cell.font = Font(name='Calibri', size=9.5, bold=True, color='0B1F3A')
    info_cell.alignment = Alignment(horizontal='left', vertical='center', indent=1)
    for c_idx in range(1, total_cols + 1):
        ws.cell(row=2, column=c_idx).border = Border(bottom=med_crimson)
    ws.row_dimensions[2].height = 22

    # Fila 3: Super-encabezados por bloque (divide visualmente las secciones)
    start_idx = 1
    while start_idx <= total_cols:
        grp_name = all_cols[start_idx - 1]['group']
        grp_color = all_cols[start_idx - 1]['group_color']
        end_idx = start_idx
        while end_idx + 1 <= total_cols and all_cols[end_idx]['group'] == grp_name:
            end_idx += 1
        if end_idx > start_idx:
            ws.merge_cells(start_row=3, start_column=start_idx, end_row=3, end_column=end_idx)
        grp_cell = ws.cell(row=3, column=start_idx, value=grp_name)
        grp_cell.fill = PatternFill(start_color=grp_color, end_color=grp_color, fill_type='solid')
        grp_cell.font = Font(name='Calibri', size=9.5, bold=True, color='FFFFFF')
        grp_cell.alignment = Alignment(horizontal='center', vertical='center')
        for c_idx in range(start_idx, end_idx + 1):
            ws.cell(row=3, column=c_idx).border = Border(
                left=Side(style='thin', color='FFFFFF'),
                right=Side(style='thin', color='FFFFFF'),
                top=thin_side,
                bottom=thin_side,
            )
        start_idx = end_idx + 1
    ws.row_dimensions[3].height = 22

    # Fila 4: Encabezados de columnas
    ws.row_dimensions[4].height = 28
    for col_idx, spec in enumerate(all_cols, start=1):
        is_formula = spec['key'].startswith('_calc_')
        cell = ws.cell(row=4, column=col_idx, value=spec['label'])
        cell.fill = formula_header_fill if is_formula else header_fill
        cell.font = Font(name='Calibri', size=10, bold=True, color='FFFFFF')
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=med_navy)
        ws.column_dimensions[get_column_letter(col_idx)].width = spec['width']

    ws.freeze_panes = 'A5'
    ws.auto_filter.ref = f'A4:{last_col_letter}4'

    # Carga productos existentes (Exportar Excel) o deja área formateada limpia para llenar
    data_start_row = 5
    products_list = list(existing_products) if existing_products else []
    styled_rows_count = max(len(products_list) + 30, 80)

    price_col_ltr = col_letter_map['precio_usd']
    ref_bcv_col_ltr = col_letter_map['_calc_ref_bcv_usd']
    iva_col_ltr = col_letter_map['_calc_iva_usd']
    tot_usd_col_ltr = col_letter_map['_calc_total_iva_usd']

    for offset in range(styled_rows_count):
        row_num = data_start_row + offset
        ws.row_dimensions[row_num].height = 21
        prod = products_list[offset] if offset < len(products_list) else None
        row_fill = zebra_fill if offset % 2 == 1 else white_fill

        values_by_key = {}
        if prod is not None:
            values_by_key = {
                'codigo_tienda_sku': prod.store_sku or prod.reference,
                'codigo_oem': prod.oem_code or None,
                'codigo_oem_alternativos': prod.alt_oem_codes or None,
                'nombre': prod.name,
                'compatibilidad': prod.subtitle,
                'vehiculos_compatibles': prod.compatible_vehicles or None,
                'marca': ', '.join(prod.brand_names) or prod.brand.name,
                'categoria': prod.category.name,
                'gama': prod.tier,
                'costo_usd': float(prod.cost_usd),
                'precio_usd': float(prod.price_usd),
                'stock': int(prod.stock_quantity),
                'stock_minimo': int(prod.min_stock_alert),
                'ubicacion': prod.warehouse_location or None,
                'publicado': 'SI' if prod.is_active else 'NO',
                'codigo_propietario': prod.partner_code or None,
            }

        for col_idx, spec in enumerate(all_cols, start=1):
            key = spec['key']
            if key == '_calc_ref_bcv_usd':
                val = f"=IF({price_col_ltr}{row_num}=\"\",\"\",ROUND({price_col_ltr}{row_num}*(1+'Resumen BCV e IVA'!$B$6),2))"
            elif key == '_calc_iva_usd':
                val = f"=IF({price_col_ltr}{row_num}=\"\",\"\",ROUND({ref_bcv_col_ltr}{row_num}*'Resumen BCV e IVA'!$B$5,2))"
            elif key == '_calc_total_iva_usd':
                val = f"=IF({price_col_ltr}{row_num}=\"\",\"\",ROUND({ref_bcv_col_ltr}{row_num}+{iva_col_ltr}{row_num},2))"
            elif key == '_calc_total_ves':
                val = f"=IF({price_col_ltr}{row_num}=\"\",\"\",ROUND({tot_usd_col_ltr}{row_num}*'Resumen BCV e IVA'!$B$4,2))"
            else:
                val = values_by_key.get(key)

            cell = ws.cell(row=row_num, column=col_idx, value=val)
            is_formula = key.startswith('_calc_')
            cell.fill = formula_cell_fill if is_formula else row_fill
            cell.font = Font(
                name='Calibri',
                size=10,
                bold=(key == '_calc_total_ves'),
                color='475569' if is_formula else '0B1F3A',
            )
            cell.alignment = Alignment(
                horizontal=spec.get('align', 'left'),
                vertical='center',
                wrap_text=(spec.get('align') == 'left'),
            )
            cell.border = cell_border
            if spec.get('num_format'):
                cell.number_format = spec['num_format']

    # Datos para listas desplegables y hoja de catálogo
    brands_qs = list(Brand.objects.order_by('display_order', 'name'))
    categories_qs = list(Category.objects.order_by('display_order', 'name'))
    brands = [b.name for b in brands_qs]
    categories = [c.name for c in categories_qs]
    owners_qs = (
        sorted(
            [
                u
                for u in User.objects.filter(is_active=True)
                .exclude(partner_code__isnull=True)
                .exclude(partner_code='')
                if u.has_role(User.Role.OWNER, User.Role.SOCIO)
            ],
            key=lambda u: u.partner_code or '',
        )
        if include_owner_column
        else []
    )
    owner_codes = [u.partner_code for u in owners_qs]

    # Hoja 2: Resumen BCV e IVA (fórmulas conectadas en tiempo real con Inventario)
    ws_sum = wb.create_sheet(title='Resumen BCV e IVA')
    ws_sum.views.sheetView[0].showGridLines = True
    ws_sum.column_dimensions['A'].width = 36
    ws_sum.column_dimensions['B'].width = 24
    ws_sum.column_dimensions['C'].width = 24
    ws_sum.column_dimensions['D'].width = 40

    ws_sum.merge_cells('A1:D1')
    sum_banner = ws_sum.cell(row=1, column=1, value='NORTHLINE AUTO PARTS · RESUMEN FINANCIERO BCV + IVA')
    sum_banner.fill = navy_fill
    sum_banner.font = Font(name='Calibri', size=13, bold=True, color='FFFFFF')
    sum_banner.alignment = Alignment(horizontal='left', vertical='center', indent=1)
    ws_sum.row_dimensions[1].height = 28

    ws_sum.merge_cells('A2:D2')
    sum_sub = ws_sum.cell(
        row=2,
        column=1,
        value='Los totales de esta hoja se calculan automáticamente al cargar o modificar filas en "Inventario".',
    )
    sum_sub.fill = subbanner_fill
    sum_sub.font = Font(name='Calibri', size=9.5, italic=True, color='475569')
    sum_sub.alignment = Alignment(horizontal='left', vertical='center', indent=1)
    ws_sum.row_dimensions[2].height = 20

    config_rows = [
        (4, 'Tasa BCV Vigente (Bs. por 1 USD)', active_rate, '#,##0.0000'),
        (5, 'Porcentaje de IVA Aplicado', iva_pct / 100.0, '0.00%'),
        (6, 'Brecha Pago Divisa vs BCV (%)', gap_pct / 100.0, '0.00%'),
        (7, 'Usuario / Código Asignado', f'{user.display_name} ({owner_badge})', '@'),
        (8, 'Fecha de Descarga', generated_str, '@'),
    ]
    for r_idx, lbl, val, num_fmt in config_rows:
        ws_sum.row_dimensions[r_idx].height = 21
        c1 = ws_sum.cell(row=r_idx, column=1, value=lbl)
        c1.fill = subbanner_fill
        c1.font = Font(name='Calibri', size=10, bold=True, color='0B1F3A')
        c1.border = cell_border
        c2 = ws_sum.cell(row=r_idx, column=2, value=val)
        c2.fill = white_fill
        c2.font = Font(name='Calibri', size=10.5, bold=True, color='C8102E' if r_idx in (4, 5, 6) else '0B1F3A')
        c2.alignment = Alignment(horizontal='right' if isinstance(val, float) else 'left', vertical='center')
        c2.number_format = num_fmt
        c2.border = cell_border

    ws_sum.merge_cells('A10:D10')
    sec_title = ws_sum.cell(row=10, column=1, value='PROYECCIÓN DEL INVENTARIO EN INVENTARIO!5:500')
    sec_title.fill = navy_fill
    sec_title.font = Font(name='Calibri', size=10.5, bold=True, color='FFFFFF')
    sec_title.alignment = Alignment(horizontal='left', vertical='center', indent=1)
    ws_sum.row_dimensions[10].height = 24

    sum_headers = ['Indicador', 'Valor / USD', 'Conversión en Bs. (BCV)', 'Detalle']
    ws_sum.row_dimensions[11].height = 24
    for c_idx, h_text in enumerate(sum_headers, start=1):
        hc = ws_sum.cell(row=11, column=c_idx, value=h_text)
        hc.fill = header_fill
        hc.font = Font(name='Calibri', size=10, bold=True, color='FFFFFF')
        hc.alignment = Alignment(horizontal='center' if c_idx in (2, 3) else 'left', vertical='center')
        hc.border = cell_border

    name_ltr = col_letter_map['nombre']
    cost_ltr = col_letter_map['costo_usd']
    stock_ltr = col_letter_map['stock']
    kpi_rows = [
        (12, 'Total Repuestos Cargados (SKUs)', f'=COUNTA(Inventario!{name_ltr}5:{name_ltr}500)', '#,##0', '-', '@', 'Filas con nombre completado'),
        (13, 'Unidades Totales en Stock', f'=SUM(Inventario!{stock_ltr}5:{stock_ltr}500)', '#,##0', '-', '@', 'Suma de cantidades en inventario'),
        (14, 'Valuación Costo Total (USD)', f'=SUMPRODUCT(Inventario!{cost_ltr}5:{cost_ltr}500,Inventario!{stock_ltr}5:{stock_ltr}500)', '$#,##0.00', '=ROUND(B14*$B$4,2)', '"Bs. "#,##0.00', 'Costo × Unidades'),
        (15, 'Valuación Venta Base (Pago Divisa USD)', f'=SUMPRODUCT(Inventario!{price_col_ltr}5:{price_col_ltr}500,Inventario!{stock_ltr}5:{stock_ltr}500)', '$#,##0.00', '-', '@', 'Precio base en USD × Unidades'),
        (16, f'Valuación Venta ($ REF BCV +{gap_pct:.2f}%)', '=ROUND(B15*(1+$B$6),2)', '$#,##0.00', '=ROUND(B16*$B$4,2)', '"Bs. "#,##0.00', 'Precio REF BCV aplicando brecha manual'),
        (17, f'IVA Proyectado ({iva_pct:.0f}%)', '=ROUND(B16*$B$5,2)', '$#,##0.00', '=ROUND(B17*$B$4,2)', '"Bs. "#,##0.00', 'IVA calculado sobre total REF BCV'),
        (18, 'Total Venta + IVA ($ REF BCV / Bs.)', '=ROUND(B16+B17,2)', '$#,##0.00', '=ROUND(B18*$B$4,2)', '"Bs. "#,##0.00', 'Total general con IVA a tasa BCV'),
    ]
    for r_idx, lbl, f_usd, fmt_usd, f_ves, fmt_ves, desc in kpi_rows:
        ws_sum.row_dimensions[r_idx].height = 22
        is_total = r_idx == 18
        r_fill = PatternFill(start_color='FEF2F2', end_color='FEF2F2', fill_type='solid') if is_total else (zebra_fill if r_idx % 2 == 0 else white_fill)
        cells_spec = [
            (1, lbl, '@', 'left'),
            (2, f_usd, fmt_usd, 'right'),
            (3, f_ves, fmt_ves, 'right'),
            (4, desc, '@', 'left'),
        ]
        for c_idx, val, nfmt, aln in cells_spec:
            c = ws_sum.cell(row=r_idx, column=c_idx, value=val)
            c.fill = r_fill
            c.font = Font(
                name='Calibri',
                size=10,
                bold=(is_total or c_idx in (1, 2, 3)),
                color='C8102E' if (is_total and c_idx in (2, 3)) else '0B1F3A',
            )
            c.alignment = Alignment(horizontal=aln, vertical='center')
            c.number_format = nfmt
            c.border = cell_border

    # Hoja 3: Catálogo y Socios (tablas divididas lado a lado)
    ws_cat = wb.create_sheet(title='Catálogo y Socios')
    ws_cat.views.sheetView[0].showGridLines = True
    ws_cat.merge_cells('A1:N1')
    cat_banner = ws_cat.cell(row=1, column=1, value='CATÁLOGOS ACTIVOS Y CÓDIGOS VÁLIDOS PARA LA PLANTILLA')
    cat_banner.fill = navy_fill
    cat_banner.font = Font(name='Calibri', size=12, bold=True, color='FFFFFF')
    cat_banner.alignment = Alignment(horizontal='left', vertical='center', indent=1)
    ws_cat.row_dimensions[1].height = 26

    def _write_ref_table(start_col: int, title: str, col_headers: list[tuple[str, int]], rows_data: list[list]):
        end_col = start_col + len(col_headers) - 1
        ws_cat.merge_cells(start_row=3, start_column=start_col, end_row=3, end_column=end_col)
        t_cell = ws_cat.cell(row=3, column=start_col, value=title)
        t_cell.fill = navy_fill
        t_cell.font = Font(name='Calibri', size=10, bold=True, color='FFFFFF')
        t_cell.alignment = Alignment(horizontal='center', vertical='center')

        for offset, (h_label, width) in enumerate(col_headers):
            c_idx = start_col + offset
            hc = ws_cat.cell(row=4, column=c_idx, value=h_label)
            hc.fill = header_fill
            hc.font = Font(name='Calibri', size=9.5, bold=True, color='FFFFFF')
            hc.alignment = Alignment(horizontal='center', vertical='center')
            hc.border = cell_border
            ws_cat.column_dimensions[get_column_letter(c_idx)].width = width

        for r_off, row_vals in enumerate(rows_data):
            r_num = 5 + r_off
            r_bg = zebra_fill if r_off % 2 == 1 else white_fill
            for c_off, val in enumerate(row_vals):
                dc = ws_cat.cell(row=r_num, column=start_col + c_off, value=val)
                dc.fill = r_bg
                dc.font = Font(name='Calibri', size=9.5, color='0B1F3A', bold=(c_off == 0))
                dc.alignment = Alignment(horizontal='left', vertical='center')
                dc.border = cell_border

    ws_cat.row_dimensions[3].height = 22
    ws_cat.row_dimensions[4].height = 22
    _write_ref_table(
        1,
        'MARCAS REGISTRADAS',
        [('Marca', 18), ('Grupo', 18), ('Estado', 15)],
        [[b.name, b.group_name, b.get_status_display()] for b in brands_qs],
    )
    ws_cat.column_dimensions['D'].width = 3
    _write_ref_table(
        5,
        'CATEGORÍAS',
        [('Categoría', 24), ('Título en Inicio', 26), ('Orden', 8)],
        [[c.name, c.title or c.name, c.display_order] for c in categories_qs],
    )
    ws_cat.column_dimensions['H'].width = 3
    _write_ref_table(
        9,
        'GAMAS Y PUBLICACIÓN',
        [('Gama / Nivel', 16), ('Publicado', 12)],
        [['Premium', 'SI'], ['Estándar', 'SI / NO'], ['Económica', 'NO']],
    )
    if include_owner_column and owners_qs:
        ws_cat.column_dimensions['K'].width = 3
        _write_ref_table(
            12,
            'PROPIETARIOS / SOCIOS',
            [('Código SKU', 14), ('Nombre', 22), ('Rol', 12)],
            [[u.partner_code, u.display_name, u.get_role_display()] for u in owners_qs],
        )

    # Hoja 4: Instrucciones divididas por bloque con indicadores Obligatorio / Opcional
    ws_help = wb.create_sheet(title='Instrucciones')
    ws_help.views.sheetView[0].showGridLines = True
    ws_help.merge_cells('A1:D1')
    help_banner = ws_help.cell(row=1, column=1, value='GUÍA DE LLENADO DIVIDIDA POR SECCIÓN')
    help_banner.fill = navy_fill
    help_banner.font = Font(name='Calibri', size=12, bold=True, color='FFFFFF')
    help_banner.alignment = Alignment(horizontal='left', vertical='center', indent=1)
    ws_help.row_dimensions[1].height = 26

    ws_help.column_dimensions['A'].width = 28
    ws_help.column_dimensions['B'].width = 26
    ws_help.column_dimensions['C'].width = 16
    ws_help.column_dimensions['D'].width = 68

    help_headers = ['Sección', 'Columna', 'Requisito', 'Descripción y Ejemplo']
    ws_help.row_dimensions[3].height = 24
    for c_idx, h_label in enumerate(help_headers, start=1):
        hc = ws_help.cell(row=3, column=c_idx, value=h_label)
        hc.fill = header_fill
        hc.font = Font(name='Calibri', size=10, bold=True, color='FFFFFF')
        hc.alignment = Alignment(horizontal='center' if c_idx == 3 else 'left', vertical='center')
        hc.border = cell_border

    guide_rows = [
        (
            '1. Identificación',
            'SKU Tienda (Opcional)',
            'OPCIONAL',
            f'Identificador interno del producto (aparte del OEM). Tu prefijo ({owner_badge}) se antepone automáticamente. Si queda vacío en productos nuevos, se autogenera.',
        ),
        (
            '1. Identificación',
            'Código OEM Principal',
            'OPCIONAL',
            'Código original del fabricante (ej. 58101-1WA35). Independiente del SKU de tienda.',
        ),
        (
            '1. Identificación',
            'OEM Alternativos (Opcional)',
            'OPCIONAL',
            'Equivalencias o cruces separados por coma (ej. 58101-1WA30, D1543).',
        ),
        (
            '2. Clasificación',
            '* Nombre del Repuesto',
            'OBLIGATORIO',
            'Nombre comercial claro de la pieza (ej. Juego de Pastillas Cerámicas Delanteras).',
        ),
        (
            '2. Clasificación',
            'Compatibilidad / Modelos',
            'OPCIONAL',
            'Vehículos, motor y años compatibles (ej. Kia Rio / Hyundai Accent 1.6L 2016–2022).',
        ),
        (
            '2. Clasificación',
            '* Marca',
            'OBLIGATORIO',
            f'Usa el desplegable o un nombre de "Catálogo y Socios": {", ".join(brands)}.',
        ),
        (
            '2. Clasificación',
            '* Categoría',
            'OBLIGATORIO',
            f'Usa el desplegable o una categoría válida: {", ".join(categories)}.',
        ),
        (
            '2. Clasificación',
            'Gama / Nivel',
            'OPCIONAL',
            'Valores válidos: Premium, Estándar o Económica (por defecto Estándar).',
        ),
        (
            '3. Costos y Precios',
            'Costo (USD)',
            'OPCIONAL',
            'Costo unitario interno en USD sin símbolo (ej. 25.50).',
        ),
        (
            '3. Costos y Precios USD',
            '* Precio Base en USD',
            'OBLIGATORIO',
            'Precio base al público en Pago Divisa (USD reales, ej. 48.00). La web y la sección 5 le aplican automáticamente el % de brecha BCV e IVA.',
        ),
        (
            '4. Stock y Almacén',
            'Stock Actual',
            'OPCIONAL',
            'Unidades disponibles. Si el SKU ya existe en tienda, actualiza el stock y registra movimiento Kardex.',
        ),
        (
            '4. Stock y Almacén',
            'Stock Mínimo',
            'OPCIONAL',
            'Cantidad mínima para disparar alerta de reposición (por defecto 3).',
        ),
        (
            '4. Stock y Almacén',
            'Ubicación',
            'OPCIONAL',
            'Estante o pasillo en almacén (ej. A-02).',
        ),
        (
            '4. Stock y Almacén',
            'Publicado',
            'OPCIONAL',
            'SI para mostrar en la tienda online, NO para mantenerlo oculto (por defecto SI).',
        ),
    ]
    if include_owner_column:
        guide_rows.append(
            (
                '4. Stock y Almacén',
                'Cód. Propietario (Opcional)',
                'OPCIONAL',
                'Solo Admin/Owner/Dev: código de Owner o Socio (ej. OW01, S01) para asignar el repuesto.',
            )
        )
    guide_rows.extend(
        [
            (
                '5. Cálculo Automático',
                'REF BCV / IVA 16% / Total Bs.',
                'SOLO LECTURA',
                'Fórmulas automáticas en Excel usando % de brecha BCV, tasa BCV e IVA de la hoja "Resumen BCV e IVA". Al subir el archivo, el sistema toma solo las secciones 1 a 4.',
            ),
        ]
    )

    req_fills = {
        'OBLIGATORIO': (PatternFill(start_color='FEE2E2', end_color='FEE2E2', fill_type='solid'), '991B1B'),
        'OPCIONAL': (PatternFill(start_color='DCFCE7', end_color='DCFCE7', fill_type='solid'), '166534'),
        'SOLO LECTURA': (PatternFill(start_color='E2E8F0', end_color='E2E8F0', fill_type='solid'), '334155'),
    }
    for r_off, (sec, col_lbl, req, desc) in enumerate(guide_rows):
        r_num = 4 + r_off
        ws_help.row_dimensions[r_num].height = 28
        r_bg = zebra_fill if r_off % 2 == 1 else white_fill
        req_bg, req_color = req_fills.get(req, (r_bg, '0B1F3A'))
        for c_idx, val in enumerate([sec, col_lbl, req, desc], start=1):
            c = ws_help.cell(row=r_num, column=c_idx, value=val)
            c.fill = req_bg if c_idx == 3 else r_bg
            c.font = Font(
                name='Calibri',
                size=9.5,
                bold=(c_idx in (2, 3)),
                color=req_color if c_idx == 3 else '0B1F3A',
            )
            c.alignment = Alignment(
                horizontal='center' if c_idx == 3 else 'left',
                vertical='center',
                wrap_text=True,
            )
            c.border = cell_border

    # Hoja oculta Listas para respaldar DataValidation sin límite de 255 caracteres
    ws_lists = wb.create_sheet(title='Listas')
    ws_lists.sheet_state = 'hidden'
    for idx, b_name in enumerate(brands, start=1):
        ws_lists.cell(row=idx, column=1, value=b_name)
    for idx, c_name in enumerate(categories, start=1):
        ws_lists.cell(row=idx, column=2, value=c_name)
    for idx, o_code in enumerate(owner_codes, start=1):
        ws_lists.cell(row=idx, column=3, value=o_code)

    if brands:
        brand_col = col_letter_map['marca']
        dv_brand = DataValidation(type='list', formula1=f'=Listas!$A$1:$A${len(brands)}', allow_blank=True)
        ws.add_data_validation(dv_brand)
        dv_brand.add(f'{brand_col}5:{brand_col}500')

    if categories:
        cat_col = col_letter_map['categoria']
        dv_cat = DataValidation(type='list', formula1=f'=Listas!$B$1:$B${len(categories)}', allow_blank=True)
        ws.add_data_validation(dv_cat)
        dv_cat.add(f'{cat_col}5:{cat_col}500')

    tier_col = col_letter_map['gama']
    dv_tier = DataValidation(type='list', formula1='"Premium,Estándar,Económica"', allow_blank=True)
    ws.add_data_validation(dv_tier)
    dv_tier.add(f'{tier_col}5:{tier_col}500')

    pub_col = col_letter_map['publicado']
    dv_pub = DataValidation(type='list', formula1='"SI,NO"', allow_blank=True)
    ws.add_data_validation(dv_pub)
    dv_pub.add(f'{pub_col}5:{pub_col}500')

    if include_owner_column and owner_codes:
        own_col = col_letter_map['codigo_propietario']
        dv_own = DataValidation(type='list', formula1=f'=Listas!$C$1:$C${len(owner_codes)}', allow_blank=True)
        ws.add_data_validation(dv_own)
        dv_own.add(f'{own_col}5:{own_col}500')

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _parse_bool(val) -> bool:
    if val is None or val == '':
        return True
    s = str(val).strip().lower()
    if s in {'no', 'false', '0', 'n'}:
        return False
    return True


def _parse_decimal(val, default: str | None = None) -> Decimal:
    if val is None or str(val).strip() == '':
        if default is not None:
            return Decimal(default)
        raise ValueError('Valor numérico obligatorio.')
    cleaned = str(val).strip().replace('$', '').replace(',', '.')
    return Decimal(cleaned).quantize(Decimal('0.01'))


def _parse_int(val, default: int = 0) -> int:
    if val is None or str(val).strip() == '':
        return default
    return int(float(str(val).strip()))


def _detect_header_row(rows: list[tuple]) -> tuple[int, dict[str, int]]:
    for idx, row in enumerate(rows[:12]):
        mapped: dict[str, int] = {}
        for col_idx, cell_val in enumerate(row):
            token = _normalize_header_token(cell_val)
            canonical = _EXCEL_HEADER_ALIASES.get(token)
            if canonical and canonical not in mapped:
                mapped[canonical] = col_idx
        if {'nombre', 'marca', 'categoria', 'precio_usd'}.issubset(mapped.keys()):
            return idx, mapped
    # Respaldo para errores legibles si faltan columnas en fila 0
    fallback: dict[str, int] = {}
    if rows:
        for col_idx, cell_val in enumerate(rows[0]):
            token = _normalize_header_token(cell_val)
            canonical = _EXCEL_HEADER_ALIASES.get(token, token)
            if canonical:
                fallback[canonical] = col_idx
    return 0, fallback


def import_inventory_from_excel(*, file_obj, actor: User) -> dict:
    try:
        wb = load_workbook(file_obj, data_only=True)
    except Exception as exc:
        raise ValidationError('No se pudo leer el archivo Excel (.xlsx). Verifica el formato.') from exc

    ws = wb['Inventario'] if 'Inventario' in wb.sheetnames else wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValidationError('El archivo Excel está vacío.')

    header_row_idx, col_index = _detect_header_row(rows)

    required_cols = {'nombre', 'marca', 'categoria', 'precio_usd'}
    missing = required_cols - set(col_index.keys())
    if missing:
        raise ValidationError(
            f'Faltan columnas obligatorias en la plantilla: {", ".join(sorted(missing))}'
        )

    brands_map = {b.name.strip().lower(): b for b in Brand.objects.all()}
    cats_map = {c.name.strip().lower(): c for c in Category.objects.all()}
    owners_map = {
        u.partner_code.strip().upper(): u
        for u in User.objects.exclude(partner_code__isnull=True).exclude(partner_code='')
    }
    valid_tiers = {t.lower(): t for t in Product.Tier.values}

    def get_cell(row, key, default=''):
        idx = col_index.get(key)
        if idx is None or idx >= len(row):
            return default
        val = row[idx]
        return default if val is None else val

    parsed_rows = []
    errors = []
    is_socio_actor = actor.is_restricted_socio

    for row_num, raw_row in enumerate(rows[header_row_idx + 1 :], start=header_row_idx + 2):
        if all(cell is None or str(cell).strip() == '' for cell in raw_row):
            continue

        # Ignora filas vacías que solo contienen fórmulas pre-llenadas (None en columnas A..O)
        has_user_input = any(
            raw_row[col_i] is not None and str(raw_row[col_i]).strip() != ''
            for col_i in col_index.values()
            if col_i < len(raw_row)
        )
        if not has_user_input:
            continue

        name = str(get_cell(raw_row, 'nombre', '')).strip()
        if not name:
            errors.append(f'Fila {row_num}: el campo "nombre" es obligatorio.')
            continue

        brand_raw = str(get_cell(raw_row, 'marca', '')).strip()
        brand_tokens = [b.strip() for b in re.split(r'[,;]+', brand_raw) if b.strip()]
        matched_brands = []
        unknown_brands = []
        for bt in brand_tokens:
            b_obj = brands_map.get(bt.lower())
            if b_obj and b_obj not in matched_brands:
                matched_brands.append(b_obj)
            elif not b_obj:
                unknown_brands.append(bt)
        if not matched_brands or unknown_brands:
            bad = ', '.join(unknown_brands) if unknown_brands else brand_raw
            errors.append(f'Fila {row_num}: marca "{bad}" no reconocida.')
            continue
        brand = matched_brands[0]

        cat_raw = str(get_cell(raw_row, 'categoria', '')).strip()
        category = cats_map.get(cat_raw.lower())
        if not category:
            errors.append(f'Fila {row_num}: categoría "{cat_raw}" no reconocida.')
            continue

        tier_raw = str(get_cell(raw_row, 'gama', 'Estándar')).strip() or 'Estándar'
        tier = valid_tiers.get(tier_raw.lower())
        if not tier:
            errors.append(f'Fila {row_num}: gama "{tier_raw}" debe ser Premium, Estándar o Económica.')
            continue

        try:
            cost_usd = _parse_decimal(get_cell(raw_row, 'costo_usd', '0.00'), default='0.00')
            price_usd = _parse_decimal(get_cell(raw_row, 'precio_usd', ''))
            if cost_usd < 0 or price_usd <= 0:
                raise ValueError('El precio debe ser mayor a 0 y el costo no puede ser negativo.')
            stock = _parse_int(get_cell(raw_row, 'stock', 0), default=0)
            min_stock = _parse_int(get_cell(raw_row, 'stock_minimo', 3), default=3)
            if stock < 0 or min_stock < 0:
                raise ValueError('El stock no puede ser negativo.')
        except (ValueError, InvalidOperation) as exc:
            errors.append(f'Fila {row_num}: {exc}')
            continue

        owner = actor
        if not is_socio_actor:
            owner_code_raw = str(get_cell(raw_row, 'codigo_propietario', '')).strip().upper()
            if owner_code_raw:
                owner = owners_map.get(owner_code_raw)
                if not owner:
                    errors.append(
                        f'Fila {row_num}: código de propietario "{owner_code_raw}" no encontrado.'
                    )
                    continue

        store_sku = str(get_cell(raw_row, 'codigo_tienda_sku', '')).strip().upper()
        oem_code = str(get_cell(raw_row, 'codigo_oem', '')).strip()
        alt_oem_codes = str(get_cell(raw_row, 'codigo_oem_alternativos', '')).strip()
        subtitle = str(get_cell(raw_row, 'compatibilidad', '')).strip() or 'Universal / Consultar'
        compatible_vehicles = str(get_cell(raw_row, 'vehiculos_compatibles', '')).strip()
        if oem_code and not compatible_vehicles:
            fit = lookup_oem_compatibility(oem_code, part_name=name)
            if fit.get('found') and fit.get('compatible_vehicles'):
                compatible_vehicles = fit['compatible_vehicles']
                if not alt_oem_codes and fit.get('alt_oem_codes'):
                    alt_oem_codes = fit['alt_oem_codes']
        location = str(get_cell(raw_row, 'ubicacion', '')).strip()
        is_active = _parse_bool(get_cell(raw_row, 'publicado', 'SI'))

        parsed_rows.append(
            {
                'row_num': row_num,
                'owner': owner,
                'store_sku': store_sku,
                'oem_code': oem_code,
                'alt_oem_codes': alt_oem_codes,
                'name': name,
                'subtitle': subtitle,
                'compatible_vehicles': compatible_vehicles,
                'brand': brand,
                'brands_list': matched_brands,
                'category': category,
                'tier': tier,
                'cost_usd': cost_usd,
                'price_usd': price_usd,
                'stock': stock,
                'min_stock_alert': min_stock,
                'warehouse_location': location,
                'is_active': is_active,
            }
        )

    if not parsed_rows and not errors:
        raise ValidationError('No se encontraron filas con datos para importar.')
    if errors:
        raise ValidationError(errors)

    created_count = 0
    updated_count = 0
    processed_refs = []

    with transaction.atomic():
        for entry in parsed_rows:
            owner = entry['owner']
            partner_code = (owner.partner_code or '').strip().upper() if owner else ''
            prefix = f'{partner_code}-' if partner_code else ''
            raw_sku = entry['store_sku']
            clean_store = (
                raw_sku[len(prefix):] if prefix and raw_sku.startswith(prefix) else raw_sku
            )

            existing = None
            if clean_store:
                expected_ref = f'{prefix}{clean_store}' if prefix else clean_store
                existing = Product.objects.select_for_update().filter(reference=expected_ref).first()

            if existing:
                if is_socio_actor and existing.owner_id != actor.id:
                    raise ValidationError(
                        f'Fila {entry["row_num"]}: el SKU {existing.reference} pertenece a otro usuario.'
                    )
                prev_stock = existing.stock_quantity
                new_stock = entry['stock']
                existing.oem_code = entry['oem_code']
                existing.alt_oem_codes = entry['alt_oem_codes']
                existing.name = entry['name']
                existing.subtitle = entry['subtitle']
                existing.compatible_vehicles = entry['compatible_vehicles']
                existing.brand = entry['brand']
                existing.category = entry['category']
                existing.tier = entry['tier']
                existing.cost_usd = entry['cost_usd']
                existing.price_usd = entry['price_usd']
                existing.min_stock_alert = entry['min_stock_alert']
                existing.warehouse_location = entry['warehouse_location']
                existing.is_active = entry['is_active']
                existing.stock_quantity = new_stock
                existing.save()
                existing.compatible_brands.set(entry['brands_list'])
                remember_product_fitment(existing)

                if new_stock != prev_stock:
                    delta = new_stock - prev_stock
                    InventoryMovement.objects.create(
                        product=existing,
                        movement_type=(
                            InventoryMovement.MovementType.ADJUSTMENT_IN
                            if delta > 0
                            else InventoryMovement.MovementType.ADJUSTMENT_OUT
                        ),
                        quantity_delta=delta,
                        previous_stock=prev_stock,
                        new_stock=new_stock,
                        unit_cost_usd=existing.cost_usd,
                        reference_doc='IMPORT-EXCEL',
                        notes=f'Actualización masiva Excel (fila {entry["row_num"]})',
                        created_by=actor,
                    )
                updated_count += 1
                processed_refs.append(existing.reference)
            else:
                prod = Product(
                    owner=owner,
                    store_sku=clean_store,
                    oem_code=entry['oem_code'],
                    alt_oem_codes=entry['alt_oem_codes'],
                    name=entry['name'],
                    subtitle=entry['subtitle'],
                    compatible_vehicles=entry['compatible_vehicles'],
                    brand=entry['brand'],
                    category=entry['category'],
                    tier=entry['tier'],
                    cost_usd=entry['cost_usd'],
                    price_usd=entry['price_usd'],
                    stock_quantity=entry['stock'],
                    min_stock_alert=entry['min_stock_alert'],
                    warehouse_location=entry['warehouse_location'],
                    is_active=entry['is_active'],
                )
                prod.save()
                prod.compatible_brands.set(entry['brands_list'])
                remember_product_fitment(prod)
                if prod.stock_quantity > 0:
                    InventoryMovement.objects.create(
                        product=prod,
                        movement_type=InventoryMovement.MovementType.INITIAL,
                        quantity_delta=prod.stock_quantity,
                        previous_stock=0,
                        new_stock=prod.stock_quantity,
                        unit_cost_usd=prod.cost_usd,
                        reference_doc='IMPORT-EXCEL',
                        notes=f'Carga inicial desde Excel (fila {entry["row_num"]})',
                        created_by=actor,
                    )
                created_count += 1
                processed_refs.append(prod.reference)

    return {
        'created': created_count,
        'updated': updated_count,
        'total_processed': created_count + updated_count,
        'references': processed_refs,
    }


def build_inventory_pdf(
    *,
    products_qs,
    title: str,
    subtitle: str,
    include_costs: bool = True,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(letter),
        leftMargin=0.45 * inch,
        rightMargin=0.45 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor('#0B1F3A')
    crimson = colors.HexColor('#C8102E')
    subtle_bg = colors.HexColor('#F8FAFC')
    silver = colors.HexColor('#C0C5CE')

    products = list(
        products_qs.select_related('brand', 'category', 'owner')
        .prefetch_related('compatible_brands')
        .order_by('reference')
    )
    total_units = sum(p.stock_quantity for p in products)
    total_cost_val = sum((p.cost_usd * p.stock_quantity for p in products), Decimal('0.00'))
    total_retail_val = sum((p.price_usd * p.stock_quantity for p in products), Decimal('0.00'))
    active_rate = get_active_exchange_rate()
    iva_pct = get_iva_rate_percent()
    gap_pct = get_bcv_gap_percent()
    retail_ref_bcv = apply_bcv_gap(total_retail_val, gap_percent=gap_pct)
    retail_calc = calculate_iva_and_ves(retail_ref_bcv, rate=active_rate, iva_percent=iva_pct)
    generated_str = timezone.localtime().strftime('%Y-%m-%d %H:%M:%S')

    story = []

    banner = Table(
        [[f'NORTHLINE AUTO PARTS · {title.upper()}', f'Generado: {generated_str}']],
        colWidths=[6.8 * inch, 3.3 * inch],
    )
    banner.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, -1), navy),
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.white),
                ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (0, 0), 13),
                ('FONTSIZE', (1, 0), (1, 0), 9),
                ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 10),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
                ('LEFTPADDING', (0, 0), (-1, -1), 12),
                ('RIGHTPADDING', (0, 0), (-1, -1), 12),
                ('LINEBELOW', (0, 0), (-1, -1), 2.5, crimson),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f'<b>{subtitle}</b> · Tasa BCV: {active_rate} Bs/USD · Brecha: {gap_pct}% · IVA: {iva_pct}% · northlineautoparts.com',
            styles['Normal'],
        )
    )
    story.append(Spacer(1, 8))

    kpi_cols = [
        [
            'SKUs',
            'Unidades',
            'Val. Costo USD',
            f'Venta Base REF BCV (+{gap_pct}%)',
            f'Venta + IVA ({iva_pct}%)',
            'Conversión Total Bs.',
        ]
        if include_costs
        else ['SKUs', 'Unidades', f'Venta Base REF BCV (+{gap_pct}%)', f'Venta + IVA ({iva_pct}%)', 'Conversión Total Bs.'],
        [
            str(len(products)),
            str(total_units),
            f'${total_cost_val:,.2f}',
            f'${retail_ref_bcv:,.2f}',
            f'${retail_calc["total_with_iva_usd"]:,.2f}',
            f'Bs. {retail_calc["total_with_iva_ves"]:,.2f}',
        ]
        if include_costs
        else [
            str(len(products)),
            str(total_units),
            f'${retail_ref_bcv:,.2f}',
            f'${retail_calc["total_with_iva_usd"]:,.2f}',
            f'Bs. {retail_calc["total_with_iva_ves"]:,.2f}',
        ],
    ]
    col_count = len(kpi_cols[0])
    kpi_widths = [(10.1 / col_count) * inch] * col_count
    kpi_table = Table(kpi_cols, colWidths=kpi_widths)
    kpi_table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), subtle_bg),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#475569')),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 8),
                ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 1), (-1, 1), 12),
                ('TEXTCOLOR', (0, 1), (-1, 1), navy),
                ('BOX', (0, 0), (-1, -1), 0.75, silver),
                ('INNERGRID', (0, 0), (-1, -1), 0.5, silver),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 12))

    if include_costs:
        headers = ['SKU Tienda', 'Código OEM', 'Repuesto', 'Marca', 'Categoría', 'Stock', 'Ubic.', 'Costo', 'Precio', 'Val. Costo']
        col_widths = [1.2 * inch, 1.0 * inch, 2.3 * inch, 0.85 * inch, 1.2 * inch, 0.55 * inch, 0.65 * inch, 0.75 * inch, 0.75 * inch, 0.85 * inch]
    else:
        headers = ['SKU Tienda', 'Código OEM', 'Repuesto', 'Marca', 'Categoría', 'Stock', 'Ubic.', 'Precio USD']
        col_widths = [1.35 * inch, 1.15 * inch, 2.85 * inch, 0.95 * inch, 1.45 * inch, 0.65 * inch, 0.75 * inch, 0.95 * inch]

    table_data = [headers]
    cell_style = styles['Normal']
    cell_style.fontSize = 8
    cell_style.leading = 10

    for p in products:
        oem_display = escape(p.oem_code or '-')
        if p.alt_oem_codes:
            oem_display = (
                f'{oem_display}<br/>'
                f'<font size="6.5" color="#475569">Alt: {escape(p.alt_oem_codes)}</font>'
            )
        row = [
            p.reference,
            Paragraph(oem_display, cell_style),
            Paragraph(escape(p.name), cell_style),
            p.brand.name,
            p.category.name,
            str(p.stock_quantity),
            p.warehouse_location or '-',
        ]
        if include_costs:
            row.extend(
                [
                    f'${p.cost_usd:.2f}',
                    f'${p.price_usd:.2f}',
                    f'${(p.cost_usd * p.stock_quantity):.2f}',
                ]
            )
        else:
            row.append(f'${p.price_usd:.2f}')
        table_data.append(row)

    if len(table_data) == 1:
        table_data.append(['Sin repuestos registrados'] + [''] * (len(headers) - 1))

    grid = Table(table_data, colWidths=col_widths, repeatRows=1)
    grid.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), navy),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 8.5),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, subtle_bg]),
                ('LINEBELOW', (0, 0), (-1, -1), 0.4, silver),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ('RIGHTPADDING', (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(grid)
    doc.build(story)
    return buf.getvalue()
