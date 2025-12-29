from django.db import transaction
from django.utils import timezone
from django_filters import rest_framework as filters
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from enrollment.models import Student, Term
from finance.models import CustomFeeRequest, FeeType, StudentFeeAssignment
from finance.serializers import (BulkCustomFeeRequestSerializer,
                                 CustomFeeApprovalSerializer,
                                 CustomFeeRejectionSerializer,
                                 CustomFeeRequestCreateSerializer,
                                 CustomFeeRequestSerializer)


class CustomFeeRequestFilter(filters.FilterSet):
    """Filter for CustomFeeRequest"""
    student_spc = filters.CharFilter(field_name='student__spc')
    status = filters.CharFilter(field_name='status')
    requested_by_id = filters.NumberFilter(field_name='requested_by__id')
    fee_type_id = filters.NumberFilter(field_name='fee_type__id')
    term_id = filters.NumberFilter(field_name='term__id')
    acadyr = filters.CharFilter(field_name='acadyr')
    date_from = filters.DateFilter(field_name='created_at', lookup_expr='gte')
    date_to = filters.DateFilter(field_name='created_at', lookup_expr='lte')

    class Meta:
        model = CustomFeeRequest
        fields = ['student_spc', 'status', 'requested_by_id', 'fee_type_id', 'term_id', 'acadyr', 'date_from', 'date_to']


class CustomFeeRequestViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Custom Fee Requests"""
    queryset = CustomFeeRequest.objects.select_related(
        'student', 'requested_by', 'fee_type', 'term', 'approved_by', 'student_fee_assignment'
    ).all()
    serializer_class = CustomFeeRequestSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = CustomFeeRequestFilter

    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'create':
            return CustomFeeRequestCreateSerializer
        return CustomFeeRequestSerializer

    @swagger_auto_schema(
        operation_description="Create a custom fee request for a student",
        request_body=CustomFeeRequestCreateSerializer,
        responses={
            201: CustomFeeRequestSerializer,
            400: "Bad Request"
        }
    )
    def create(self, request, *args, **kwargs):
        """Create custom fee request"""
        serializer = CustomFeeRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        # Get student
        student = Student.objects.get(spc=data['studentSpc'])
        
        # Get fee type
        fee_type = FeeType.objects.get(id=data['feeTypeId'])
        
        # Get term if provided
        term = None
        if data.get('termId'):
            term = Term.objects.get(id=data['termId'])

        # Create custom fee request
        custom_fee_request = CustomFeeRequest.objects.create(
            student=student,
            requested_by=request.user,
            fee_type=fee_type,
            description=data['description'],
            amount=data['amount'],
            due_date=data.get('dueDate'),
            term=term,
            acadyr=data.get('acadyr', '2025/2026'),
            notes=data.get('notes', ''),
            status='Pending'
        )

        response_serializer = CustomFeeRequestSerializer(custom_fee_request)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)

    @swagger_auto_schema(
        operation_description="List all custom fee requests with optional filtering",
        responses={200: CustomFeeRequestSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Get custom fee request details",
        responses={
            200: CustomFeeRequestSerializer,
            404: "Not Found"
        }
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Approve custom fee request and create student fee assignment",
        request_body=CustomFeeApprovalSerializer,
        responses={
            200: openapi.Response(
                description="Success",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'customFeeRequest': openapi.Schema(type=openapi.TYPE_OBJECT),
                        'studentFeeAssignment': openapi.Schema(type=openapi.TYPE_OBJECT),
                    }
                )
            ),
            400: "Bad Request",
            404: "Not Found"
        }
    )
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve custom fee request and create student fee assignment"""
        custom_fee_request = self.get_object()

        if custom_fee_request.status != 'Pending':
            return Response(
                {"error": f"Cannot approve custom fee request with status '{custom_fee_request.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = CustomFeeApprovalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        notes = serializer.validated_data.get('notes', '')

        with transaction.atomic():
            # Create student fee assignment
            student_fee_assignment = StudentFeeAssignment.objects.create(
                student=custom_fee_request.student,
                fee_structure=None,  # Custom fees don't have a fee structure
                term=custom_fee_request.term,
                acadyr=custom_fee_request.acadyr,
                amount_due=custom_fee_request.amount,
                amount_paid=0,
                due_date=custom_fee_request.due_date,
                auto_assigned=False  # Manual custom fee
            )

            # Update custom fee request
            custom_fee_request.approved = True
            custom_fee_request.approved_by = request.user
            custom_fee_request.approved_at = timezone.now()
            custom_fee_request.status = 'Approved'
            custom_fee_request.student_fee_assignment = student_fee_assignment
            if notes:
                custom_fee_request.notes = (custom_fee_request.notes or '') + f"\nApproval notes: {notes}"
            custom_fee_request.save()

        # TODO: Send notification to parent via SMS/Email
        # Notification should include: student name, fee description, amount, due date, SPC

        return Response({
            'message': 'Custom fee request approved successfully',
            'customFeeRequest': CustomFeeRequestSerializer(custom_fee_request).data,
            'studentFeeAssignment': {
                'id': student_fee_assignment.id,
                'amountDue': str(student_fee_assignment.amount_due),
                'balance': str(student_fee_assignment.balance),
                'status': student_fee_assignment.status
            }
        }, status=status.HTTP_200_OK)

    @swagger_auto_schema(
        operation_description="Reject custom fee request",
        request_body=CustomFeeRejectionSerializer,
        responses={
            200: openapi.Response(
                description="Success",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'customFeeRequest': openapi.Schema(type=openapi.TYPE_OBJECT),
                    }
                )
            ),
            400: "Bad Request",
            404: "Not Found"
        }
    )
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Reject custom fee request"""
        custom_fee_request = self.get_object()

        if custom_fee_request.status != 'Pending':
            return Response(
                {"error": f"Cannot reject custom fee request with status '{custom_fee_request.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = CustomFeeRejectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        rejection_reason = serializer.validated_data['rejectionReason']

        with transaction.atomic():
            custom_fee_request.status = 'Rejected'
            custom_fee_request.rejection_reason = rejection_reason
            custom_fee_request.approved_by = request.user
            custom_fee_request.approved_at = timezone.now()
            custom_fee_request.save()

        # TODO: Send notification to requester about rejection

        return Response({
            'message': 'Custom fee request rejected',
            'customFeeRequest': CustomFeeRequestSerializer(custom_fee_request).data
        }, status=status.HTTP_200_OK)

    @swagger_auto_schema(
        operation_description="Create bulk custom fee requests for multiple students",
        request_body=BulkCustomFeeRequestSerializer,
        responses={
            201: openapi.Response(
                description="Success",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'createdCount': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'requests': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
            400: "Bad Request"
        }
    )
    @action(detail=False, methods=['post'])
    def bulk(self, request):
        """Create bulk custom fee requests for multiple students"""
        serializer = BulkCustomFeeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        # Get fee type
        fee_type = FeeType.objects.get(id=data['feeTypeId'])
        
        # Get term if provided
        term = None
        if data.get('termId'):
            term = Term.objects.get(id=data['termId'])

        created_requests = []

        with transaction.atomic():
            for spc in data['studentSpcs']:
                student = Student.objects.get(spc=spc)
                
                custom_fee_request = CustomFeeRequest.objects.create(
                    student=student,
                    requested_by=request.user,
                    fee_type=fee_type,
                    description=data['description'],
                    amount=data['amount'],
                    due_date=data.get('dueDate'),
                    term=term,
                    acadyr=data.get('acadyr', '2025/2026'),
                    notes=data.get('notes', ''),
                    status='Pending'
                )
                
                created_requests.append(custom_fee_request)

        response_serializer = CustomFeeRequestSerializer(created_requests, many=True)
        
        return Response({
            'message': f'Successfully created {len(created_requests)} custom fee request(s)',
            'createdCount': len(created_requests),
            'requests': response_serializer.data
        }, status=status.HTTP_201_CREATED)
