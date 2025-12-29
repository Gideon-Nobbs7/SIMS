from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django_filters import rest_framework as filters
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Student, Term
from finance.models import Payment, PaymentAllocation, TransportFeeAssignment
from finance.serializers import (TransportFeeAssignmentSerializer,
                                 TransportFeeSummarySerializer,
                                 TransportReconciliationSerializer)
from transportation.models import (Route, StudentTransportBooking,
                                   TransportTariff, TransportType)


class TransportFeeAssignmentFilter(filters.FilterSet):
    """Filter for TransportFeeAssignment"""
    student_spc = filters.CharFilter(field_name='student__spc')
    route_id = filters.NumberFilter(field_name='route__id')
    term_id = filters.NumberFilter(field_name='term__id')
    acadyr = filters.CharFilter(field_name='acadyr')
    status = filters.CharFilter(field_name='status')
    transport_type_id = filters.NumberFilter(field_name='transport_type__id')

    class Meta:
        model = TransportFeeAssignment
        fields = ['student_spc', 'route_id', 'term_id', 'acadyr', 'status', 'transport_type_id']


class TransportFeeAssignmentViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for viewing Transport Fee Assignments"""
    queryset = TransportFeeAssignment.objects.select_related(
        'student', 'term', 'route', 'transport_type', 'student_transport_booking'
    ).all()
    serializer_class = TransportFeeAssignmentSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = TransportFeeAssignmentFilter

    @swagger_auto_schema(
        operation_description="List all transport fee assignments with filtering",
        responses={200: TransportFeeAssignmentSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Get specific transport fee assignment details",
        responses={
            200: TransportFeeAssignmentSerializer,
            404: "Not Found"
        }
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)


class TransportFeeSyncView(APIView):
    """
    Sync transport bookings to finance module.
    Creates TransportFeeAssignment for all StudentTransportBooking records.
    """

    @swagger_auto_schema(
        operation_description="""
        Sync all transport bookings to finance module.
        
        Creates TransportFeeAssignment for each StudentTransportBooking that doesn't have one yet.
        Amount is calculated from TransportTariff based on bus_stop + transport_type.
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'termId': openapi.Schema(type=openapi.TYPE_INTEGER, description="Filter by term"),
                'acadyr': openapi.Schema(type=openapi.TYPE_STRING, description="Filter by academic year"),
                'forceResync': openapi.Schema(type=openapi.TYPE_BOOLEAN, description="Force resync existing assignments"),
            }
        ),
        responses={
            200: openapi.Response(
                description="Sync completed",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'syncedCount': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'createdCount': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'updatedCount': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'skippedCount': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'transportFeeAssignments': openapi.Schema(
                            type=openapi.TYPE_ARRAY,
                            items=openapi.Schema(type=openapi.TYPE_OBJECT)
                        ),
                    }
                )
            ),
            400: "Bad Request"
        }
    )
    def post(self, request):
        """Sync transport bookings to finance"""
        term_id = request.data.get('termId')
        acadyr = request.data.get('acadyr')
        force_resync = request.data.get('forceResync', False)

        # Build query for transport bookings
        bookings_query = StudentTransportBooking.objects.select_related(
            'student', 'route', 'transport_type', 'term'
        ).all()

        if term_id:
            bookings_query = bookings_query.filter(term_id=term_id)
        if acadyr:
            bookings_query = bookings_query.filter(acadyr=acadyr)

        synced_count = 0
        created_count = 0
        updated_count = 0
        skipped_count = 0
        assignments = []

        with transaction.atomic():
            for booking in bookings_query:
                # Check if assignment already exists
                existing_assignment = TransportFeeAssignment.objects.filter(
                    student_transport_booking=booking
                ).first()

                if existing_assignment and not force_resync:
                    skipped_count += 1
                    continue

                # Get tariff for this booking
                tariff = TransportTariff.objects.filter(
                    route=booking.route,
                    transport_type=booking.transport_type
                ).first()

                if not tariff:
                    # Skip if no tariff found
                    skipped_count += 1
                    continue

                amount_due = tariff.tariff

                if existing_assignment and force_resync:
                    # Update existing assignment
                    existing_assignment.amount_due = amount_due
                    existing_assignment.term = booking.term
                    existing_assignment.acadyr = booking.acadyr
                    existing_assignment.route = booking.route
                    existing_assignment.transport_type = booking.transport_type
                    existing_assignment.save()
                    assignments.append(existing_assignment)
                    updated_count += 1
                else:
                    # Create new assignment
                    assignment = TransportFeeAssignment.objects.create(
                        student_transport_booking=booking,
                        student=booking.student,
                        term=booking.term,
                        acadyr=booking.acadyr,
                        route=booking.route,
                        transport_type=booking.transport_type,
                        amount_due=amount_due
                    )
                    assignments.append(assignment)
                    created_count += 1

                synced_count += 1

        serializer = TransportFeeAssignmentSerializer(assignments, many=True)

        return Response({
            'syncedCount': synced_count,
            'createdCount': created_count,
            'updatedCount': updated_count,
            'skippedCount': skipped_count,
            'transportFeeAssignments': serializer.data
        }, status=status.HTTP_200_OK)


class StudentTransportFeesView(APIView):
    """Get all transport fees for a specific student by SPC"""

    @swagger_auto_schema(
        operation_description="Get all transport fee assignments for a student by SPC",
        responses={
            200: TransportFeeAssignmentSerializer(many=True),
            404: "Student not found or no transport bookings"
        }
    )
    def get(self, request, spc):
        """Get transport fees for student"""
        try:
            student = Student.objects.get(spc=spc)
        except Student.DoesNotExist:
            return Response(
                {'error': 'Student not found with this SPC'},
                status=status.HTTP_404_NOT_FOUND
            )

        assignments = TransportFeeAssignment.objects.filter(
            student=student
        ).select_related(
            'term', 'route', 'transport_type', 'student_transport_booking'
        )

        if not assignments.exists():
            return Response(
                {'error': 'No transport bookings found for this student'},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = TransportFeeAssignmentSerializer(assignments, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class TransportReconciliationView(APIView):
    """Generate transport finance reconciliation report"""

    @swagger_auto_schema(
        operation_description="""
        Generate transport finance reconciliation report.
        
        Shows revenue vs expenditure analysis with route breakdown.
        """,
        manual_parameters=[
            openapi.Parameter('term_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('acadyr', openapi.IN_QUERY, type=openapi.TYPE_STRING),
            openapi.Parameter('route_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('start_date', openapi.IN_QUERY, type=openapi.TYPE_STRING, format='date'),
            openapi.Parameter('end_date', openapi.IN_QUERY, type=openapi.TYPE_STRING, format='date'),
        ],
        responses={
            200: TransportReconciliationSerializer
        }
    )
    def get(self, request):
        """Generate transport reconciliation report"""
        term_id = request.query_params.get('term_id')
        acadyr = request.query_params.get('acadyr')
        route_id = request.query_params.get('route_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        # Build query for transport fee assignments
        assignments_query = TransportFeeAssignment.objects.all()

        if term_id:
            assignments_query = assignments_query.filter(term_id=term_id)
        if acadyr:
            assignments_query = assignments_query.filter(acadyr=acadyr)
        if route_id:
            assignments_query = assignments_query.filter(route_id=route_id)

        # Calculate revenue
        revenue_stats = assignments_query.aggregate(
            total_due=Sum('amount_due'),
            total_paid=Sum('amount_paid'),
            total_outstanding=Sum('balance')
        )

        total_revenue = revenue_stats['total_due'] or Decimal('0')
        total_paid = revenue_stats['total_paid'] or Decimal('0')
        total_outstanding = revenue_stats['total_outstanding'] or Decimal('0')

        # Payment stats
        payment_stats = {
            'fullyPaid': assignments_query.filter(status='Fully Paid').count(),
            'partiallyPaid': assignments_query.filter(status='Partially Paid').count(),
            'pending': assignments_query.filter(status='Pending').count(),
            'overdue': assignments_query.filter(status='Overdue').count(),
        }

        # Route breakdown
        routes = Route.objects.all()
        if route_id:
            routes = routes.filter(id=route_id)

        route_breakdown = []
        for route in routes:
            route_assignments = assignments_query.filter(route=route)
            route_stats = route_assignments.aggregate(
                revenue=Sum('amount_paid'),
                outstanding=Sum('balance'),
                students_count=Count('id')
            )

            total_students = route_stats['students_count'] or 0
            paid_students = route_assignments.filter(status='Fully Paid').count()
            collection_rate = (paid_students / total_students * 100) if total_students > 0 else 0

            # Note: Expenditure calculation would require FuelRecord and MaintenanceRecord
            # from transportation module - for now we'll set to 0 or calculate if available
            route_expenditure = Decimal('0')  # TODO: Calculate from transport module

            route_breakdown.append({
                'routeId': route.id,
                'routeName': route.name,
                'studentsCount': total_students,
                'revenue': route_stats['revenue'] or Decimal('0'),
                'collectionRate': round(collection_rate, 2),
                'outstanding': route_stats['outstanding'] or Decimal('0'),
                'expenditure': route_expenditure,
                'netProfit': (route_stats['revenue'] or Decimal('0')) - route_expenditure
            })

        # Expenditure calculation (simplified - would need integration with transport expenditure)
        total_expenditure = Decimal('0')  # TODO: Calculate from FuelRecord, MaintenanceRecord, driver salaries

        report_data = {
            'totalRevenue': total_revenue,
            'totalExpenditure': total_expenditure,
            'netBalance': total_paid - total_expenditure,
            'revenueBreakdown': {
                'transportFees': total_revenue,
                'totalPaid': total_paid,
                'totalOutstanding': total_outstanding
            },
            'expenditureBreakdown': {
                'fuelCosts': Decimal('0'),  # TODO: Calculate from FuelRecord
                'driverSalaries': Decimal('0'),  # TODO: Calculate from payroll
                'maintenanceCosts': Decimal('0')  # TODO: Calculate from MaintenanceRecord
            },
            'routeBreakdown': route_breakdown,
            'paymentStats': payment_stats
        }

        serializer = TransportReconciliationSerializer(report_data)
        return Response(serializer.data, status=status.HTTP_200_OK)


class OutstandingTransportFeesView(APIView):
    """Get list of students with outstanding transport fees"""

    @swagger_auto_schema(
        operation_description="Get list of students with outstanding transport fees",
        manual_parameters=[
            openapi.Parameter('route_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('term_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER),
            openapi.Parameter('acadyr', openapi.IN_QUERY, type=openapi.TYPE_STRING),
            openapi.Parameter('status', openapi.IN_QUERY, type=openapi.TYPE_STRING),
        ],
        responses={
            200: openapi.Response(
                description="List of students with outstanding fees",
                schema=openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(type=openapi.TYPE_OBJECT)
                )
            )
        }
    )
    def get(self, request):
        """Get outstanding transport fees"""
        route_id = request.query_params.get('route_id')
        term_id = request.query_params.get('term_id')
        acadyr = request.query_params.get('acadyr')
        fee_status = request.query_params.get('status', 'Pending')

        assignments_query = TransportFeeAssignment.objects.filter(
            balance__gt=0
        ).select_related(
            'student', 'route', 'transport_type', 'student_transport_booking'
        )

        if route_id:
            assignments_query = assignments_query.filter(route_id=route_id)
        if term_id:
            assignments_query = assignments_query.filter(term_id=term_id)
        if acadyr:
            assignments_query = assignments_query.filter(acadyr=acadyr)
        if fee_status:
            assignments_query = assignments_query.filter(status=fee_status)

        outstanding_fees = []
        for assignment in assignments_query:
            # Get parent contact info - handle if guardian relationship doesn't exist
            parent_phone = None
            parent_email = None
            try:
                # Try to get parent/guardian from admission
                if hasattr(assignment.student, 'admission_id') and assignment.student.admission_id:
                    if hasattr(assignment.student.admission_id, 'parent'):
                        guardian = assignment.student.admission_id.parent
                        parent_phone = guardian.phone_primary
                        parent_email = guardian.email
                    elif hasattr(assignment.student.admission_id, 'user'):
                        # Fallback to admission user
                        parent_phone = assignment.student.admission_id.user.username
                        parent_email = assignment.student.admission_id.user.email
            except Exception:
                pass

            outstanding_fees.append({
                'studentSpc': assignment.student.spc,
                'studentName': assignment.student.get_full_name(),
                'tpc': assignment.student_transport_booking.tpc,
                'routeName': assignment.route.name if assignment.route else None,
                'transportType': assignment.transport_type.name if assignment.transport_type else None,
                'amountDue': assignment.amount_due,
                'amountPaid': assignment.amount_paid,
                'balance': assignment.balance,
                'status': assignment.status,
                'dueDate': assignment.due_date,
                'parentPhone': parent_phone,
                'parentEmail': parent_email
            })

        return Response(outstanding_fees, status=status.HTTP_200_OK)
