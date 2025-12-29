"""
SchoolPay Payment Gateway Views

Handles student registration, transaction sync, and payment initiation
for SchoolPay payment gateway integration.
"""

import logging
from datetime import datetime

from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Student
from finance.services.schoolpay_sync import schoolpay_sync_service
from finance.utils.schoolpay import SchoolPayError, schoolpay_api

logger = logging.getLogger(__name__)


class SchoolPayRegisterStudentView(APIView):
    """Register a single student to SchoolPay and get payment code (SPC)"""

    @swagger_auto_schema(
        operation_description="""
        Register a single student to SchoolPay and get payment code (SPC).

        If the student is already registered, returns existing SPC.
        If registration fails, saves error to student record for manual retry.
        """,
        responses={
            200: openapi.Response(
                description="Student already registered",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'spc': openapi.Schema(type=openapi.TYPE_STRING),
                        'studentName': openapi.Schema(type=openapi.TYPE_STRING),
                        'alreadyRegistered': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    }
                )
            ),
            201: openapi.Response(description="Student registered successfully"),
            400: openapi.Response(description="Registration failed"),
            404: openapi.Response(description="Student not found"),
        }
    )
    def post(self, request, student_id):
        try:
            # Get student
            student = Student.objects.select_related(
                'admission_id', 'current_term', 'class_applied'
            ).get(id=student_id)

            # Check if already registered
            if student.schoolpay_registered and student.spc:
                return Response({
                    'message': 'Student already registered to SchoolPay',
                    'spc': student.spc,
                    'studentName': student.get_full_name(),
                    'alreadyRegistered': True,
                    'registeredAt': student.schoolpay_registered_at
                }, status=status.HTTP_200_OK)

            # Register to SchoolPay
            response = schoolpay_api.register_student(student)

            # Update student with SchoolPay data
            student.spc = response['paymentCode']
            student.schoolpay_registered = True
            student.schoolpay_registered_at = timezone.now()
            student.schoolpay_external_code = student.admission_id.application_code
            student.schoolpay_registration_error = None
            student.save()

            logger.info(f"Student {student.id} registered to SchoolPay: SPC={student.spc}")

            return Response({
                'message': 'Student registered successfully',
                'spc': student.spc,
                'studentName': student.get_full_name(),
                'alreadyRegistered': False,
                'registeredAt': student.schoolpay_registered_at
            }, status=status.HTTP_201_CREATED)

        except Student.DoesNotExist:
            return Response({
                'error': 'Student not found'
            }, status=status.HTTP_404_NOT_FOUND)

        except SchoolPayError as e:
            # Save error to student record
            if 'student' in locals():
                student.schoolpay_registered = False
                student.schoolpay_registration_error = str(e)
                student.save()

            logger.error(f"SchoolPay registration failed for student {student_id}: {str(e)}")

            return Response({
                'error': f'SchoolPay registration failed: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            logger.exception(f"Unexpected error registering student {student_id}")
            return Response({
                'error': f'Registration failed: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SchoolPayBulkRegisterStudentsView(APIView):
    """Register multiple students to SchoolPay"""

    @swagger_auto_schema(
        operation_description="""
        Register multiple students to SchoolPay.

        Query Parameters:
        - class_id: Optional - Filter by class
        - academic_year: Optional - Filter by academic year

        Only registers unregistered students (schoolpay_registered=False).
        """,
        manual_parameters=[
            openapi.Parameter('class_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, description="Filter by class ID"),
            openapi.Parameter('academic_year', openapi.IN_QUERY, type=openapi.TYPE_STRING, description="Filter by academic year (e.g., 2025/2026)"),
        ],
        responses={
            200: openapi.Response(
                description="Bulk registration completed",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'totalStudents': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'successful': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'alreadyRegistered': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'failed': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'results': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
        }
    )
    def post(self, request):
        try:
            # Get query parameters
            class_id = request.query_params.get('class_id')
            academic_year = request.query_params.get('academic_year')

            # Build query
            queryset = Student.objects.select_related(
                'admission_id', 'current_term', 'class_applied'
            ).all()

            if class_id:
                queryset = queryset.filter(class_applied_id=class_id)

            if academic_year:
                queryset = queryset.filter(current_acadyr=academic_year)

            # Get unregistered students only
            unregistered_students = queryset.filter(schoolpay_registered=False)

            stats = {
                'totalStudents': unregistered_students.count(),
                'successful': 0,
                'alreadyRegistered': 0,
                'failed': 0,
                'results': []
            }

            # Register each student
            for student in unregistered_students:
                try:
                    # Skip if already has SPC
                    if student.spc:
                        stats['alreadyRegistered'] += 1
                        stats['results'].append({
                            'studentId': student.id,
                            'studentName': student.get_full_name(),
                            'status': 'already_registered',
                            'spc': student.spc
                        })
                        continue

                    # Register to SchoolPay
                    response = schoolpay_api.register_student(student)

                    # Update student
                    student.spc = response['paymentCode']
                    student.schoolpay_registered = True
                    student.schoolpay_registered_at = timezone.now()
                    student.schoolpay_external_code = student.admission_id.application_code
                    student.schoolpay_registration_error = None
                    student.save()

                    stats['successful'] += 1
                    stats['results'].append({
                        'studentId': student.id,
                        'studentName': student.get_full_name(),
                        'status': 'success',
                        'spc': student.spc
                    })

                except SchoolPayError as e:
                    stats['failed'] += 1
                    student.schoolpay_registration_error = str(e)
                    student.save()

                    stats['results'].append({
                        'studentId': student.id,
                        'studentName': student.get_full_name(),
                        'status': 'failed',
                        'error': str(e)
                    })

                    logger.error(f"Failed to register student {student.id}: {str(e)}")

            return Response(stats, status=status.HTTP_200_OK)

        except Exception as e:
            logger.exception("Bulk registration failed")
            return Response({
                'error': f'Bulk registration failed: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SchoolPayRegistrationStatusView(APIView):
    """Get registration status of students"""

    @swagger_auto_schema(
        operation_description="""
        Get registration status of students.

        Query Parameters:
        - registered: true/false - Filter by registration status
        - class_id: Optional - Filter by class
        """,
        manual_parameters=[
            openapi.Parameter('registered', openapi.IN_QUERY, type=openapi.TYPE_BOOLEAN, description="Filter by registration status"),
            openapi.Parameter('class_id', openapi.IN_QUERY, type=openapi.TYPE_INTEGER, description="Filter by class ID"),
        ],
        responses={
            200: openapi.Response(
                description="Registration status",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'totalStudents': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'registered': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'notRegistered': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'students': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
        }
    )
    def get(self, request):
        try:
            # Get query parameters
            registered_param = request.query_params.get('registered')
            class_id = request.query_params.get('class_id')

            # Build query
            queryset = Student.objects.select_related('class_applied').all()

            if class_id:
                queryset = queryset.filter(class_applied_id=class_id)

            if registered_param is not None:
                is_registered = registered_param.lower() == 'true'
                queryset = queryset.filter(schoolpay_registered=is_registered)

            # Get stats
            total = Student.objects.count()
            registered = Student.objects.filter(schoolpay_registered=True).count()

            students_data = []
            for student in queryset:
                students_data.append({
                    'id': student.id,
                    'name': student.get_full_name(),
                    'spc': student.spc,
                    'class': student.class_applied.name if student.class_applied else None,
                    'registered': student.schoolpay_registered,
                    'registeredAt': student.schoolpay_registered_at,
                    'registrationError': student.schoolpay_registration_error
                })

            return Response({
                'totalStudents': total,
                'registered': registered,
                'notRegistered': total - registered,
                'students': students_data
            }, status=status.HTTP_200_OK)

        except Exception as e:
            logger.exception("Failed to get registration status")
            return Response({
                'error': f'Failed to get registration status: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SchoolPaySyncTransactionsView(APIView):
    """Sync transactions from SchoolPay and auto-allocate to fees"""

    @swagger_auto_schema(
        operation_description="""
        Sync transactions from SchoolPay and auto-allocate to fees.

        Supports three sync modes:
        1. Single date sync: Provide 'date' parameter (YYYY-MM-DD)
        2. Date range sync: Provide both 'from_date' and 'to_date'
        3. Default: If no params provided, syncs today's transactions

        Auto-allocates payments with priority:
        1. Overdue tuition fees
        2. Current term tuition fees
        3. Non-tuition fees
        4. Future term fees
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'date': openapi.Schema(type=openapi.TYPE_STRING, description='Specific date (YYYY-MM-DD)', example='2025-12-18'),
                'from_date': openapi.Schema(type=openapi.TYPE_STRING, description='Start date for range sync (YYYY-MM-DD)', example='2025-12-01'),
                'to_date': openapi.Schema(type=openapi.TYPE_STRING, description='End date for range sync (YYYY-MM-DD)', example='2025-12-18'),
            }
        ),
        responses={
            200: openapi.Response(
                description="Transaction sync completed",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'totalTransactions': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'processed': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'duplicates': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'errors': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'errorDetails': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                    }
                )
            ),
            400: openapi.Response(description="Transaction sync failed"),
        }
    )
    def post(self, request):
        try:
            # Get parameters
            date_param = request.data.get('date')
            from_date = request.data.get('from_date')
            to_date = request.data.get('to_date')

            # Determine sync type
            if from_date and to_date:
                # Date range sync
                result = schoolpay_sync_service.sync_transactions_by_date_range(from_date, to_date)
                sync_info = f"from {from_date} to {to_date}"
            elif date_param:
                # Single date sync
                result = schoolpay_sync_service.sync_transactions_by_date(date_param)
                sync_info = f"for {date_param}"
            else:
                # Default to today
                today = datetime.now().strftime('%Y-%m-%d')
                result = schoolpay_sync_service.sync_transactions_by_date(today)
                sync_info = f"for today ({today})"

            logger.info(
                f"Transaction sync {sync_info}: "
                f"{result['processed']} processed, "
                f"{result['duplicates']} duplicates, "
                f"{result['errors']} errors"
            )

            return Response({
                'message': f'Transaction sync completed {sync_info}',
                'totalTransactions': result['total_transactions'],
                'processed': result['processed'],
                'duplicates': result['duplicates'],
                'errors': result['errors'],
                'errorDetails': result['error_details']
            }, status=status.HTTP_200_OK)

        except SchoolPayError as e:
            logger.error(f"Transaction sync failed: {str(e)}")
            return Response({
                'error': f'Transaction sync failed: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            logger.exception("Transaction sync failed")
            return Response({
                'error': f'Transaction sync failed: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class SchoolPayInitiatePaymentView(APIView):
    """Initiate mobile money payment (sends prompt to phone)"""

    @swagger_auto_schema(
        operation_description="""
        Initiate mobile money payment (sends prompt to phone).

        This is OPTIONAL - parents can also pay directly via:
        - SchoolPay mobile app
        - USSD code
        - Bank transfer
        - SchoolPay agents

        This endpoint provides better UX by sending mobile money prompt directly to parent's phone.
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['student_id', 'amount', 'phone_number'],
            properties={
                'student_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Student ID', example=123),
                'amount': openapi.Schema(type=openapi.TYPE_NUMBER, description='Amount to charge', example=50000),
                'phone_number': openapi.Schema(type=openapi.TYPE_STRING, description='Phone number (e.g., 0774008833)', example='0774008833'),
                'channel_code': openapi.Schema(type=openapi.TYPE_STRING, description='MTN_UG or AIRTEL_UG (default: MTN_UG)', enum=['MTN_UG', 'AIRTEL_UG'], example='MTN_UG'),
            }
        ),
        responses={
            200: openapi.Response(
                description="Payment request sent",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'accountReference': openapi.Schema(type=openapi.TYPE_STRING),
                        'amount': openapi.Schema(type=openapi.TYPE_STRING),
                        'transactionId': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'status': openapi.Schema(type=openapi.TYPE_STRING),
                        'phoneNumber': openapi.Schema(type=openapi.TYPE_STRING),
                    }
                )
            ),
            400: openapi.Response(description="Payment initiation failed"),
            404: openapi.Response(description="Student not found"),
        }
    )
    def post(self, request):
        try:
            # Get parameters
            student_id = request.data.get('student_id')
            amount = request.data.get('amount')
            phone_number = request.data.get('phone_number')
            channel_code = request.data.get('channel_code', 'MTN_UG')

            # Validate
            if not student_id or not amount or not phone_number:
                return Response({
                    'error': 'student_id, amount, and phone_number are required'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Get student
            student = Student.objects.get(id=student_id)

            # Check if student has SPC
            if not student.spc:
                return Response({
                    'error': 'Student is not registered to SchoolPay. Please register first.'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Initiate payment
            response = schoolpay_api.initiate_mobile_payment(
                student_payment_code=student.spc,
                amount=amount,
                phone_number=phone_number,
                channel_code=channel_code
            )

            return_object = response.get('returnObject', {})

            logger.info(
                f"Payment initiated for student {student_id} "
                f"(SPC: {student.spc}, Amount: {amount}, Phone: {phone_number})"
            )

            return Response({
                'message': response.get('returnMessage', 'Payment request sent'),
                'accountReference': return_object.get('accountReference'),
                'amount': return_object.get('amount'),
                'transactionId': return_object.get('mtnProcessingNumber') or return_object.get('airtelProcessingNumber'),
                'status': 'Approved' if return_object.get('approved') else 'Pending',
                'phoneNumber': phone_number
            }, status=status.HTTP_200_OK)

        except Student.DoesNotExist:
            return Response({
                'error': 'Student not found'
            }, status=status.HTTP_404_NOT_FOUND)

        except SchoolPayError as e:
            logger.error(f"Payment initiation failed: {str(e)}")
            return Response({
                'error': f'Payment initiation failed: {str(e)}'
            }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            logger.exception("Payment initiation failed")
            return Response({
                'error': f'Payment initiation failed: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
