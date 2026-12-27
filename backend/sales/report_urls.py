from django.urls import path

from .reports import (
    PartnerInventoryPdfView,
    PartnerInventoryPrintView,
    PartnerInventoryReportView,
    PartnerSalesPrintView,
    PartnerSalesReportView,
)

urlpatterns = [
    path('partner/inventory/', PartnerInventoryReportView.as_view(), name='report-partner-inventory'),
    path('partner/inventory/print/', PartnerInventoryPrintView.as_view(), name='report-partner-inventory-print'),
    path('partner/inventory/pdf/', PartnerInventoryPdfView.as_view(), name='report-partner-inventory-pdf'),
    path('partner/sales/', PartnerSalesReportView.as_view(), name='report-partner-sales'),
    path('partner/sales/print/', PartnerSalesPrintView.as_view(), name='report-partner-sales-print'),
]
