from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BrandViewSet,
    CategoryViewSet,
    InventoryMovementViewSet,
    InventoryValuationView,
    ProductInventoryViewSet,
    PurchaseViewSet,
    SupplierViewSet,
)

router = DefaultRouter()
router.register(r'brands', BrandViewSet, basename='inv-brands')
router.register(r'categories', CategoryViewSet, basename='inv-categories')
router.register(r'suppliers', SupplierViewSet, basename='inv-suppliers')
router.register(r'products', ProductInventoryViewSet, basename='inv-products')
router.register(r'movements', InventoryMovementViewSet, basename='inv-movements')
router.register(r'purchases', PurchaseViewSet, basename='inv-purchases')

urlpatterns = [
    path('valuation/', InventoryValuationView.as_view(), name='inv-valuation'),
    path('', include(router.urls)),
]
