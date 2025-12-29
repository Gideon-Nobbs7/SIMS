from django.db import transaction
from django.db.models import Q, Sum
from django_filters import rest_framework as filters
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Student
from finance.models import FeeStructure, FeeType, StudentFeeAssignment
from finance.serializers import (FeeStructureSerializer, FeeTypeSerializer,
                                 StudentFeeAssignmentSerializer,
                                 StudentFeeSummarySerializer)


class FeeTypeFilter(filters.FilterSet):
    """Filter for FeeType"""
    is_active = filters.NumberFilter(field_name='is_active')
    is_tuition = filters.BooleanFilter(field_name='is_tuition')

    class Meta:
        model = FeeType
        fields = ['is_active', 'is_tuition']


class FeeTypeViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Fee Types"""
    queryset = FeeType.objects.all()
    serializer_class = FeeTypeSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = FeeTypeFilter

    @swagger_auto_schema(
        operation_description="Create a new fee type",
        request_body=FeeTypeSerializer,
        responses={
            201: FeeTypeSerializer,
            400: "Bad Request"
        }
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @swagger_auto_schema(
        operation_description="List all fee types with optional filtering",
        responses={200: FeeTypeSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Update a fee type",
        request_body=FeeTypeSerializer,
        responses={
            200: FeeTypeSerializer,
            404: "Not Found"
        }
    )
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Partial update of a fee type",
        request_body=FeeTypeSerializer,
        responses={
            200: FeeTypeSerializer,
            404: "Not Found"
        }
    )
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Delete a fee type",
        responses={
            204: "No Content",
            400: "Cannot delete - fee type is in use",
            404: "Not Found"
        }
    )
    def destroy(self, request, *args, **kwargs):
        """Delete a fee type only if it's not being used in any fee structures"""
        fee_type = self.get_object()

        # Check if fee type is being used in any fee structures
        if FeeStructure.objects.filter(fee_type=fee_type).exists():
            return Response(
                {"error": "Cannot delete fee type because it is being used in fee structures"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Safe to delete
        self.perform_destroy(fee_type)
        return Response(status=status.HTTP_204_NO_CONTENT)


class FeeStructureFilter(filters.FilterSet):
    """Filter for FeeStructure"""
    school_class_id = filters.NumberFilter(field_name='school_class__id')
    term_id = filters.NumberFilter(field_name='term__id')
    acadyr = filters.CharFilter(field_name='acadyr')
    fee_type_id = filters.NumberFilter(field_name='fee_type__id')
    is_active = filters.NumberFilter(field_name='is_active')

    class Meta:
        model = FeeStructure
        fields = ['school_class_id', 'term_id', 'acadyr', 'fee_type_id', 'is_active']


class FeeStructureViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Fee Structures"""
    queryset = FeeStructure.objects.select_related('fee_type', 'school_class', 'term').all()
    serializer_class = FeeStructureSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = FeeStructureFilter

    @swagger_auto_schema(
        operation_description="Create a new fee structure",
        request_body=FeeStructureSerializer,
        responses={
            201: FeeStructureSerializer,
            400: "Bad Request"
        }
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @swagger_auto_schema(
        operation_description="List all fee structures with optional filtering",
        responses={200: FeeStructureSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Update a fee structure",
        request_body=FeeStructureSerializer,
        responses={
            200: FeeStructureSerializer,
            404: "Not Found"
        }
    )
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        old_amount = instance.amount
        
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        # If amount changed, update all related StudentFeeAssignment records
        if serializer.validated_data.get('amount') and serializer.validated_data['amount'] != old_amount:
            new_amount = serializer.validated_data['amount']
            with transaction.atomic():
                assignments = StudentFeeAssignment.objects.filter(fee_structure=instance)
                for assignment in assignments:
                    assignment.amount_due = new_amount
                    assignment.save()

        return Response(serializer.data)

    @swagger_auto_schema(
        operation_description="Partial update of a fee structure",
        request_body=FeeStructureSerializer,
        responses={
            200: FeeStructureSerializer,
            404: "Not Found"
        }
    )
    def partial_update(self, request, *args, **kwargs):
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Delete a fee structure",
        responses={
            204: "No Content",
            400: "Cannot delete - fee structure has been assigned to students",
            404: "Not Found"
        }
    )
    def destroy(self, request, *args, **kwargs):
        """Delete a fee structure only if it hasn't been assigned to any students"""
        fee_structure = self.get_object()

        # Check if fee structure has been assigned to any students
        if StudentFeeAssignment.objects.filter(fee_structure=fee_structure).exists():
            return Response(
                {"error": "Cannot delete fee structure because it has been assigned to students"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Safe to delete
        self.perform_destroy(fee_structure)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @swagger_auto_schema(
        operation_description="Activate fee structure and auto-assign to matching students",
        responses={
            200: openapi.Response(
                description="Success",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'studentsAssigned': openapi.Schema(type=openapi.TYPE_INTEGER),
                    }
                )
            ),
            400: "Bad Request",
            404: "Not Found"
        }
    )
    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        """Toggle fee structure activation/deactivation and manage auto-assignment"""
        fee_structure = self.get_object()

        # Toggle behavior: if active, deactivate; if inactive, activate
        if fee_structure.is_active == 1:
            # DEACTIVATE: Set to inactive (does not remove existing assignments)
            with transaction.atomic():
                fee_structure.is_active = 0
                fee_structure.save()

            return Response({
                "message": "Fee structure deactivated. Existing student assignments remain unchanged.",
                "studentsUnassigned": 0,
                "isActive": 0
            }, status=status.HTTP_200_OK)

        else:
            # ACTIVATE: Set to active and assign to matching students with SPC
            # Build query to find matching students
            students_query = Student.objects.filter(
                current_acadyr=fee_structure.acadyr
            ).exclude(
                spc__isnull=True  # CRITICAL: Skip students without SPC
            )

            # Filter by class if specified
            if fee_structure.school_class:
                students_query = students_query.filter(class_applied=fee_structure.school_class)

            # Filter by term if specified (if not specified, it's an annual fee for all terms)
            if fee_structure.term:
                students_query = students_query.filter(current_term=fee_structure.term)

            students = students_query.all()
            assigned_count = 0
            skipped_count = 0

            with transaction.atomic():
                # Activate the fee structure
                fee_structure.is_active = 1
                fee_structure.save()

                # Create fee assignments for matching students
                for student in students:
                    # Check if assignment already exists
                    if not StudentFeeAssignment.objects.filter(
                        student=student,
                        fee_structure=fee_structure,
                        term=fee_structure.term,
                        acadyr=fee_structure.acadyr
                    ).exists():
                        StudentFeeAssignment.objects.create(
                            student=student,
                            fee_structure=fee_structure,
                            term=fee_structure.term,
                            acadyr=fee_structure.acadyr,
                            amount_due=fee_structure.amount,
                            amount_paid=0,
                            auto_assigned=True
                        )
                        assigned_count += 1
                    else:
                        skipped_count += 1

            return Response({
                "message": f"Fee structure activated and assigned to {assigned_count} student(s)",
                "studentsAssigned": assigned_count,
                "studentsSkipped": skipped_count,
                "isActive": 1
            }, status=status.HTTP_200_OK)


class StudentFeeAssignmentFilter(filters.FilterSet):
    """Filter for StudentFeeAssignment"""
    term_id = filters.NumberFilter(field_name='term__id')
    acadyr = filters.CharFilter(field_name='acadyr')
    status = filters.CharFilter(field_name='status')

    class Meta:
        model = StudentFeeAssignment
        fields = ['term_id', 'acadyr', 'status']


class StudentFeesView(APIView):
    """View to get all fee assignments for a student by SPC"""

    @swagger_auto_schema(
        operation_description="Get all fee assignments for a student by SPC",
        manual_parameters=[
            openapi.Parameter('spc', openapi.IN_PATH, description="Student Payment Code", type=openapi.TYPE_STRING),
            openapi.Parameter('term_id', openapi.IN_QUERY, description="Filter by term ID", type=openapi.TYPE_INTEGER),
            openapi.Parameter('acadyr', openapi.IN_QUERY, description="Filter by academic year", type=openapi.TYPE_STRING),
            openapi.Parameter('status', openapi.IN_QUERY, description="Filter by status", type=openapi.TYPE_STRING),
        ],
        responses={
            200: StudentFeeAssignmentSerializer(many=True),
            404: "Student not found"
        }
    )
    def get(self, request, spc):
        try:
            student = Student.objects.get(spc=spc)
        except Student.DoesNotExist:
            return Response(
                {"error": "Student not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Get fee assignments
        assignments = StudentFeeAssignment.objects.filter(
            student=student
        ).select_related('fee_structure', 'fee_structure__fee_type', 'term')

        # Apply filters
        term_id = request.query_params.get('term_id')
        acadyr = request.query_params.get('acadyr')
        fee_status = request.query_params.get('status')

        if term_id:
            assignments = assignments.filter(term_id=term_id)
        if acadyr:
            assignments = assignments.filter(acadyr=acadyr)
        if fee_status:
            assignments = assignments.filter(status=fee_status)

        serializer = StudentFeeAssignmentSerializer(assignments, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class StudentFeeSummaryView(APIView):
    """View to get fee summary for a student"""

    @swagger_auto_schema(
        operation_description="Get fee summary for a student (parent portal view)",
        manual_parameters=[
            openapi.Parameter('spc', openapi.IN_PATH, description="Student Payment Code", type=openapi.TYPE_STRING),
        ],
        responses={
            200: openapi.Response(
                description="Success",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'studentSpc': openapi.Schema(type=openapi.TYPE_STRING),
                        'studentName': openapi.Schema(type=openapi.TYPE_STRING),
                        'totalDue': openapi.Schema(type=openapi.TYPE_NUMBER),
                        'totalPaid': openapi.Schema(type=openapi.TYPE_NUMBER),
                        'balance': openapi.Schema(type=openapi.TYPE_NUMBER),
                        'assignments': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
            404: "Student not found"
        }
    )
    def get(self, request, spc):
        try:
            student = Student.objects.get(spc=spc)
        except Student.DoesNotExist:
            return Response(
                {"error": "Student not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Get all fee assignments
        assignments = StudentFeeAssignment.objects.filter(
            student=student
        ).select_related('fee_structure', 'fee_structure__fee_type', 'term')

        # Calculate totals
        totals = assignments.aggregate(
            total_due=Sum('amount_due'),
            total_paid=Sum('amount_paid'),
            balance=Sum('balance')
        )

        # Prepare data for serializer
        summary_data = {
            'studentSpc': student.spc,
            'studentName': student.get_full_name(),
            'totalDue': totals['total_due'] or 0,
            'totalPaid': totals['total_paid'] or 0,
            'balance': totals['balance'] or 0,
            'assignments': assignments
        }

        # Use serializer
        serializer = StudentFeeSummarySerializer(summary_data)
        return Response(serializer.data, status=status.HTTP_200_OK)
