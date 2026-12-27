from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import NotificationLogViewSet, SaleViewSet, SalesSummaryView

router = DefaultRouter()
router.register(r'orders', SaleViewSet, basename='sales-orders')
router.register(r'notifications', NotificationLogViewSet, basename='sales-notifications')

urlpatterns = [
    path('summary/', SalesSummaryView.as_view(), name='sales-summary'),
    path('', include(router.urls)),
]
