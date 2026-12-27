import io
import re
from xml.sax.saxutils import escape

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from accounting.services import calculate_iva_and_ves
from .models import Sale


def build_shipping_guide_pdf(sale: Sale) -> bytes:
    """
    Genera un PDF imprimible con los datos de despacho (Razón Social, Cédula/RIF,
    Teléfono, Agencia MRW/ZOOM, N° Agencia, Dirección, productos y montos).
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor('#0B1F3A')
    crimson = colors.HexColor('#C8102E')
    subtle_bg = colors.HexColor('#F8FAFC')
    silver = colors.HexColor('#C0C5CE')

    normal_style = styles['Normal']
    normal_style.fontSize = 9
    normal_style.leading = 12

    bold_label_style = styles['Normal']
    bold_label_style.fontSize = 9
    bold_label_style.leading = 12

    raw_wa = getattr(settings, 'NORTHLINE_WHATSAPP_NUMBER', '584248113203')
    wa_digits = re.sub(r'\D', '', raw_wa) or '584248113203'
    created_str = timezone.localtime(sale.created_at).strftime('%Y-%m-%d %H:%M')
    rate = sale.exchange_rate_used if sale.exchange_rate_used > 1 else None
    calc = calculate_iva_and_ves(sale.total_usd, rate=rate)

    story = []

    banner = Table(
        [
            [
                f'NORTHLINE AUTO PARTS · GUÍA DE ENVÍO ({sale.order_number})',
                f'Fecha: {created_str}',
            ]
        ],
        colWidths=[5.1 * inch, 2.3 * inch],
    )
    banner.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, -1), navy),
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.white),
                ('FONTNAME', (0, 0), (0, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (0, 0), 12),
                ('FONTSIZE', (1, 0), (1, 0), 8.5),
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
    story.append(Spacer(1, 10))

    # Datos de Remitente y Destinatario (Formulario de Envío)
    sender_rows = [
        ['REMITENTE', ''],
        ['Empresa', 'Northline Auto Parts Venezuela'],
        ['Dominio / Canal', f'northlineautoparts.com · +{wa_digits}'],
        ['Estado Pedido', f'{sale.get_status_display()} ({sale.get_channel_display()})'],
    ]
    sender_tbl = Table(sender_rows, colWidths=[1.7 * inch, 5.7 * inch])
    sender_tbl.setStyle(
        TableStyle(
            [
                ('SPAN', (0, 0), (1, 0)),
                ('BACKGROUND', (0, 0), (1, 0), navy),
                ('TEXTCOLOR', (0, 0), (1, 0), colors.white),
                ('FONTNAME', (0, 0), (1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('BACKGROUND', (0, 1), (0, -1), subtle_bg),
                ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
                ('BOX', (0, 0), (-1, -1), 0.8, silver),
                ('INNERGRID', (0, 0), (-1, -1), 0.4, silver),
                ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(sender_tbl)
    story.append(Spacer(1, 10))

    dest_rows = [
        ['DATOS DE ENVÍO Y DESTINATARIO', ''],
        ['Razón Social:', Paragraph(escape(sale.customer_name or '-'), normal_style)],
        ['Cédula o RIF:', escape(sale.customer_cedula_rif or '-')],
        ['Número de Teléfono:', escape(sale.customer_phone or '-')],
        ['Agencia de Envío:', escape(sale.get_shipping_carrier_display())],
        ['Número de Agencia:', escape(sale.shipping_agency_number or '-')],
        ['Dirección:', Paragraph(escape(sale.shipping_address or sale.shipping_city or '-'), normal_style)],
        ['N° Guía / Tracking:', escape(sale.tracking_number or 'Pendiente por asignar en agencia')],
    ]
    dest_tbl = Table(dest_rows, colWidths=[1.9 * inch, 5.5 * inch])
    dest_tbl.setStyle(
        TableStyle(
            [
                ('SPAN', (0, 0), (1, 0)),
                ('BACKGROUND', (0, 0), (1, 0), crimson),
                ('TEXTCOLOR', (0, 0), (1, 0), colors.white),
                ('FONTNAME', (0, 0), (1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9.5),
                ('BACKGROUND', (0, 1), (0, -1), subtle_bg),
                ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
                ('TEXTCOLOR', (0, 1), (0, -1), navy),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('BOX', (0, 0), (-1, -1), 1.0, navy),
                ('INNERGRID', (0, 0), (-1, -1), 0.5, silver),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(dest_tbl)
    story.append(Spacer(1, 14))

    # Productos incluidos en el envío
    items_rows = [['SKU Tienda', 'Repuesto', 'Cant.', 'P. Unit ($)', 'Subtotal ($)']]
    for item in sale.items.all():
        items_rows.append(
            [
                item.product_reference,
                Paragraph(escape(item.product_name), normal_style),
                str(item.quantity),
                f'${item.unit_price_usd:.2f}',
                f'${item.line_total_usd:.2f}',
            ]
        )

    items_tbl = Table(items_rows, colWidths=[1.45 * inch, 3.25 * inch, 0.65 * inch, 1.0 * inch, 1.05 * inch], repeatRows=1)
    items_tbl.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), navy),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8.5),
                ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, subtle_bg]),
                ('BOX', (0, 0), (-1, -1), 0.75, silver),
                ('INNERGRID', (0, 0), (-1, -1), 0.4, silver),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                ('LEFTPADDING', (0, 0), (-1, -1), 7),
                ('RIGHTPADDING', (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(items_tbl)
    story.append(Spacer(1, 10))

    totals_rows = [
        ['Subtotal Base ($ REF BCV)', f'${calc["base_usd"]:.2f}'],
        [f'IVA ({calc["iva_percent"]}%)', f'${calc["iva_usd"]:.2f}'],
        ['Total con IVA ($ REF BCV)', f'${calc["total_with_iva_usd"]:.2f} REF BCV'],
        [f'Conversión Total Bs. (Tasa {calc["exchange_rate"]:.4f})', f'Bs. {calc["total_with_iva_ves"]:,.2f}'],
    ]
    totals_tbl = Table(totals_rows, colWidths=[5.1 * inch, 2.3 * inch])
    totals_tbl.setStyle(
        TableStyle(
            [
                ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
                ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('FONTNAME', (0, 2), (-1, -1), 'Helvetica-Bold'),
                ('BACKGROUND', (0, 2), (-1, -1), subtle_bg),
                ('TEXTCOLOR', (1, 2), (1, 2), crimson),
                ('TEXTCOLOR', (1, 3), (1, 3), navy),
                ('BOX', (0, 0), (-1, -1), 0.75, silver),
                ('INNERGRID', (0, 0), (-1, -1), 0.4, silver),
                ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                ('LEFTPADDING', (0, 0), (-1, -1), 8),
                ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(totals_tbl)
    story.append(Spacer(1, 18))
    story.append(
        Paragraph(
            '<b>Control de Despacho:</b> Empacado por _____________________   ·   '
            'Entregado en Agencia: ____ / ____ / 202__',
            normal_style,
        )
    )

    doc.build(story)
    return buf.getvalue()
