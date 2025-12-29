from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django_filters import rest_framework as filters
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.models import User
from bootstrap.models import Department
from finance.models import PayrollDeductionType, PayrollLineItem, StaffPayroll
from finance.serializers import (
    BulkPayrollGenerateSerializer, PayrollApprovalSerializer,
    PayrollCreateSerializer, PayrollDeductionTypeSerializer,
    PayrollLineItemSerializer, PayrollPaymentSerializer,
    PayrollSummarySerializer, StaffPayrollSerializer
)


class PayrollDeductionTypeFilter(filters.FilterSet):
    """Filter for Payroll Deduction Type"""
    item_type = filters.CharFilter(field_name='item_type')
    is_active = filters.BooleanFilter(field_name='is_active')
    is_mandatory = filters.BooleanFilter(field_name='is_mandatory')
    code = filters.CharFilter(field_name='code', lookup_expr='icontains')

    class Meta:
        model = PayrollDeductionType
        fields = ['item_type', 'is_active', 'is_mandatory', 'code']


class PayrollDeductionTypeViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Payroll Deduction Types (Allowances & Deductions)"""
    queryset = PayrollDeductionType.objects.all()
    serializer_class = PayrollDeductionTypeSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = PayrollDeductionTypeFilter

    @swagger_auto_schema(
        operation_description="List all deduction types",
        responses={200: PayrollDeductionTypeSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new deduction type",
        request_body=PayrollDeductionTypeSerializer,
        responses={201: PayrollDeductionTypeSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Get mandatory deductions/allowances",
        responses={200: PayrollDeductionTypeSerializer(many=True)}
    )
    @action(detail=False, methods=['get'])
    def mandatory(self, request):
        """Get all mandatory deduction types"""
        mandatory_types = self.get_queryset().filter(is_mandatory=True, is_active=True)
        serializer = PayrollDeductionTypeSerializer(mandatory_types, many=True)
        return Response(serializer.data)


class StaffPayrollFilter(filters.FilterSet):
    """Filter for Staff Payroll"""
    staff_id = filters.NumberFilter(field_name='staff__id')
    department_id = filters.NumberFilter(field_name='department__id')
    payroll_month = filters.DateFilter(field_name='payroll_month')
    payroll_month_from = filters.DateFilter(field_name='payroll_month', lookup_expr='gte')
    payroll_month_to = filters.DateFilter(field_name='payroll_month', lookup_expr='lte')
    status = filters.CharFilter(field_name='status')

    class Meta:
        model = StaffPayroll
        fields = ['staff_id', 'department_id', 'payroll_month', 'payroll_month_from',
                  'payroll_month_to', 'status']


class StaffPayrollViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Staff Payroll"""
    queryset = StaffPayroll.objects.select_related(
        'staff', 'department', 'approved_by'
    ).prefetch_related('line_items').all()
    serializer_class = StaffPayrollSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = StaffPayrollFilter

    def get_serializer_class(self):
        if self.action == 'create':
            return PayrollCreateSerializer
        return StaffPayrollSerializer

    @swagger_auto_schema(
        operation_description="Create payroll record for a staff member",
        request_body=PayrollCreateSerializer,
        responses={201: StaffPayrollSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        """Create payroll with line items"""
        serializer = PayrollCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        staff = User.objects.get(id=data['staffId'])
        department = None
        if data.get('departmentId'):
            department = Department.objects.get(id=data['departmentId'])

        with transaction.atomic():
            # Create payroll
            payroll = StaffPayroll.objects.create(
                staff=staff,
                department=department,
                payroll_month=data['payrollMonth'],
                basic_salary=data['basicSalary'],
                notes=data.get('notes', ''),
                status='Draft'
            )

            # Create line items and calculate totals
            total_allowances = Decimal('0')
            total_deductions = Decimal('0')

            for item_data in data.get('lineItems', []):
                amount = Decimal(str(item_data['amount']))

                # If percentage, calculate actual amount
                if item_data.get('isPercentage'):
                    percentage = Decimal(str(item_data.get('percentageValue', amount)))
                    amount = (payroll.basic_salary * percentage) / 100

                PayrollLineItem.objects.create(
                    payroll=payroll,
                    item_type=item_data['itemType'],
                    name=item_data['name'],
                    amount=amount,
                    is_percentage=item_data.get('isPercentage', False),
                    percentage_value=item_data.get('percentageValue'),
                    description=item_data.get('description', '')
                )

                if item_data['itemType'] == 'Allowance':
                    total_allowances += amount
                else:
                    total_deductions += amount

            # Apply mandatory deductions if requested
            if request.data.get('applyMandatoryDeductions', True):
                mandatory_types = PayrollDeductionType.objects.filter(
                    is_mandatory=True, is_active=True
                )
                for deduction_type in mandatory_types:
                    amount = deduction_type.default_amount or Decimal('0')
                    if deduction_type.is_percentage and deduction_type.percentage_value:
                        amount = (payroll.basic_salary * deduction_type.percentage_value) / 100

                    PayrollLineItem.objects.create(
                        payroll=payroll,
                        item_type=deduction_type.item_type,
                        name=deduction_type.name,
                        amount=amount,
                        is_percentage=deduction_type.is_percentage,
                        percentage_value=deduction_type.percentage_value,
                        description=f"Mandatory {deduction_type.item_type.lower()}"
                    )

                    if deduction_type.item_type == 'Allowance':
                        total_allowances += amount
                    else:
                        total_deductions += amount

            payroll.total_allowances = total_allowances
            payroll.total_deductions = total_deductions
            payroll.save()  # This will auto-calculate gross and net

        return Response(
            StaffPayrollSerializer(payroll).data,
            status=status.HTTP_201_CREATED
        )

    @swagger_auto_schema(
        operation_description="Get payroll statistics for a month",
        responses={
            200: openapi.Response(
                description="Payroll statistics",
                schema=openapi.Schema(type=openapi.TYPE_OBJECT)
            )
        }
    )
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get payroll statistics"""
        payroll_month = request.query_params.get('payroll_month')
        department_id = request.query_params.get('department_id')

        queryset = self.get_queryset()
        if payroll_month:
            queryset = queryset.filter(payroll_month=payroll_month)
        if department_id:
            queryset = queryset.filter(department_id=department_id)

        stats = queryset.aggregate(
            total_basic=Sum('basic_salary'),
            total_allowances=Sum('total_allowances'),
            total_deductions=Sum('total_deductions'),
            total_gross=Sum('gross_salary'),
            total_net=Sum('net_salary')
        )

        # Status breakdown
        status_counts = {}
        for payroll_status in ['Draft', 'Pending Approval', 'Approved', 'Paid', 'Cancelled']:
            status_counts[payroll_status] = queryset.filter(status=payroll_status).count()

        return Response({
            'totalRecords': queryset.count(),
            'totalBasicSalary': str(stats['total_basic'] or Decimal('0')),
            'totalAllowances': str(stats['total_allowances'] or Decimal('0')),
            'totalDeductions': str(stats['total_deductions'] or Decimal('0')),
            'totalGrossSalary': str(stats['total_gross'] or Decimal('0')),
            'totalNetSalary': str(stats['total_net'] or Decimal('0')),
            'byStatus': status_counts
        })

    @swagger_auto_schema(
        operation_description="Submit payroll for approval",
        responses={200: StaffPayrollSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        """Submit payroll for approval"""
        payroll = self.get_object()

        if payroll.status != 'Draft':
            return Response(
                {"error": f"Cannot submit payroll with status '{payroll.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        payroll.status = 'Pending Approval'
        payroll.save()

        return Response({
            'message': 'Payroll submitted for approval',
            'payroll': StaffPayrollSerializer(payroll).data
        })

    @swagger_auto_schema(
        operation_description="Approve payroll",
        request_body=PayrollApprovalSerializer,
        responses={200: StaffPayrollSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve payroll"""
        payroll = self.get_object()

        if payroll.status != 'Pending Approval':
            return Response(
                {"error": f"Cannot approve payroll with status '{payroll.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = PayrollApprovalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payroll.status = 'Approved'
        payroll.approved_by = request.user
        payroll.approved_at = timezone.now()
        if serializer.validated_data.get('notes'):
            payroll.notes = (payroll.notes or '') + f"\nApproval: {serializer.validated_data['notes']}"
        payroll.save()

        return Response({
            'message': 'Payroll approved successfully',
            'payroll': StaffPayrollSerializer(payroll).data
        })

    @swagger_auto_schema(
        operation_description="Mark payroll as paid",
        request_body=PayrollPaymentSerializer,
        responses={200: StaffPayrollSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def mark_paid(self, request, pk=None):
        """Mark payroll as paid"""
        payroll = self.get_object()

        if payroll.status != 'Approved':
            return Response(
                {"error": f"Cannot mark payroll as paid with status '{payroll.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = PayrollPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payroll.status = 'Paid'
        payroll.paid_at = timezone.now()
        payroll.payment_reference = serializer.validated_data['paymentReference']
        if serializer.validated_data.get('notes'):
            payroll.notes = (payroll.notes or '') + f"\nPayment: {serializer.validated_data['notes']}"
        payroll.save()

        return Response({
            'message': 'Payroll marked as paid',
            'payroll': StaffPayrollSerializer(payroll).data
        })

    @swagger_auto_schema(
        operation_description="Bulk generate payroll for all staff in department",
        request_body=BulkPayrollGenerateSerializer,
        responses={
            201: openapi.Response(
                description="Payroll generated",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'generatedCount': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'payrolls': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
            400: "Bad Request"
        }
    )
    @action(detail=False, methods=['post'])
    def bulk_generate(self, request):
        """Bulk generate payroll for staff"""
        serializer = BulkPayrollGenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        payroll_month = data['payrollMonth']
        department_id = data.get('departmentId')
        apply_mandatory = data.get('applyMandatoryDeductions', True)

        # Get staff (this would typically come from a Staff model with salary info)
        # For now, we'll use User model with staff flag
        staff_queryset = User.objects.filter(is_active=True, is_staff=True)
        if department_id:
            staff_queryset = staff_queryset.filter(
                headed_departments__id=department_id
            ) | staff_queryset.filter(id__in=[])  # Would need proper department-staff relation

        # Get mandatory deductions
        mandatory_types = PayrollDeductionType.objects.filter(
            is_mandatory=True, is_active=True
        ) if apply_mandatory else []

        created_payrolls = []

        with transaction.atomic():
            for staff in staff_queryset[:50]:  # Limit for safety
                # Skip if payroll already exists for this month
                if StaffPayroll.objects.filter(staff=staff, payroll_month=payroll_month).exists():
                    continue

                # Default basic salary (would come from staff profile in real impl)
                basic_salary = Decimal('0')  # This should come from staff record

                payroll = StaffPayroll.objects.create(
                    staff=staff,
                    department_id=department_id,
                    payroll_month=payroll_month,
                    basic_salary=basic_salary,
                    status='Draft'
                )

                total_allowances = Decimal('0')
                total_deductions = Decimal('0')

                # Apply mandatory items
                for deduction_type in mandatory_types:
                    amount = deduction_type.default_amount or Decimal('0')
                    if deduction_type.is_percentage and deduction_type.percentage_value:
                        amount = (basic_salary * deduction_type.percentage_value) / 100

                    PayrollLineItem.objects.create(
                        payroll=payroll,
                        item_type=deduction_type.item_type,
                        name=deduction_type.name,
                        amount=amount,
                        is_percentage=deduction_type.is_percentage,
                        percentage_value=deduction_type.percentage_value
                    )

                    if deduction_type.item_type == 'Allowance':
                        total_allowances += amount
                    else:
                        total_deductions += amount

                payroll.total_allowances = total_allowances
                payroll.total_deductions = total_deductions
                payroll.save()
                created_payrolls.append(payroll)

        return Response({
            'message': f'Generated {len(created_payrolls)} payroll record(s)',
            'generatedCount': len(created_payrolls),
            'payrolls': StaffPayrollSerializer(created_payrolls, many=True).data
        }, status=status.HTTP_201_CREATED)

    @swagger_auto_schema(
        operation_description="Add line item to payroll",
        request_body=PayrollLineItemSerializer,
        responses={201: PayrollLineItemSerializer, 400: "Bad Request"}
    )
    @action(detail=True, methods=['post'])
    def add_line_item(self, request, pk=None):
        """Add line item to payroll"""
        payroll = self.get_object()

        if payroll.status not in ['Draft', 'Pending Approval']:
            return Response(
                {"error": "Cannot modify approved/paid payroll"},
                status=status.HTTP_400_BAD_REQUEST
            )

        item_type = request.data.get('itemType')
        name = request.data.get('name')
        amount = Decimal(str(request.data.get('amount', 0)))
        is_percentage = request.data.get('isPercentage', False)
        percentage_value = request.data.get('percentageValue')

        if is_percentage and percentage_value:
            amount = (payroll.basic_salary * Decimal(str(percentage_value))) / 100

        with transaction.atomic():
            line_item = PayrollLineItem.objects.create(
                payroll=payroll,
                item_type=item_type,
                name=name,
                amount=amount,
                is_percentage=is_percentage,
                percentage_value=percentage_value,
                description=request.data.get('description', '')
            )

            # Recalculate totals
            if item_type == 'Allowance':
                payroll.total_allowances += amount
            else:
                payroll.total_deductions += amount
            payroll.save()

        return Response(
            PayrollLineItemSerializer(line_item).data,
            status=status.HTTP_201_CREATED
        )

    @swagger_auto_schema(
        operation_description="Get payroll summary report",
        responses={200: PayrollSummarySerializer}
    )
    @action(detail=False, methods=['get'])
    def summary_report(self, request):
        """Get payroll summary report"""
        payroll_month = request.query_params.get('payroll_month')

        if not payroll_month:
            return Response(
                {"error": "payroll_month is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        queryset = self.get_queryset().filter(payroll_month=payroll_month)

        stats = queryset.aggregate(
            total_basic=Sum('basic_salary'),
            total_allowances=Sum('total_allowances'),
            total_deductions=Sum('total_deductions'),
            total_gross=Sum('gross_salary'),
            total_net=Sum('net_salary')
        )

        # Department breakdown
        department_breakdown = []
        departments = Department.objects.filter(is_active=True)
        for dept in departments:
            dept_payrolls = queryset.filter(department=dept)
            if dept_payrolls.exists():
                dept_stats = dept_payrolls.aggregate(
                    total_net=Sum('net_salary'),
                    count=Sum('id')  # Just to get count
                )
                department_breakdown.append({
                    'departmentId': dept.id,
                    'departmentName': dept.name,
                    'employeeCount': dept_payrolls.count(),
                    'totalNetSalary': str(dept_stats['total_net'] or Decimal('0'))
                })

        return Response({
            'month': payroll_month,
            'totalBasicSalary': str(stats['total_basic'] or Decimal('0')),
            'totalAllowances': str(stats['total_allowances'] or Decimal('0')),
            'totalDeductions': str(stats['total_deductions'] or Decimal('0')),
            'totalGrossSalary': str(stats['total_gross'] or Decimal('0')),
            'totalNetSalary': str(stats['total_net'] or Decimal('0')),
            'employeeCount': queryset.count(),
            'departmentBreakdown': department_breakdown
        })
