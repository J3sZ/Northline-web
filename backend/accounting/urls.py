from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AccountCategoryViewSet,
    ExchangeRateViewSet,
    FinancialAccountViewSet,
    FinancialStatementPdfView,
    FinancialStatementPrintView,
    FinancialSummaryView,
    LedgerEntryViewSet,
)

router = DefaultRouter()
router.register(r'exchange-rates', ExchangeRateViewSet, basename='acc-rates')
router.register(r'accounts', FinancialAccountViewSet, basename='acc-accounts')
router.register(r'categories', AccountCategoryViewSet, basename='acc-categories')
router.register(r'ledger', LedgerEntryViewSet, basename='acc-ledger')

urlpatterns = [
    path('summary/', FinancialSummaryView.as_view(), name='acc-summary'),
    path('financial-statement/print/', FinancialStatementPrintView.as_view(), name='acc-statement-print'),
    path('financial-statement/pdf/', FinancialStatementPdfView.as_view(), name='acc-statement-pdf'),
    path('', include(router.urls)),
]
