from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django_filters import rest_framework as filters
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from bootstrap.models import Department
from finance.models import (
    BudgetLineItem, DepartmentalBudget, Requisition, RequisitionItem
)
from finance.serializers import (
    BudgetLineItemSerializer, DepartmentalBudgetSerializer,
    DepartmentSerializer, RequisitionApprovalSerializer,
    RequisitionCreateSerializer, RequisitionItemSerializer,
    RequisitionSerializer
)


class DepartmentFilter(filters.FilterSet):
    """Filter for Department"""
    is_active = filters.BooleanFilter(field_name='is_active')
    code = filters.CharFilter(field_name='code', lookup_expr='icontains')
    name = filters.CharFilter(field_name='name', lookup_expr='icontains')

    class Meta:
        model = Department
        fields = ['is_active', 'code', 'name']


class DepartmentViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Departments"""
    queryset = Department.objects.select_related('head_of_department').all()
    serializer_class = DepartmentSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = DepartmentFilter

    @swagger_auto_schema(
        operation_description="List all departments",
        responses={200: DepartmentSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new department",
        request_body=DepartmentSerializer,
        responses={201: DepartmentSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)


class DepartmentalBudgetFilter(filters.FilterSet):
    """Filter for Departmental Budget"""
    department_id = filters.NumberFilter(field_name='department__id')
    fiscal_year = filters.CharFilter(field_name='fiscal_year')
    acadyr = filters.CharFilter(field_name='acadyr')
    status = filters.CharFilter(field_name='status')

    class Meta:
        model = DepartmentalBudget
        fields = ['department_id', 'fiscal_year', 'acadyr', 'status']


class DepartmentalBudgetViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Departmental Budgets"""
    queryset = DepartmentalBudget.objects.select_related(
        'department', 'approved_by'
    ).prefetch_related('line_items').all()
    serializer_class = DepartmentalBudgetSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = DepartmentalBudgetFilter

    @swagger_auto_schema(
        operation_description="List all departmental budgets",
        responses={200: DepartmentalBudgetSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new departmental budget",
        request_body=DepartmentalBudgetSerializer,
        responses={201: DepartmentalBudgetSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Get budget statistics summary",
        responses={
            200: openapi.Response(
                description="Budget statistics",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'totalBudgets': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'totalAllocated': openapi.Schema(type=openapi.TYPE_NUMBER),
                        'totalSpent': openapi.Schema(type=openapi.TYPE_NUMBER),
                        'totalAvailable': openapi.Schema(type=openapi.TYPE_NUMBER),
                        'byStatus': openapi.Schema(type=openapi.TYPE_OBJECT),
                    }
                )
            )
        }
    )
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get budget statistics summary"""
        fiscal_year = request.query_params.get('fiscal_year')

        queryset = self.get_queryset()
        if fiscal_year:
            queryset = queryset.filter(fiscal_year=fiscal_year)

        # Aggregate statistics
        stats = queryset.aggregate(
            total_allocated=Sum('total_amount'),
            total_spent=Sum('amount_spent'),
            total_committed=Sum('amount_committed')
        )

        total_allocated = stats['total_allocated'] or Decimal('0')
        total_spent = stats['total_spent'] or Decimal('0')
        total_committed = stats['total_committed'] or Decimal('0')

        # Status breakdown
        status_counts = {}
        for budget_status in ['Draft', 'Submitted', 'Approved', 'Active', 'Closed']:
            status_counts[budget_status] = queryset.filter(status=budget_status).count()

        return Response({
            'totalBudgets': queryset.count(),
            'totalAllocated': str(total_allocated),
            'totalSpent': str(total_spent),
            'totalCommitted': str(total_committed),
            'totalAvailable': str(total_allocated - total_spent - total_committed),
            'byStatus': status_counts
        })

    @swagger_auto_schema(
        operation_description="Submit budget for approval",
        responses={200: DepartmentalBudgetSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        """Submit budget for approval"""
        budget = self.get_object()

        if budget.status != 'Draft':
            return Response(
                {"error": f"Cannot submit budget with status '{budget.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        budget.status = 'Submitted'
        budget.save()

        return Response({
            'message': 'Budget submitted for approval',
            'budget': DepartmentalBudgetSerializer(budget).data
        })

    @swagger_auto_schema(
        operation_description="Approve budget",
        responses={200: DepartmentalBudgetSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve budget"""
        budget = self.get_object()

        if budget.status != 'Submitted':
            return Response(
                {"error": f"Cannot approve budget with status '{budget.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        budget.status = 'Approved'
        budget.approved_by = request.user
        budget.approved_at = timezone.now()
        budget.save()

        return Response({
            'message': 'Budget approved successfully',
            'budget': DepartmentalBudgetSerializer(budget).data
        })

    @swagger_auto_schema(
        operation_description="Activate budget",
        responses={200: DepartmentalBudgetSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        """Activate budget for use"""
        budget = self.get_object()

        if budget.status != 'Approved':
            return Response(
                {"error": f"Cannot activate budget with status '{budget.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        budget.status = 'Active'
        budget.save()

        return Response({
            'message': 'Budget activated successfully',
            'budget': DepartmentalBudgetSerializer(budget).data
        })

    @swagger_auto_schema(
        operation_description="Add line items to budget",
        request_body=BudgetLineItemSerializer(many=True),
        responses={
            201: openapi.Response(
                description="Line items added",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'lineItems': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
            400: "Bad Request"
        }
    )
    @action(detail=True, methods=['post'])
    def add_line_items(self, request, pk=None):
        """Add line items to budget"""
        budget = self.get_object()

        if budget.status not in ['Draft', 'Submitted']:
            return Response(
                {"error": "Cannot add line items to approved/active budget"},
                status=status.HTTP_400_BAD_REQUEST
            )

        items_data = request.data if isinstance(request.data, list) else [request.data]
        created_items = []

        # Calculate total of new line items
        new_items_total = Decimal('0')
        for item_data in items_data:
            try:
                allocated_amount = Decimal(str(item_data.get('allocatedAmount', 0)))
                new_items_total += allocated_amount
            except (InvalidOperation, TypeError):
                pass

        # Get existing line items total
        existing_total = BudgetLineItem.objects.filter(budget=budget).aggregate(
            total=Sum('allocated_amount')
        )['total'] or Decimal('0')

        # Validate that total doesn't exceed budget
        if existing_total + new_items_total > budget.total_amount:
            return Response(
                {
                    "error": "Line items total exceeds budget amount",
                    "details": {
                        "budgetTotal": str(budget.total_amount),
                        "existingLineItemsTotal": str(existing_total),
                        "newLineItemsTotal": str(new_items_total),
                        "wouldBeTotal": str(existing_total + new_items_total),
                        "availableAmount": str(budget.total_amount - existing_total)
                    }
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            for item_data in items_data:
                try:
                    allocated_amount = Decimal(str(item_data.get('allocatedAmount', 0)))
                except (InvalidOperation, TypeError):
                    allocated_amount = Decimal('0')

                line_item = BudgetLineItem.objects.create(
                    budget=budget,
                    category=item_data.get('category'),
                    description=item_data.get('description'),
                    allocated_amount=allocated_amount
                )
                created_items.append(line_item)

        return Response({
            'message': f'Added {len(created_items)} line item(s)',
            'lineItems': BudgetLineItemSerializer(created_items, many=True).data
        }, status=status.HTTP_201_CREATED)


class RequisitionFilter(filters.FilterSet):
    """Filter for Requisition"""
    department_id = filters.NumberFilter(field_name='department__id')
    requested_by_id = filters.NumberFilter(field_name='requested_by__id')
    status = filters.CharFilter(field_name='status')
    priority = filters.CharFilter(field_name='priority')
    date_from = filters.DateFilter(field_name='created_at', lookup_expr='gte')
    date_to = filters.DateFilter(field_name='created_at', lookup_expr='lte')

    class Meta:
        model = Requisition
        fields = ['department_id', 'requested_by_id', 'status', 'priority', 'date_from', 'date_to']


class RequisitionViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Requisitions"""
    queryset = Requisition.objects.select_related(
        'department', 'budget', 'budget_line_item',
        'requested_by', 'hod_approved_by', 'finance_approved_by', 'fulfilled_by'
    ).prefetch_related('items').all()
    serializer_class = RequisitionSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = RequisitionFilter

    def get_serializer_class(self):
        if self.action == 'create':
            return RequisitionCreateSerializer
        return RequisitionSerializer

    @swagger_auto_schema(
        operation_description="Create a new requisition with items",
        request_body=RequisitionCreateSerializer,
        responses={201: RequisitionSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        """Create requisition with items"""
        serializer = RequisitionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        department = Department.objects.get(id=data['departmentId'])
        budget = None
        budget_line_item = None

        # Auto-attach the active budget for this department
        active_budgets = DepartmentalBudget.objects.filter(
            department=department,
            status='Active'
        )

        active_budget_count = active_budgets.count()

        if active_budget_count == 0:
            return Response(
                {"error": f"No active budget found for department '{department.name}'. Please create and activate a budget first."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if active_budget_count > 1:
            return Response(
                {"error": f"Multiple active budgets found for department '{department.name}'. Please ensure only one budget is active per department."},
                status=status.HTTP_400_BAD_REQUEST
            )

        budget = active_budgets.first()

        # Optional: If budgetLineItemId provided, use it (for future use)
        if data.get('budgetLineItemId'):
            budget_line_item = BudgetLineItem.objects.get(id=data['budgetLineItemId'])

        # Calculate total amount from items BEFORE creating requisition
        total_amount = Decimal('0')
        for item_data in data['items']:
            qty = Decimal(str(item_data['quantity']))
            price = Decimal(str(item_data['estimatedUnitPrice']))
            total_amount += qty * price

        # Check if requisition exceeds available budget
        available_balance = budget.total_amount - budget.amount_spent - budget.amount_committed
        if total_amount > available_balance:
            return Response(
                {
                    "error": "Requisition amount exceeds available budget",
                    "details": {
                        "requisitionAmount": str(total_amount),
                        "availableBudget": str(available_balance),
                        "budgetTotal": str(budget.total_amount),
                        "budgetSpent": str(budget.amount_spent),
                        "budgetCommitted": str(budget.amount_committed)
                    }
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            # Create requisition
            requisition = Requisition.objects.create(
                department=department,
                budget=budget,
                budget_line_item=budget_line_item,
                requested_by=request.user,
                title=data['title'],
                description=data.get('description', ''),
                justification=data['justification'],
                priority=data.get('priority', 'Medium'),
                needed_by_date=data.get('neededByDate'),
                notes=data.get('notes', ''),
                status='Draft',
                total_amount=total_amount
            )

            # Create items
            for item_data in data['items']:
                RequisitionItem.objects.create(
                    requisition=requisition,
                    item_name=item_data['itemName'],
                    description=item_data.get('description', ''),
                    quantity=item_data['quantity'],
                    unit=item_data.get('unit', 'pieces'),
                    estimated_unit_price=item_data['estimatedUnitPrice']
                )

        return Response(
            RequisitionSerializer(requisition).data,
            status=status.HTTP_201_CREATED
        )

    @swagger_auto_schema(
        operation_description="Get requisition statistics",
        responses={
            200: openapi.Response(
                description="Requisition statistics",
                schema=openapi.Schema(type=openapi.TYPE_OBJECT)
            )
        }
    )
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get requisition statistics"""
        queryset = self.get_queryset()

        # Filter by user's department if they're not admin/finance
        department_id = request.query_params.get('department_id')
        if department_id:
            queryset = queryset.filter(department_id=department_id)

        status_counts = {}
        for req_status in ['Draft', 'Submitted', 'HoD Approved', 'HoD Rejected',
                          'Finance Approved', 'Finance Rejected', 'Procurement',
                          'Fulfilled', 'Cancelled']:
            status_counts[req_status] = queryset.filter(status=req_status).count()

        total_amount = queryset.aggregate(total=Sum('total_amount'))['total'] or Decimal('0')
        pending_amount = queryset.filter(
            status__in=['Submitted', 'HoD Approved']
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0')

        return Response({
            'totalRequisitions': queryset.count(),
            'byStatus': status_counts,
            'totalAmount': str(total_amount),
            'pendingApprovalAmount': str(pending_amount)
        })

    @swagger_auto_schema(
        operation_description="Submit requisition for approval",
        responses={200: RequisitionSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        """Submit requisition for HoD approval"""
        requisition = self.get_object()

        if requisition.status != 'Draft':
            return Response(
                {"error": f"Cannot submit requisition with status '{requisition.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        requisition.status = 'Submitted'
        requisition.save()

        return Response({
            'message': 'Requisition submitted for approval',
            'requisition': RequisitionSerializer(requisition).data
        })

    @swagger_auto_schema(
        operation_description="HoD approval for requisition",
        request_body=RequisitionApprovalSerializer,
        responses={200: RequisitionSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def hod_approval(self, request, pk=None):
        """HoD approval/rejection of requisition"""
        requisition = self.get_object()

        if requisition.status != 'Submitted':
            return Response(
                {"error": f"Cannot process HoD approval for requisition with status '{requisition.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = RequisitionApprovalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action_type = serializer.validated_data['action']

        with transaction.atomic():
            if action_type == 'approve':
                requisition.status = 'HoD Approved'
                requisition.hod_approved_by = request.user
                requisition.hod_approved_at = timezone.now()
            else:
                requisition.status = 'HoD Rejected'
                requisition.hod_approved_by = request.user
                requisition.hod_approved_at = timezone.now()
                requisition.hod_rejection_reason = serializer.validated_data.get('rejectionReason', '')

            if serializer.validated_data.get('notes'):
                requisition.notes = (requisition.notes or '') + f"\nHoD: {serializer.validated_data['notes']}"

            requisition.save()

        message = 'approved' if action_type == 'approve' else 'rejected'
        return Response({
            'message': f'Requisition {message} by HoD',
            'requisition': RequisitionSerializer(requisition).data
        })

    @swagger_auto_schema(
        operation_description="Finance approval for requisition",
        request_body=RequisitionApprovalSerializer,
        responses={200: RequisitionSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def finance_approval(self, request, pk=None):
        """Finance approval/rejection of requisition"""
        requisition = self.get_object()

        if requisition.status != 'HoD Approved':
            return Response(
                {"error": f"Cannot process finance approval for requisition with status '{requisition.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = RequisitionApprovalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action_type = serializer.validated_data['action']

        with transaction.atomic():
            if action_type == 'approve':
                requisition.status = 'Finance Approved'
                requisition.finance_approved_by = request.user
                requisition.finance_approved_at = timezone.now()

                # Commit amount to budget if linked
                if requisition.budget:
                    requisition.budget.amount_committed += requisition.total_amount
                    requisition.budget.save()
                if requisition.budget_line_item:
                    requisition.budget_line_item.committed_amount += requisition.total_amount
                    requisition.budget_line_item.save()
            else:
                requisition.status = 'Finance Rejected'
                requisition.finance_approved_by = request.user
                requisition.finance_approved_at = timezone.now()
                requisition.finance_rejection_reason = serializer.validated_data.get('rejectionReason', '')

            if serializer.validated_data.get('notes'):
                requisition.notes = (requisition.notes or '') + f"\nFinance: {serializer.validated_data['notes']}"

            requisition.save()

        message = 'approved' if action_type == 'approve' else 'rejected'
        return Response({
            'message': f'Requisition {message} by Finance',
            'requisition': RequisitionSerializer(requisition).data
        })

    @swagger_auto_schema(
        operation_description="Mark requisition as fulfilled",
        responses={200: RequisitionSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def fulfill(self, request, pk=None):
        """Mark requisition as fulfilled"""
        requisition = self.get_object()

        if requisition.status not in ['Finance Approved', 'Procurement']:
            return Response(
                {"error": f"Cannot fulfill requisition with status '{requisition.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            requisition.status = 'Fulfilled'
            requisition.fulfilled_by = request.user
            requisition.fulfilled_at = timezone.now()
            requisition.save()

            # Move committed to spent
            if requisition.budget:
                requisition.budget.amount_committed -= requisition.total_amount
                requisition.budget.amount_spent += requisition.total_amount
                requisition.budget.save()
            if requisition.budget_line_item:
                requisition.budget_line_item.committed_amount -= requisition.total_amount
                requisition.budget_line_item.spent_amount += requisition.total_amount
                requisition.budget_line_item.save()

        return Response({
            'message': 'Requisition fulfilled successfully',
            'requisition': RequisitionSerializer(requisition).data
        })

    @swagger_auto_schema(
        operation_description="Cancel requisition",
        responses={200: RequisitionSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel requisition"""
        requisition = self.get_object()

        if requisition.status in ['Fulfilled', 'Cancelled']:
            return Response(
                {"error": f"Cannot cancel requisition with status '{requisition.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            # Release committed amount if applicable
            if requisition.status == 'Finance Approved' and requisition.budget:
                requisition.budget.amount_committed -= requisition.total_amount
                requisition.budget.save()
            if requisition.status == 'Finance Approved' and requisition.budget_line_item:
                requisition.budget_line_item.committed_amount -= requisition.total_amount
                requisition.budget_line_item.save()

            requisition.status = 'Cancelled'
            requisition.save()

        return Response({
            'message': 'Requisition cancelled',
            'requisition': RequisitionSerializer(requisition).data
        })
