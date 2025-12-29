"""
BOT Management Views

Admin views for managing:
- Categories
- Items
- Brands
- Size Variants
- Requirement Templates
- Clearance Assignments
"""

from django.db import transaction
from django_filters import rest_framework as filters
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from bot.models import (BotBrand, BotCategory, BotClearanceAssignment, BotItem,
                        BotRequirementItem, BotRequirementTemplate,
                        BotSizeVariant)
from bot.serializers import (BotBrandCreateSerializer, BotBrandSerializer,
                             BotCategorySerializer,
                             BotClearanceAssignmentCreateSerializer,
                             BotClearanceAssignmentDetailSerializer,
                             BotClearanceAssignmentListSerializer,
                             BotItemCreateSerializer, BotItemDetailSerializer,
                             BotItemListSerializer,
                             BotRequirementItemSerializer,
                             BotRequirementTemplateCreateSerializer,
                             BotRequirementTemplateDetailSerializer,
                             BotRequirementTemplateListSerializer,
                             BotSizeVariantSerializer)


class BotCategoryFilter(filters.FilterSet):
    """Filter for BOT Categories"""
    is_active = filters.NumberFilter(field_name='is_active')
    code = filters.CharFilter(field_name='code', lookup_expr='icontains')
    name = filters.CharFilter(field_name='name', lookup_expr='icontains')

    class Meta:
        model = BotCategory
        fields = ['is_active', 'code', 'name']


class BotCategoryViewSet(viewsets.ModelViewSet):
    """ViewSet for managing BOT Categories"""
    queryset = BotCategory.objects.all()
    serializer_class = BotCategorySerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = BotCategoryFilter

    @swagger_auto_schema(
        operation_description="List all BOT categories with filtering",
        responses={200: BotCategorySerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new BOT category",
        request_body=BotCategorySerializer,
        responses={201: BotCategorySerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)


class BotItemFilter(filters.FilterSet):
    """Filter for BOT Items"""
    category = filters.NumberFilter(field_name='category')
    is_active = filters.NumberFilter(field_name='is_active')
    item_type = filters.CharFilter(field_name='item_type')
    has_size = filters.BooleanFilter(field_name='has_size')
    has_brands = filters.BooleanFilter(field_name='has_brands')
    name = filters.CharFilter(field_name='name', lookup_expr='icontains')
    code = filters.CharFilter(field_name='code', lookup_expr='icontains')

    class Meta:
        model = BotItem
        fields = ['category', 'is_active', 'item_type', 'has_size', 'has_brands', 'name', 'code']


class BotItemViewSet(viewsets.ModelViewSet):
    """ViewSet for managing BOT Items"""
    queryset = BotItem.objects.select_related('category').all()
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = BotItemFilter

    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'list':
            return BotItemListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return BotItemCreateSerializer
        return BotItemDetailSerializer

    @swagger_auto_schema(
        operation_description="List all BOT items with filtering",
        responses={200: BotItemListSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Get BOT item details (includes brands and sizes)",
        responses={200: BotItemDetailSerializer, 404: "Not Found"}
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new BOT item",
        request_body=BotItemCreateSerializer,
        responses={201: BotItemDetailSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        return Response(
            BotItemDetailSerializer(instance).data,
            status=status.HTTP_201_CREATED
        )


class BotBrandFilter(filters.FilterSet):
    """Filter for BOT Brands"""
    bot_item = filters.NumberFilter(field_name='bot_item')
    is_active = filters.NumberFilter(field_name='is_active')
    is_available = filters.BooleanFilter(field_name='is_available')
    is_default = filters.BooleanFilter(field_name='is_default')

    class Meta:
        model = BotBrand
        fields = ['bot_item', 'is_active', 'is_available', 'is_default']


class BotBrandViewSet(viewsets.ModelViewSet):
    """ViewSet for managing BOT Brands"""
    queryset = BotBrand.objects.select_related('bot_item').all()
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = BotBrandFilter

    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action in ['create', 'update', 'partial_update']:
            return BotBrandCreateSerializer
        return BotBrandSerializer

    @swagger_auto_schema(
        operation_description="List all BOT brands with filtering",
        responses={200: BotBrandSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new BOT brand",
        request_body=BotBrandCreateSerializer,
        responses={201: BotBrandSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        return Response(
            BotBrandSerializer(instance).data,
            status=status.HTTP_201_CREATED
        )

    @swagger_auto_schema(
        operation_description="Update brand stock quantity",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['quantity'],
            properties={
                'quantity': openapi.Schema(type=openapi.TYPE_INTEGER, description='New stock quantity'),
            }
        ),
        responses={200: BotBrandSerializer, 404: "Not Found", 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def update_stock(self, request, pk=None):
        """Update stock quantity for a brand"""
        brand = self.get_object()
        quantity = request.data.get('quantity')

        if quantity is None:
            return Response(
                {'error': 'Quantity is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            quantity = int(quantity)
        except (ValueError, TypeError):
            return Response(
                {'error': 'Quantity must be an integer'},
                status=status.HTTP_400_BAD_REQUEST
            )

        brand.stock_quantity = quantity
        brand.save()

        return Response(BotBrandSerializer(brand).data, status=status.HTTP_200_OK)


class BotSizeVariantFilter(filters.FilterSet):
    """Filter for BOT Size Variants"""
    bot_item = filters.NumberFilter(field_name='bot_item')
    is_active = filters.NumberFilter(field_name='is_active')

    class Meta:
        model = BotSizeVariant
        fields = ['bot_item', 'is_active']


class BotSizeVariantViewSet(viewsets.ModelViewSet):
    """ViewSet for managing BOT Size Variants"""
    queryset = BotSizeVariant.objects.select_related('bot_item').all()
    serializer_class = BotSizeVariantSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = BotSizeVariantFilter

    @swagger_auto_schema(
        operation_description="List all size variants with filtering",
        responses={200: BotSizeVariantSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class BotRequirementTemplateFilter(filters.FilterSet):
    """Filter for BOT Requirement Templates"""
    school_class = filters.NumberFilter(field_name='school_class')
    term = filters.NumberFilter(field_name='term')
    acadyr = filters.CharFilter(field_name='acadyr')
    boarding_type = filters.CharFilter(field_name='boarding_type')
    gender = filters.CharFilter(field_name='gender')
    is_active = filters.NumberFilter(field_name='is_active')

    class Meta:
        model = BotRequirementTemplate
        fields = ['school_class', 'term', 'acadyr', 'boarding_type', 'gender', 'is_active']


class BotRequirementTemplateViewSet(viewsets.ModelViewSet):
    """ViewSet for managing BOT Requirement Templates"""
    queryset = BotRequirementTemplate.objects.select_related('school_class', 'term').all()
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = BotRequirementTemplateFilter

    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'list':
            return BotRequirementTemplateListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return BotRequirementTemplateCreateSerializer
        return BotRequirementTemplateDetailSerializer

    @swagger_auto_schema(
        operation_description="List all requirement templates with filtering",
        responses={200: BotRequirementTemplateListSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Get requirement template details (includes items)",
        responses={200: BotRequirementTemplateDetailSerializer, 404: "Not Found"}
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new requirement template",
        request_body=BotRequirementTemplateCreateSerializer,
        responses={201: BotRequirementTemplateDetailSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        return Response(
            BotRequirementTemplateDetailSerializer(instance).data,
            status=status.HTTP_201_CREATED
        )


class BotRequirementItemFilter(filters.FilterSet):
    """Filter for BOT Requirement Items"""
    requirement_template = filters.NumberFilter(field_name='requirement_template')
    bot_item = filters.NumberFilter(field_name='bot_item')
    is_mandatory = filters.BooleanFilter(field_name='is_mandatory')

    class Meta:
        model = BotRequirementItem
        fields = ['requirement_template', 'bot_item', 'is_mandatory']


class BotRequirementItemViewSet(viewsets.ModelViewSet):
    """ViewSet for managing BOT Requirement Items"""
    queryset = BotRequirementItem.objects.select_related('requirement_template', 'bot_item').all()
    serializer_class = BotRequirementItemSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = BotRequirementItemFilter

    @swagger_auto_schema(
        operation_description="List all requirement items with filtering",
        responses={200: BotRequirementItemSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class BotClearanceAssignmentFilter(filters.FilterSet):
    """Filter for BOT Clearance Assignments"""
    student = filters.CharFilter(field_name='student__spc')
    botpc = filters.CharFilter(field_name='botpc')
    status = filters.CharFilter(field_name='status')
    term = filters.NumberFilter(field_name='term')
    acadyr = filters.CharFilter(field_name='acadyr')

    class Meta:
        model = BotClearanceAssignment
        fields = ['student', 'botpc', 'status', 'term', 'acadyr']


class BotClearanceAssignmentViewSet(viewsets.ModelViewSet):
    """ViewSet for managing BOT Clearance Assignments"""
    queryset = BotClearanceAssignment.objects.select_related(
        'student', 'requirement_template', 'term', 'assigned_by'
    ).all()
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = BotClearanceAssignmentFilter

    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'list':
            return BotClearanceAssignmentListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return BotClearanceAssignmentCreateSerializer
        return BotClearanceAssignmentDetailSerializer

    @swagger_auto_schema(
        operation_description="List all clearance assignments with filtering",
        responses={200: BotClearanceAssignmentListSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Get clearance assignment details (includes selections)",
        responses={200: BotClearanceAssignmentDetailSerializer, 404: "Not Found"}
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new clearance assignment",
        request_body=BotClearanceAssignmentCreateSerializer,
        responses={201: BotClearanceAssignmentDetailSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        return Response(
            BotClearanceAssignmentDetailSerializer(instance).data,
            status=status.HTTP_201_CREATED
        )

    @swagger_auto_schema(
        operation_description="Bulk create clearance assignments for students",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['student_spcs', 'requirement_template', 'term', 'acadyr'],
            properties={
                'student_spcs': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(type=openapi.TYPE_STRING),
                    description='List of student SPCs'
                ),
                'requirement_template': openapi.Schema(type=openapi.TYPE_INTEGER),
                'term': openapi.Schema(type=openapi.TYPE_INTEGER),
                'acadyr': openapi.Schema(type=openapi.TYPE_STRING),
                'payment_deadline': openapi.Schema(type=openapi.TYPE_STRING, format='date'),
                'pickup_deadline': openapi.Schema(type=openapi.TYPE_STRING, format='date'),
                'notes': openapi.Schema(type=openapi.TYPE_STRING),
            }
        ),
        responses={
            201: openapi.Response(
                description="Assignments created",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'created_count': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'assignments': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
            400: "Bad Request"
        }
    )
    @action(detail=False, methods=['post'])
    def bulk_create(self, request):
        """Bulk create clearance assignments for multiple students"""
        from enrollment.models import Student

        student_spcs = request.data.get('student_spcs', [])
        requirement_template_id = request.data.get('requirement_template')
        term_id = request.data.get('term')
        acadyr = request.data.get('acadyr')
        payment_deadline = request.data.get('payment_deadline')
        pickup_deadline = request.data.get('pickup_deadline')
        notes = request.data.get('notes', '')

        if not student_spcs or not requirement_template_id or not term_id or not acadyr:
            return Response(
                {'error': 'student_spcs, requirement_template, term, and acadyr are required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate requirement template exists before processing
        try:
            requirement_template = BotRequirementTemplate.objects.get(id=requirement_template_id)
        except BotRequirementTemplate.DoesNotExist:
            return Response(
                {'error': f'Requirement template {requirement_template_id} not found'},
                status=status.HTTP_400_BAD_REQUEST
            )

        created_assignments = []

        with transaction.atomic():
            for spc in student_spcs:
                try:
                    student = Student.objects.get(spc=spc)

                    # Check if assignment already exists
                    existing = BotClearanceAssignment.objects.filter(
                        student=student,
                        requirement_template=requirement_template,
                        term_id=term_id,
                        acadyr=acadyr
                    ).first()

                    if existing:
                        continue

                    assignment = BotClearanceAssignment.objects.create(
                        student=student,
                        requirement_template=requirement_template,
                        term_id=term_id,
                        acadyr=acadyr,
                        assigned_by=request.user,
                        payment_deadline=payment_deadline,
                        pickup_deadline=pickup_deadline,
                        notes=notes
                    )
                    created_assignments.append(assignment)

                except Student.DoesNotExist:
                    continue

        serializer = BotClearanceAssignmentListSerializer(created_assignments, many=True)
        return Response({
            'message': f'Created {len(created_assignments)} assignments',
            'created_count': len(created_assignments),
            'assignments': serializer.data
        }, status=status.HTTP_201_CREATED)
