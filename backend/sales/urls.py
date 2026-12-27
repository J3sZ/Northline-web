from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    NotificationLogViewSet,
    SaleViewSet,
    SalesSummaryView,
    WhatsAppBotQueryView,
    WhatsAppBotStatusView,
    WhatsAppBotTestSendView,
    WhatsAppBotWebhookView,
)

router = DefaultRouter()
router.register(r'orders', SaleViewSet, basename='sales-orders')
router.register(r'notifications', NotificationLogViewSet, basename='sales-notifications')

urlpatterns = [
    path('summary/', SalesSummaryView.as_view(), name='sales-summary'),
    path('whatsapp-bot/webhook/', WhatsAppBotWebhookView.as_view(), name='whatsapp-bot-webhook'),
    path('whatsapp-bot/status/', WhatsAppBotStatusView.as_view(), name='whatsapp-bot-status'),
    path('whatsapp-bot/query/', WhatsAppBotQueryView.as_view(), name='whatsapp-bot-query'),
    path('whatsapp-bot/test-send/', WhatsAppBotTestSendView.as_view(), name='whatsapp-bot-test-send'),
    path('', include(router.urls)),
]
