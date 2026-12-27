from django.urls import path

from .views import (
    CustomerOrderListView,
    PublicBrandListView,
    PublicCategoryListView,
    PublicExchangeRateView,
    PublicOrderStatusView,
    PublicProductDetailView,
    PublicProductListView,
    StoreCheckoutView,
)

urlpatterns = [
    path('rate/', PublicExchangeRateView.as_view(), name='store-rate'),
    path('brands/', PublicBrandListView.as_view(), name='store-brands'),
    path('categories/', PublicCategoryListView.as_view(), name='store-categories'),
    path('products/', PublicProductListView.as_view(), name='store-products'),
    path('products/<str:lookup>/', PublicProductDetailView.as_view(), name='store-product-detail'),
    path('checkout/', StoreCheckoutView.as_view(), name='store-checkout'),
    path('order-status/', PublicOrderStatusView.as_view(), name='store-order-status'),
    path('my-orders/', CustomerOrderListView.as_view(), name='store-my-orders'),
]
