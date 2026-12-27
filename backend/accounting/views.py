from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAccountingReaderOrWriter
from sales.reports import _render_printable_html
from .bcv import maybe_auto_sync_bcv_rate, sync_bcv_exchange_rate
from .models import AccountCategory, AccountingConfig, ExchangeRate, FinancialAccount, LedgerEntry
from .serializers import (
    AccountCategorySerializer,
    AccountingConfigSerializer,
    CreateLedgerEntrySerializer,
    ExchangeRateSerializer,
    FinancialAccountSerializer,
    LedgerEntrySerializer,
)
from .services import (
    IGTF_EXPENSE_CATEGORY_CODE,
    build_financial_statement_pdf,
    calculate_igtf_amount,
    create_ledger_entry,
    get_financial_summary,
    get_igtf_rate_percent,
    get_or_create_system_category,
)


class ExchangeRateViewSet(viewsets.ModelViewSet):
    queryset = ExchangeRate.objects.all()
    serializer_class = ExchangeRateSerializer
    permission_classes = [IsAccountingReaderOrWriter]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=['post'], url_path='sync-bcv')
    def sync_bcv(self, request):
        try:
            rate_obj = sync_bcv_exchange_rate(actor=request.user)
        except DjangoValidationError as exc:
            return Response(
                {
                    'detail': exc.messages[0],
                    'config': AccountingConfigSerializer(AccountingConfig.get_solo()).data,
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(
            {
                'rate': ExchangeRateSerializer(rate_obj).data,
                'config': AccountingConfigSerializer(AccountingConfig.get_solo()).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=['get', 'patch'], url_path='config')
    def config(self, request):
        cfg = AccountingConfig.get_solo()
        if request.method == 'PATCH':
            serializer = AccountingConfigSerializer(cfg, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            cfg = serializer.save()
            synced = False
            sync_error = ''
            if cfg.auto_sync_bcv and request.data.get('sync_now', True):
                try:
                    sync_bcv_exchange_rate(actor=request.user)
                    synced = True
                    cfg.refresh_from_db()
                except DjangoValidationError as exc:
                    sync_error = exc.messages[0]
                    cfg.refresh_from_db()
            payload = AccountingConfigSerializer(cfg).data
            payload['synced_now'] = synced
            payload['sync_error'] = sync_error
            return Response(payload, status=status.HTTP_200_OK)
        return Response(AccountingConfigSerializer(cfg).data)


class FinancialAccountViewSet(viewsets.ModelViewSet):
    queryset = FinancialAccount.objects.all()
    serializer_class = FinancialAccountSerializer
    permission_classes = [IsAccountingReaderOrWriter]
    pagination_class = None


class AccountCategoryViewSet(viewsets.ModelViewSet):
    queryset = AccountCategory.objects.all()
    serializer_class = AccountCategorySerializer
    permission_classes = [IsAccountingReaderOrWriter]
    pagination_class = None


class LedgerEntryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Libro Diario inmutable en lectura; la creación de nuevos asientos pasa por create()
    para mantener actualizados los saldos de cajas/bancos atómicamente.
    """

    queryset = LedgerEntry.objects.select_related(
        'category', 'financial_account', 'target_account', 'partner', 'created_by'
    ).all()
    serializer_class = LedgerEntrySerializer
    permission_classes = [IsAccountingReaderOrWriter]

    def get_queryset(self):
        qs = super().get_queryset()
        entry_type = self.request.query_params.get('entry_type')
        if entry_type:
            qs = qs.filter(entry_type=entry_type)
        account_id = self.request.query_params.get('account')
        if account_id:
            qs = qs.filter(financial_account_id=account_id)
        return qs

    def create(self, request):
        serializer = CreateLedgerEntrySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Retiro o distribución de utilidades de socios solo autorizado para Dueño / Dev
        if data['entry_type'] in {
            LedgerEntry.EntryType.EQUITY_IN,
            LedgerEntry.EntryType.EQUITY_OUT,
        } and request.user.role not in {User.Role.OWNER, User.Role.DEV} and not request.user.is_superuser:
            return Response(
                {'detail': 'Solo el rol Dueño o Dev puede registrar movimientos de patrimonio de socios.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            category = AccountCategory.objects.get(pk=data['category_id'])
            account = FinancialAccount.objects.get(pk=data['financial_account_id'], is_active=True)
            target_account = (
                FinancialAccount.objects.get(pk=data['target_account_id'], is_active=True)
                if data.get('target_account_id')
                else None
            )
            partner = (
                User.objects.get(pk=data['partner_id'])
                if data.get('partner_id')
                else None
            )
        except (AccountCategory.DoesNotExist, FinancialAccount.DoesNotExist, User.DoesNotExist):
            return Response(
                {'detail': 'Cuenta financiera, categoría o socio no válido.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        source_module = (
            LedgerEntry.SourceModule.PARTNER
            if data['entry_type'] in {LedgerEntry.EntryType.EQUITY_IN, LedgerEntry.EntryType.EQUITY_OUT}
            else LedgerEntry.SourceModule.MANUAL
        )

        try:
            with transaction.atomic():
                entry = create_ledger_entry(
                    entry_type=data['entry_type'],
                    category=category,
                    financial_account=account,
                    target_account=target_account,
                    amount_original=data['amount_original'],
                    exchange_rate=data.get('exchange_rate'),
                    reference_code=data.get('reference_code', ''),
                    description=data['description'],
                    partner=partner,
                    source_module=source_module,
                    created_by=request.user,
                )
                if (
                    data.get('apply_igtf')
                    and data['entry_type'] == LedgerEntry.EntryType.EXPENSE
                    and account.currency == FinancialAccount.Currency.USD
                ):
                    igtf_pct = get_igtf_rate_percent()
                    igtf_amt = calculate_igtf_amount(
                        data['amount_original'], is_divisa=True, igtf_percent=igtf_pct
                    )
                    if igtf_amt > 0:
                        igtf_cat = get_or_create_system_category(
                            IGTF_EXPENSE_CATEGORY_CODE,
                            'IGTF 3% Pagado en Divisas (Gasto Fiscal)',
                            AccountCategory.CategoryType.EXPENSE,
                        )
                        create_ledger_entry(
                            entry_type=LedgerEntry.EntryType.EXPENSE,
                            category=igtf_cat,
                            financial_account=account,
                            amount_original=igtf_amt,
                            exchange_rate=data.get('exchange_rate'),
                            reference_code=data.get('reference_code', '') or entry.entry_number,
                            description=f'IGTF {igtf_pct}% egreso divisa: {data["description"]}',
                            partner=partner,
                            source_module=source_module,
                            source_id=entry.pk,
                            created_by=request.user,
                        )
        except DjangoValidationError as exc:
            return Response({'detail': exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        return Response(LedgerEntrySerializer(entry).data, status=status.HTTP_201_CREATED)


class FinancialSummaryView(APIView):
    permission_classes = [IsAccountingReaderOrWriter]

    def get(self, request):
        maybe_auto_sync_bcv_rate()
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        summary = get_financial_summary(start_date=start_date, end_date=end_date)
        return Response(summary)


class FinancialStatementPrintView(APIView):
    permission_classes = [IsAccountingReaderOrWriter]

    def get(self, request):
        maybe_auto_sync_bcv_rate()
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        s = get_financial_summary(start_date=start_date, end_date=end_date)
        iva_pct = s.get('iva_rate_percent', '16.00')
        igtf_pct = s.get('igtf_rate_percent', '3.00')
        rate = s.get('exchange_rate_ves_per_usd', '0.0000')
        period = f'Período: {start_date or "Inicio"} a {end_date or "Hoy"}' if (start_date or end_date) else 'Histórico Completo'
        summary_cards = [
            ('Tasa BCV Vigente', f'{rate} Bs/USD'),
            ('Ventas Base ($ REF BCV)', f"${s['sales_revenue_usd']} (Bs. {s['sales_revenue_ves']})"),
            (f'IVA ({iva_pct}%)', f"${s['sales_iva_16_usd']} (Bs. {s['sales_iva_16_ves']})"),
            (f'IGTF Divisas ({igtf_pct}%)', f"${s.get('sales_igtf_3_usd', '0.00')} (Bs. {s.get('sales_igtf_3_ves', '0.00')})"),
            ('Total c/ IVA + IGTF', f"${s.get('sales_total_with_iva_and_igtf_usd', s['sales_total_with_iva_usd'])} (Bs. {s.get('sales_total_with_iva_and_igtf_ves', s['sales_total_with_iva_ves'])})"),
            ('Tesorería Total', f"${s['total_treasury_usd_equivalent']} / Bs. {s['total_treasury_ves_equivalent']}"),
        ]
        headers = ['Concepto del Estado Financiero', 'Monto USD ($ REF BCV)', 'Conversión Total (Bs.)']
        rows = [
            ['Ventas Netas Base ($ REF BCV)', f"${s['sales_revenue_usd']}", f"Bs. {s['sales_revenue_ves']}"],
            [f'IVA ({iva_pct}%) sobre Ventas', f"${s['sales_iva_16_usd']}", f"Bs. {s['sales_iva_16_ves']}"],
            ['Total Facturado con IVA ($ REF BCV)', f"${s['sales_total_with_iva_usd']}", f"Bs. {s['sales_total_with_iva_ves']}"],
            [f'IGTF Divisas Recaudado ({igtf_pct}% / SENIAT)', f"${s.get('sales_igtf_3_usd', '0.00')}", f"Bs. {s.get('sales_igtf_3_ves', '0.00')}"],
            ['Total Facturado con IVA + IGTF', f"${s.get('sales_total_with_iva_and_igtf_usd', s['sales_total_with_iva_usd'])}", f"Bs. {s.get('sales_total_with_iva_and_igtf_ves', s['sales_total_with_iva_ves'])}"],
            ['Costo de Mercancía Vendida (COGS)', f"${s['total_cogs_usd']}", f"Bs. {s['total_cogs_ves']}"],
            ['Utilidad Bruta Comercial', f"${s['gross_profit_usd']}", f"Bs. {s['gross_profit_ves']}"],
            ['Ingresos Operativos en Caja', f"${s['total_income_usd']}", f"Bs. {s['total_income_ves']}"],
            ['Egresos Operativos', f"${s['total_expenses_usd']}", f"Bs. {s['total_expenses_ves']}"],
            [f'IGTF Pagado en Egresos/Compras ({igtf_pct}%)', f"${s.get('igtf_paid_expense_usd', '0.00')}", f"Bs. {s.get('igtf_paid_expense_ves', '0.00')}"],
            ['Flujo Neto Operativo', f"${s['net_cashflow_usd']}", f"Bs. {s['net_cashflow_ves']}"],
            ['Aportes de Socios', f"${s['partner_equity_in_usd']}", f"Bs. {s['partner_equity_in_ves']}"],
            ['Retiros / Dividendos de Socios', f"${s['partner_equity_out_usd']}", f"Bs. {s['partner_equity_out_ves']}"],
            ['Tesorería Consolidada Total', f"${s['total_treasury_usd_equivalent']}", f"Bs. {s['total_treasury_ves_equivalent']}"],
        ]
        html = _render_printable_html(
            title='Reporte de Estado Financiero',
            subtitle=f'{period} · Tasa BCV: {rate} Bs/USD ({s["exchange_rate_source_label"]}) · IVA {iva_pct}% · IGTF {igtf_pct}%',
            summary_cards=summary_cards,
            headers=headers,
            table_rows=rows,
            generated_at=s['generated_at'],
        )
        return HttpResponse(html, content_type='text/html; charset=utf-8')


class FinancialStatementPdfView(APIView):
    permission_classes = [IsAccountingReaderOrWriter]

    def get(self, request):
        maybe_auto_sync_bcv_rate()
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        s = get_financial_summary(start_date=start_date, end_date=end_date)
        pdf_bytes = build_financial_statement_pdf(s, start_date=start_date, end_date=end_date)
        resp = HttpResponse(pdf_bytes, content_type='application/pdf')
        resp['Content-Disposition'] = 'attachment; filename="estado_financiero_northline.pdf"'
        return resp
