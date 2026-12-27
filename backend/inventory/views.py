from decimal import Decimal
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, F, Q, Sum
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import (
    IsInventoryManager,
    IsProductOwnerOrInventoryManager,
)
from accounting.models import FinancialAccount
from .excel_pdf import (
    build_inventory_excel_template,
    build_inventory_pdf,
    import_inventory_from_excel,
)
from .models import Brand, Category, InventoryMovement, Product, Purchase, Supplier
from .oem_catalog import lookup_oem_compatibility
from .serializers import (
    BrandSerializer,
    CategorySerializer,
    InventoryMovementSerializer,
    ProductCashierSerializer,
    ProductInventorySerializer,
    PurchaseSerializer,
    ReceivePurchaseSerializer,
    StockAdjustSerializer,
    SupplierSerializer,
)
from .services import adjust_product_stock, receive_purchase


def _destroy_protected_taxonomy(instance, noun: str):
    product_count = instance.products.count()
    if hasattr(instance, 'shared_products'):
        product_count += instance.shared_products.exclude(brand=instance).count()
    if product_count > 0:
        return Response(
            {
                'detail': (
                    f'No puedes eliminar la {noun} "{instance.name}" porque tiene '
                    f'{product_count} repuesto(s) asociado(s). Reasígnalos primero en Inventario.'
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        instance.delete()
    except ProtectedError:
        return Response(
            {
                'detail': (
                    f'No puedes eliminar la {noun} "{instance.name}" porque está vinculada a repuestos existentes.'
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    return Response(status=status.HTTP_204_NO_CONTENT)


class BrandViewSet(viewsets.ModelViewSet):
    queryset = Brand.objects.annotate(products_count=Count('products')).order_by('display_order', 'name')
    serializer_class = BrandSerializer
    permission_classes = [IsInventoryManager]
    pagination_class = None

    def destroy(self, request, *args, **kwargs):
        return _destroy_protected_taxonomy(self.get_object(), 'marca')


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.annotate(products_count=Count('products')).order_by('display_order', 'name')
    serializer_class = CategorySerializer
    permission_classes = [IsInventoryManager]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    pagination_class = None

    def perform_update(self, serializer):
        clear_image = str(self.request.data.get('clear_image', '')).lower() in {'1', 'true', 'yes'}
        instance = serializer.save()
        if clear_image and instance.image:
            instance.image.delete(save=False)
            instance.image = None
            instance.save(update_fields=['image'])

    def destroy(self, request, *args, **kwargs):
        return _destroy_protected_taxonomy(self.get_object(), 'categoría')


class SupplierViewSet(viewsets.ModelViewSet):
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    permission_classes = [IsInventoryManager]
    pagination_class = None


class ProductInventoryViewSet(viewsets.ModelViewSet):
    queryset = (
        Product.objects.select_related('brand', 'category', 'owner')
        .prefetch_related('compatible_brands')
        .all()
    )
    permission_classes = [IsProductOwnerOrInventoryManager]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_serializer_class(self):
        user = self.request.user
        if user.is_authenticated and user.role == User.Role.CAJERO and not user.is_superuser:
            return ProductCashierSerializer
        return ProductInventorySerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_authenticated and user.role == User.Role.SOCIO and not user.is_superuser:
            qs = qs.filter(owner=user)
        else:
            owner_id = self.request.query_params.get('owner')
            if owner_id:
                qs = qs.filter(owner_id=owner_id)
            partner_code = self.request.query_params.get('partner_code')
            if partner_code:
                qs = qs.filter(owner__partner_code__iexact=partner_code.strip())

        q = (self.request.query_params.get('q') or '').strip()
        if q:
            for token in q.split():
                qs = qs.filter(
                    Q(name__icontains=token)
                    | Q(reference__icontains=token)
                    | Q(oem_code__icontains=token)
                    | Q(alt_oem_codes__icontains=token)
                    | Q(subtitle__icontains=token)
                    | Q(compatible_vehicles__icontains=token)
                    | Q(brand__name__icontains=token)
                    | Q(compatible_brands__name__icontains=token)
                )
        brand = self.request.query_params.get('brand')
        if brand:
            qs = qs.filter(
                Q(brand__name__iexact=brand) | Q(compatible_brands__name__iexact=brand)
            )
        low_stock = self.request.query_params.get('low_stock')
        if low_stock in {'1', 'true', 'True'}:
            qs = qs.filter(stock_quantity__lte=F('min_stock_alert'))
        return qs.distinct()

    def perform_create(self, serializer):
        user = self.request.user
        if user.role == User.Role.SOCIO and not user.is_superuser:
            serializer.save(owner=user)
        else:
            serializer.save()

    def perform_update(self, serializer):
        clear_image = str(self.request.data.get('clear_image', '')).lower() in {'1', 'true', 'yes'}
        instance = serializer.save()
        if clear_image and instance.image:
            instance.image.delete(save=False)
            instance.image = None
            instance.save(update_fields=['image'])

    @action(detail=False, methods=['post'], url_path='lookup-oem')
    def lookup_oem(self, request):
        oem_code = request.data.get('oem_code', '')
        part_name = request.data.get('name', '')
        result = lookup_oem_compatibility(oem_code=oem_code, part_name=part_name)
        return Response(result, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'], url_path='low-stock')
    def low_stock(self, request):
        qs = self.get_queryset().filter(stock_quantity__lte=F('min_stock_alert'))
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'], url_path='adjust-stock')
    def adjust_stock(self, request):
        serializer = StockAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            product = Product.objects.get(pk=data['product_id'])
            if (
                request.user.role == User.Role.SOCIO
                and not request.user.is_superuser
                and product.owner_id != request.user.id
            ):
                return Response(
                    {'detail': 'Solo puedes ajustar el stock de tus propios repuestos.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            movement = adjust_product_stock(
                product=product,
                quantity_delta=data['quantity_delta'],
                movement_type=data['movement_type'],
                reference_doc=data.get('reference_doc', ''),
                notes=data.get('notes', ''),
                actor=request.user,
            )
        except Product.DoesNotExist:
            return Response(
                {'detail': 'Repuesto no encontrado.'}, status=status.HTTP_404_NOT_FOUND
            )
        except DjangoValidationError as exc:
            return Response({'detail': exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        return Response(InventoryMovementSerializer(movement).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'], url_path='excel-template')
    def excel_template(self, request):
        user = request.user
        is_management = user.is_superuser or user.role in {
            User.Role.ADMINISTRADOR,
            User.Role.OWNER,
            User.Role.DEV,
        }
        with_data = request.query_params.get('with_data', 'false').lower() in {'1', 'true', 'yes'}
        existing = self.get_queryset() if with_data else None
        xls_bytes = build_inventory_excel_template(
            user=user,
            include_owner_column=is_management,
            existing_products=existing,
        )
        resp = HttpResponse(
            xls_bytes,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        filename = 'inventario_northline.xlsx' if with_data else 'plantilla_inventario_northline.xlsx'
        resp['Content-Disposition'] = f'attachment; filename="{filename}"'
        return resp

    @action(detail=False, methods=['post'], url_path='import-excel')
    def import_excel(self, request):
        if request.user.role == User.Role.CAJERO and not request.user.is_superuser:
            return Response(
                {'detail': 'El rol Cajero no puede importar inventario.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        upload = request.FILES.get('file')
        if not upload:
            return Response(
                {'detail': 'Adjunta un archivo Excel (.xlsx) en el campo "file".'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            summary = import_inventory_from_excel(file_obj=upload, actor=request.user)
        except DjangoValidationError as exc:
            return Response(
                {'detail': exc.messages[0], 'errors': exc.messages},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(summary, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'], url_path='export-pdf')
    def export_pdf(self, request):
        user = request.user
        qs = self.get_queryset()
        include_costs = user.is_superuser or user.role != User.Role.CAJERO
        if user.role == User.Role.SOCIO and not user.is_superuser:
            subtitle = f'Socio: {user.display_name} · Código SKU: {user.partner_code or "S/C"}'
        else:
            subtitle = 'Inventario General de Repuestos'
        pdf_bytes = build_inventory_pdf(
            products_qs=qs,
            title='Inventario de Repuestos',
            subtitle=subtitle,
            include_costs=include_costs,
        )
        resp = HttpResponse(pdf_bytes, content_type='application/pdf')
        resp['Content-Disposition'] = 'attachment; filename="inventario_northline.pdf"'
        return resp


class InventoryMovementViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = InventoryMovement.objects.select_related('product', 'product__owner', 'created_by').all()
    serializer_class = InventoryMovementSerializer
    permission_classes = [IsInventoryManager]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_authenticated and user.role == User.Role.SOCIO and not user.is_superuser:
            qs = qs.filter(product__owner=user)
        product_id = self.request.query_params.get('product')
        if product_id:
            qs = qs.filter(product_id=product_id)
        return qs


class PurchaseViewSet(viewsets.ModelViewSet):
    queryset = Purchase.objects.select_related('supplier', 'created_by').prefetch_related(
        'items__product'
    )
    serializer_class = PurchaseSerializer
    permission_classes = [IsInventoryManager]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['post'], url_path='receive')
    def receive(self, request, pk=None):
        purchase = self.get_object()
        serializer = ReceivePurchaseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account = None
        acc_id = serializer.validated_data.get('financial_account_id')
        if acc_id is not None:
            try:
                account = FinancialAccount.objects.get(pk=acc_id, is_active=True)
            except FinancialAccount.DoesNotExist:
                return Response(
                    {'detail': 'Cuenta financiera no encontrada o inactiva.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        try:
            updated = receive_purchase(
                purchase=purchase,
                actor=request.user,
                financial_account=account,
                exchange_rate=serializer.validated_data.get('exchange_rate'),
                apply_igtf=serializer.validated_data.get('apply_igtf', False),
            )
        except DjangoValidationError as exc:
            return Response({'detail': exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

        return Response(PurchaseSerializer(updated).data)


class InventoryValuationView(APIView):
    permission_classes = [IsInventoryManager]

    def get(self, request):
        user = request.user
        products = Product.objects.filter(is_active=True)
        if user.role == User.Role.SOCIO and not user.is_superuser:
            products = products.filter(owner=user)
        total_units = products.aggregate(u=Sum('stock_quantity'))['u'] or 0
        low_stock_count = products.filter(stock_quantity__lte=F('min_stock_alert')).count()
        retail_value = sum(
            (p.price_usd * p.stock_quantity for p in products), Decimal('0.00')
        )
        payload = {
            'active_skus': products.count(),
            'total_units': total_units,
            'low_stock_alerts': low_stock_count,
            'retail_valuation_usd': str(retail_value),
        }
        if user.role != User.Role.CAJERO or user.is_superuser:
            cost_value = sum(
                (p.cost_usd * p.stock_quantity for p in products), Decimal('0.00')
            )
            payload['cost_valuation_usd'] = str(cost_value)
            payload['projected_gross_margin_usd'] = str(retail_value - cost_value)

        return Response(payload)
