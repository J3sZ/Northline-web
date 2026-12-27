from django.conf import settings
from django.contrib import admin
from django.db import connection
from django.http import HttpResponse
from django.urls import include, path, re_path
from django.views.static import serve
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

admin.site.site_header = 'Northline Auto Parts — ERP y Tienda Online'
admin.site.site_title = 'Northline Admin'
admin.site.index_title = 'Contabilidad, Ventas, Inventario y Roles'


def serve_frontend_spa(request):
    """
    Sirve el build de producción de React (frontend/dist/index.html) en la raíz
    y en rutas SPA (/catalogo, etc.), ideal para exponer un único servicio detrás
    de Cloudflare Tunnels en northlineautoparts.com.
    """
    index_file = settings.FRONTEND_DIST_DIR / 'index.html'
    if index_file.exists():
        return HttpResponse(index_file.read_bytes(), content_type='text/html; charset=utf-8')
    return HttpResponse(
        'Frontend aún no compilado. Ejecuta `npm.cmd run build` en frontend/ o usa http://localhost:5173/.',
        status=503,
        content_type='text/plain; charset=utf-8',
    )


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except Exception:
        return Response({'status': 'error', 'database': 'unavailable'}, status=503)
    return Response({'status': 'ok', 'database': 'ok'})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/health/', health_check, name='api-health'),
    path('api/', include('accounts.urls')),
    path('api/inventory/', include('inventory.urls')),
    path('api/accounting/', include('accounting.urls')),
    path('api/sales/', include('sales.urls')),
    path('api/reports/', include('sales.report_urls')),
    path('api/store/', include('storefront.urls')),
    # Archivos compilados del frontend React
    re_path(
        r'^assets/(?P<path>.*)$',
        serve,
        {'document_root': settings.FRONTEND_DIST_DIR / 'assets'},
    ),
    re_path(
        r'^images/(?P<path>.*)$',
        serve,
        {'document_root': settings.FRONTEND_DIST_DIR / 'images'},
    ),
    re_path(
        r'^(?P<path>(?:favicon\.svg|icons\.svg|robots\.txt))$',
        serve,
        {'document_root': settings.FRONTEND_DIST_DIR},
    ),
    re_path(
        r'^media/(?P<path>.*)$',
        serve,
        {'document_root': settings.MEDIA_ROOT},
    ),
]

if settings.DEBUG:
    urlpatterns += [
        path('api/schema/', SpectacularAPIView.as_view(), name='api-schema'),
        path('api/docs/', SpectacularSwaggerView.as_view(url_name='api-schema'), name='api-docs'),
    ]

# Catch-all SPA: /, /catalogo y rutas del frontend sin interceptar /api/, /admin/, /media/, /static/
urlpatterns += [
    re_path(
        r'^(?!admin/|api/|static/|media/|assets/|images/).*$',
        serve_frontend_spa,
        name='frontend-spa',
    ),
]
