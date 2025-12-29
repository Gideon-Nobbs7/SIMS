"""
PesaPal Payment Gateway Views

Handles payment initiation, callback processing, and IPN registration for PesaPal.
"""

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Student
from finance.models import Payment, PaymentGatewayTransaction
from finance.serializers import PaymentSerializer
from finance.utils import PesapalError, pesapal_api
from transportation.models import StudentTransportBooking


class PesapalInitiatePaymentView(APIView):
    """Initiate payment with PesaPal and get redirect URL"""
    
    permission_classes = [AllowAny]
    authentication_classes = []
    
    @swagger_auto_schema(
        operation_description="""
        Initiate payment with PesaPal payment gateway.

        Supports four payment types:
        - SPC (Student Payment Code): Tuition and custom fees
        - TPC (Transport Payment Code): Transport fees
        - BOTPC (BOT Payment Code): Beginning of Term clearance fees
        - APC (Admission Payment Code): Admission fees (application_code)

        **Important**: You must provide both paymentCode AND codeType to ensure correct payment processing.

        The system auto-calculates outstanding balance if amount is not provided.
        The system auto-fills billing address from student/parent data if not provided.

        Returns PesaPal redirect URL for user to complete payment on secure payment page.
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['paymentCode', 'codeType'],
            properties={
                'paymentCode': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Student Payment Code (SPC), Transport Payment Code (TPC), BOT Payment Code (BOTPC), or Admission Payment Code (APC/application_code)',
                    example='HS-SPC-2025-0001'
                ),
                'codeType': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Type of payment code (required). Must be one of: SPC, TPC, BOTPC, APC',
                    enum=['SPC', 'TPC', 'BOTPC', 'APC'],
                    example='SPC'
                ),
                'amount': openapi.Schema(
                    type=openapi.TYPE_NUMBER,
                    description='Payment amount (optional - auto-calculated from outstanding balance)',
                    example=50000
                ),
                'description': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Payment description (optional)',
                    example='Term 1 School Fees'
                ),
                'paymentMethod': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Specific payment method (optional, e.g., "Mpesa")',
                    example='Mpesa'
                ),
                'billingAddress': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    description='Billing address (optional - auto-filled from student data)',
                    properties={
                        'email_address': openapi.Schema(type=openapi.TYPE_STRING, example='parent@example.com'),
                        'phone_number': openapi.Schema(type=openapi.TYPE_STRING, example='254700000000'),
                        'first_name': openapi.Schema(type=openapi.TYPE_STRING, example='John'),
                        'last_name': openapi.Schema(type=openapi.TYPE_STRING, example='Doe'),
                    }
                ),
            }
        ),
        responses={
            200: openapi.Response(
                description="Payment initiated successfully",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'success': openapi.Schema(type=openapi.TYPE_BOOLEAN, example=True),
                        'redirectUrl': openapi.Schema(type=openapi.TYPE_STRING),
                        'merchantReference': openapi.Schema(type=openapi.TYPE_STRING),
                        'orderTrackingId': openapi.Schema(type=openapi.TYPE_STRING),
                        'amount': openapi.Schema(type=openapi.TYPE_NUMBER),
                        'paymentCode': openapi.Schema(type=openapi.TYPE_STRING),
                        'paymentCodeType': openapi.Schema(type=openapi.TYPE_STRING, example='SPC'),
                    }
                )
            ),
            400: "Bad Request - Invalid payment code or PesaPal error",
            404: "Payment code not found"
        }
    )
    def post(self, request):
        """Initiate PesaPal payment"""
        
        payment_code = request.data.get('paymentCode')
        code_type = request.data.get('codeType')
        amount = request.data.get('amount')
        description = request.data.get('description', 'School Payment')
        payment_method = request.data.get('paymentMethod', '')
        billing_address = request.data.get('billingAddress')
        
        if not payment_code:
            return Response(
                {'error': 'paymentCode is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not code_type:
            return Response(
                {'error': 'codeType is required. Must be one of: SPC, TPC, BOTPC, APC'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validate codeType
        valid_code_types = ['SPC', 'TPC', 'BOTPC', 'APC']
        if code_type not in valid_code_types:
            return Response(
                {
                    'error': f'Invalid codeType: {code_type}. Must be one of: {", ".join(valid_code_types)}'
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get student and calculate amount if not provided
        try:
            student, calculated_amount, admission = self._get_student_and_amount(
                payment_code,
                code_type,
                amount
            )
        except Student.DoesNotExist:
            return Response(
                {'error': f'Student not found with payment code: {payment_code}'},
                status=status.HTTP_404_NOT_FOUND
            )
        except StudentTransportBooking.DoesNotExist:
            return Response(
                {'error': f'Transport booking not found with TPC: {payment_code}'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            # Handle specific DoesNotExist exceptions
            from enrollment.models import Admission
            if isinstance(e, Admission.DoesNotExist):
                return Response(
                    {'error': f'Admission not found with application code: {payment_code}'},
                    status=status.HTTP_404_NOT_FOUND
                )
            elif 'BotClearanceAssignment' in str(type(e)):
                return Response(
                    {'error': f'BOT clearance assignment not found with BOTPC: {payment_code}'},
                    status=status.HTTP_404_NOT_FOUND
                )
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Auto-fill billing address if not provided
        if not billing_address:
            billing_address = self._get_billing_address(student, admission)
        
        # Submit order to PesaPal
        try:
            pesapal_response = pesapal_api.submit_order(
                payment_code=payment_code,
                amount=calculated_amount,
                description=description,
                billing_address=billing_address,
                payment_method=payment_method
            )
        except PesapalError as e:
            return Response(
                {'error': f'PesaPal error: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create Payment and PaymentGatewayTransaction records
        with transaction.atomic():
            # Create Payment record (using existing Payment model)
            payment_data = {
                'payment_reference': pesapal_response['merchant_reference'],
                'student': student,
                'amount': calculated_amount,
                'payment_date': timezone.now(),
                'payment_method': 'Mobile Money',  # Will be updated by IPN
                'payment_channel': 'PESAPAL',
                'status': 'Pending Validation',
                'webhook_data': {'pesapal_init': pesapal_response}
            }
            
            # Set appropriate payment code
            if code_type == 'SPC':
                payment_data['spc'] = payment_code
            elif code_type == 'TPC':
                payment_data['tpc'] = payment_code
            elif code_type == 'BOTPC':
                payment_data['botpc'] = payment_code
            elif code_type == 'APC':
                payment_data['apc'] = payment_code

            payment = Payment.objects.create(**payment_data)
            
            # Create gateway transaction record
            PaymentGatewayTransaction.objects.create(
                payment=payment,
                gateway_name='PESAPAL',
                gateway_reference=pesapal_response['merchant_reference'],
                gateway_order_id=pesapal_response['order_tracking_id'],
                gateway_status='PENDING',
                redirect_url=pesapal_response['redirect_url'],
                callback_url=settings.PESAPAL_CALLBACK_URL,
                gateway_response=pesapal_response
            )
        
        return Response({
            'success': True,
            'redirectUrl': pesapal_response['redirect_url'],
            'merchantReference': pesapal_response['merchant_reference'],
            'orderTrackingId': pesapal_response['order_tracking_id'],
            'amount': float(calculated_amount),
            'paymentCode': payment_code,
            'paymentCodeType': code_type,
        }, status=status.HTTP_200_OK)
    
    def _get_student_and_amount(self, payment_code, payment_code_type, amount):
        """Get student and calculate outstanding balance if amount not provided"""
        from django.db.models import Sum

        from bot.models import BotClearanceAssignment
        from enrollment.models import Admission
        from finance.models import StudentFeeAssignment, TransportFeeAssignment

        admission = None  # Will be set only for APC payments

        if payment_code_type == 'SPC':
            # Get student by SPC
            student = Student.objects.get(spc=payment_code)

            if not amount:
                # Calculate total outstanding balance for tuition and custom fees
                balance = StudentFeeAssignment.objects.filter(
                    student=student,
                    balance__gt=0
                ).aggregate(total=Sum('balance'))['total'] or Decimal('0')
                amount = balance

        elif payment_code_type == 'TPC':
            # Get student by transport booking TPC
            booking = StudentTransportBooking.objects.select_related('student').get(tpc=payment_code)
            student = booking.student

            if not amount:
                # Get transport fee balance
                try:
                    transport_fee = TransportFeeAssignment.objects.get(
                        student_transport_booking=booking
                    )
                    amount = transport_fee.balance
                except TransportFeeAssignment.DoesNotExist:
                    amount = Decimal('0')

        elif payment_code_type == 'BOTPC':
            # Get student by BOT clearance assignment BOTPC
            clearance_assignment = BotClearanceAssignment.objects.select_related('student').get(botpc=payment_code)
            student = clearance_assignment.student

            if not amount:
                # Get BOT clearance balance
                amount = clearance_assignment.balance

        elif payment_code_type == 'APC':
            # Get admission by application_code
            admission = Admission.objects.select_related('user', 'student').get(application_code=payment_code)

            # For APC, student might not exist yet (admission not yet approved)
            # So we set student to None
            student = None
            if hasattr(admission, 'student'):
                try:
                    student = admission.student
                except Student.DoesNotExist:
                    student = None

            if not amount:
                # Get amount from admission or default from settings
                if admission.amount and admission.amount > 0:
                    amount = admission.amount
                else:
                    # Get default admission fee from Django settings
                    amount = Decimal(str(getattr(settings, 'DEFAULT_ADMISSION_FEE')))

        else:
            raise ValueError('Invalid payment code type')

        if amount <= 0:
            raise ValueError('No outstanding balance for this payment code')

        return student, Decimal(str(amount)), admission
    
    def _get_billing_address(self, student, admission=None):
        """Auto-fill billing address from student/parent data or admission"""
        parent = None

        # For admission payments (APC), get parent from admission
        if admission:
            try:
                parent = admission.parent  # OneToOne relationship
            except:
                parent = None

        # For student payments (SPC/TPC/BOTPC), try to get parent from student
        elif student and hasattr(student, 'student_parent'):
            parent = student.student_parent.first()

        # Build billing address
        if parent:
            # Parent/Guardian data
            email = getattr(parent, 'email', 'parent@school.com')
            phone = getattr(parent, 'phone_primary', None) or getattr(parent, 'phone', '0700000000')
            # For enrollment.ParentGuardian, full_name is the field
            full_name = getattr(parent, 'full_name', '')
            name_parts = full_name.split(' ', 1) if full_name else ['Parent', 'Guardian']
            first_name = name_parts[0] if len(name_parts) > 0 else 'Parent'
            last_name = name_parts[1] if len(name_parts) > 1 else 'Guardian'
        elif student:
            # Student data
            email = getattr(student, 'email', 'student@school.com')
            phone = getattr(student, 'phone', '0700000000')
            first_name = getattr(student, 'first_name', 'Student')
            last_name = getattr(student, 'last_name', 'Name')
        else:
            # Default fallback (for admission without student)
            email = 'parent@school.com'
            phone = '0700000000'
            first_name = 'Parent'
            last_name = 'Guardian'

        return {
            'email_address': email,
            'phone_number': phone,
            'first_name': first_name,
            'last_name': last_name,
        }


@swagger_auto_schema(
    method='get',
    operation_description="""
    Handle user redirect after completing payment on PesaPal.

    Query transaction status and show user-friendly result page.
    This endpoint is called automatically by PesaPal after payment completion.
    """,
    manual_parameters=[
        openapi.Parameter(
            'OrderTrackingId',
            openapi.IN_QUERY,
            description="PesaPal order tracking ID",
            type=openapi.TYPE_STRING,
            required=True
        ),
        openapi.Parameter(
            'OrderMerchantReference',
            openapi.IN_QUERY,
            description="Merchant reference",
            type=openapi.TYPE_STRING,
            required=True
        ),
    ],
    responses={
        200: "HTML page with payment result",
        400: "Bad Request - Missing parameters"
    }
)
@api_view(['GET'])
@permission_classes([AllowAny])
def pesapal_callback_view(request):
    """Handle PesaPal callback after payment"""
    from django.shortcuts import render

    order_tracking_id = request.GET.get('OrderTrackingId')
    merchant_reference = request.GET.get('OrderMerchantReference')

    if not order_tracking_id or not merchant_reference:
        # Return error page
        context = {
            'status_title': 'Payment Error',
            'status_message': 'Missing required payment parameters. Please contact support.',
            'payment_status': 'Invalid',
            'transaction_id': order_tracking_id or 'N/A',
            'reference': merchant_reference or 'N/A',
        }
        return render(request, 'finance/payment_callback.html', context)

    # Query transaction status from PesaPal
    try:
        transaction_status = pesapal_api.get_transaction_status(order_tracking_id)
    except PesapalError as e:
        # Return error page
        context = {
            'status_title': 'Payment Verification Failed',
            'status_message': f'Unable to verify payment status: {str(e)}',
            'payment_status': 'Failed',
            'transaction_id': order_tracking_id,
            'reference': merchant_reference,
        }
        return render(request, 'finance/payment_callback.html', context)

    # Update gateway transaction record
    try:
        gateway_txn = PaymentGatewayTransaction.objects.get(
            gateway_order_id=order_tracking_id
        )
        gateway_txn.callback_received_at = timezone.now()
        gateway_txn.gateway_response.update(transaction_status)
        gateway_txn.save()
    except PaymentGatewayTransaction.DoesNotExist:
        pass

    # Map PesaPal status codes to user-friendly status
    status_code = transaction_status.get('payment_status_code')
    status_description = transaction_status.get('payment_status_description', 'Unknown')

    # Determine payment status and messaging
    if status_code == 1:
        # Successful payment
        context = {
            'status_title': 'Payment Successful!',
            'status_message': 'Your payment has been processed successfully. Thank you!',
            'payment_status': 'Completed',
        }
    elif status_code == 2:
        # Failed payment
        context = {
            'status_title': 'Payment Failed',
            'status_message': 'Your payment could not be processed. Please try again or contact support.',
            'payment_status': 'Failed',
        }
    elif status_code == 3:
        # Reversed payment
        context = {
            'status_title': 'Payment Reversed',
            'status_message': 'This payment has been reversed. Please contact support for assistance.',
            'payment_status': 'Reversed',
        }
    elif status_code == 0:
        # Invalid payment
        context = {
            'status_title': 'Payment Invalid',
            'status_message': 'This payment is invalid. Please contact support.',
            'payment_status': 'Invalid',
        }
    else:
        # Pending or unknown
        context = {
            'status_title': 'Payment Processing',
            'status_message': 'Your payment is being processed. You will receive a confirmation shortly.',
            'payment_status': status_description or 'Processing',
        }

    # Add common fields
    context.update({
        'transaction_id': order_tracking_id,
        'reference': merchant_reference,
        'amount': transaction_status.get('amount', ''),
    })

    return render(request, 'finance/payment_callback.html', context)


class PesapalRegisterIPNView(APIView):
    """Register IPN URL with PesaPal (one-time setup)"""
    
    permission_classes = [AllowAny]
    authentication_classes = []
    
    @swagger_auto_schema(
        operation_description="""
        Register IPN (Instant Payment Notification) URL with PesaPal.
        
        This should be called once during initial setup.
        Save the returned ipn_id to PESAPAL_NOTIFICATION_ID in .env file.
        
        The IPN URL is where PesaPal sends payment notifications (webhooks).
        For this system, it should be your webhook endpoint:
        https://your-domain.com/finance/payments/webhook
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'ipnUrl': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='IPN URL (defaults to settings.PESAPAL_IPN_URL if not provided)',
                    example='https://your-domain.com/finance/payments/webhook'
                ),
            }
        ),
        responses={
            200: openapi.Response(
                description="IPN registered successfully",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'ipnId': openapi.Schema(type=openapi.TYPE_STRING),
                        'url': openapi.Schema(type=openapi.TYPE_STRING),
                        'status': openapi.Schema(type=openapi.TYPE_STRING),
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                    }
                )
            ),
            400: "Bad Request - PesaPal error"
        }
    )
    def post(self, request):
        """Register IPN URL with PesaPal"""
        
        ipn_url = request.data.get('ipnUrl')
        
        try:
            response = pesapal_api.register_ipn(ipn_url)
        except PesapalError as e:
            return Response(
                {'error': f'Failed to register IPN: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        return Response({
            'ipnId': response['ipn_id'],
            'url': response['url'],
            'status': response.get('ipn_status'),
            'message': 'IPN registered successfully. Save this ipn_id to PESAPAL_NOTIFICATION_ID in .env'
        }, status=status.HTTP_200_OK)


class PesapalQueryTransactionView(APIView):
    """Query PesaPal transaction status (manual verification)"""
    
    permission_classes = [AllowAny]
    authentication_classes = []
    
    @swagger_auto_schema(
        operation_description="Query PesaPal transaction status for manual verification or debugging",
        manual_parameters=[
            openapi.Parameter(
                'orderTrackingId',
                openapi.IN_QUERY,
                description="PesaPal order tracking ID",
                type=openapi.TYPE_STRING,
                required=True
            ),
        ],
        responses={
            200: openapi.Response(
                description="Transaction status details",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'payment_method': openapi.Schema(type=openapi.TYPE_STRING),
                        'amount': openapi.Schema(type=openapi.TYPE_NUMBER),
                        'payment_status_description': openapi.Schema(type=openapi.TYPE_STRING),
                        'payment_status_code': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'merchant_reference': openapi.Schema(type=openapi.TYPE_STRING),
                        'confirmation_code': openapi.Schema(type=openapi.TYPE_STRING),
                    }
                )
            ),
            400: "Bad Request - Missing orderTrackingId or PesaPal error"
        }
    )
    def get(self, request):
        """Query transaction status from PesaPal"""
        
        order_tracking_id = request.query_params.get('orderTrackingId')
        
        if not order_tracking_id:
            return Response(
                {'error': 'orderTrackingId is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            transaction_status = pesapal_api.get_transaction_status(order_tracking_id)
        except PesapalError as e:
            return Response(
                {'error': f'Failed to query transaction: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        return Response(transaction_status, status=status.HTTP_200_OK)
