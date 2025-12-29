import json
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from django_filters import rest_framework as filters
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Student
from finance.models import (DailyReconciliation, Payment, PaymentAllocation,
                            StudentFeeAssignment, SuspenseAccount)
from finance.serializers import (DailyReconciliationSerializer,
                                 ManualAllocationSerializer,
                                 PaymentAllocationSerializer,
                                 PaymentSerializer,
                                 PaymentValidationSerializer,
                                 PaymentWebhookSerializer,
                                 SuspenseAccountSerializer)
from tasks.email import send_transport_booking_email_task


class PaymentFilter(filters.FilterSet):
    """Filter for Payment"""
    spc = filters.CharFilter(field_name='spc')
    status = filters.CharFilter(field_name='status')
    validation_status = filters.CharFilter(field_name='validation_status')
    date_from = filters.DateTimeFilter(field_name='payment_date', lookup_expr='gte')
    date_to = filters.DateTimeFilter(field_name='payment_date', lookup_expr='lte')
    payment_method = filters.CharFilter(field_name='payment_method')

    class Meta:
        model = Payment
        fields = ['spc', 'status', 'validation_status', 'date_from', 'date_to', 'payment_method']


class PaymentViewSet(viewsets.ModelViewSet):
    """ViewSet for managing Payments"""
    queryset = Payment.objects.select_related('student', 'validated_by').all()
    serializer_class = PaymentSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = PaymentFilter

    @swagger_auto_schema(
        operation_description="List all payments with filtering",
        responses={200: PaymentSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Get payment details",
        responses={
            200: PaymentSerializer,
            404: "Not Found"
        }
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)


class PaymentWebhookView(APIView):
    """
    Public webhook endpoint for receiving payment notifications from payment gateways.
    
    Currently supports:
    - PesaPal: IPN (Instant Payment Notification)
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    @swagger_auto_schema(
        operation_description="""
        Receive payment webhook from external payment gateway.
        
        **PesaPal Integration:**
        - PesaPal sends IPN with OrderTrackingId and OrderMerchantReference
        - Verification is done by querying transaction status from PesaPal API
        - No signature header required for PesaPal
        
        **Future Integrations:**
        When adding other gateways (Equity, M-PESA), signature verification will be added.
        """,
        request_body=PaymentWebhookSerializer,
        responses={
            200: openapi.Response(
                description="Payment processed",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'status': openapi.Schema(type=openapi.TYPE_STRING),
                        'paymentId': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                    }
                )
            ),
            400: "Bad Request"
        }
    )
    def post(self, request):
        """Process incoming payment webhook"""
        
        # Check if this is a PesaPal IPN
        if self._is_pesapal_ipn(request):
            return self._process_pesapal_ipn(request)
        
        return Response(
            {
                'status': 'error',
                'message': 'Unknown webhook format. Currently only PesaPal is supported.'
            },
            status=status.HTTP_400_BAD_REQUEST
        )
    
    def _auto_allocate_transport_payment(self, payment, tpc):
        """
        Auto-allocate payment to transport fees
        
        Args:
            payment: Payment instance
            tpc: Transport Payment Code
        """
        from finance.models import TransportFeeAssignment
        from finance.utils import update_transport_booking_status

        # Get transport fee assignment for this TPC
        try:
            booking = payment.student.student_transport.get(tpc=tpc)
            transport_assignment = TransportFeeAssignment.objects.get(
                student_transport_booking=booking
            )
        except (TransportFeeAssignment.DoesNotExist, Exception):
            # If no assignment exists, payment stays unallocated
            return
        
        remaining_amount = payment.amount
        
        # Allocate to transport fee if there's outstanding balance
        if transport_assignment.balance > 0 and remaining_amount > 0:
            allocation_amount = min(remaining_amount, transport_assignment.balance)
            
            # Create allocation
            PaymentAllocation.objects.create(
                payment=payment,
                transport_fee_assignment=transport_assignment,
                amount_allocated=allocation_amount
            )
            
            # Update transport fee assignment
            transport_assignment.amount_paid += allocation_amount
            transport_assignment.save()

            # send transort booking confirmation email
            # send_transport_booking_email_task.delay(
            #     transport_assignment_id=transport_assignment.id
            # )
            
            # Update transport booking status if fully paid
            update_transport_booking_status(transport_assignment)

    def _auto_allocate_bot_payment(self, payment, botpc):
        """
        Auto-allocate payment to BOT clearance

        Args:
            payment: Payment instance
            botpc: BOT Payment Code
        """
        from bot.models import BotClearanceAssignment

        # Get BOT clearance assignment for this BOTPC
        try:
            clearance_assignment = BotClearanceAssignment.objects.get(botpc=botpc)
        except BotClearanceAssignment.DoesNotExist:
            # If no assignment exists, payment stays unallocated
            return

        remaining_amount = payment.amount

        # Allocate to BOT clearance if there's outstanding balance
        if clearance_assignment.balance > 0 and remaining_amount > 0:
            allocation_amount = min(remaining_amount, clearance_assignment.balance)

            # Create allocation using PaymentAllocation model
            PaymentAllocation.objects.create(
                payment=payment,
                bot_clearance_assignment=clearance_assignment,
                amount_allocated=allocation_amount
            )

            # Update BOT clearance assignment
            clearance_assignment.amount_paid += allocation_amount
            clearance_assignment.save()  # save() will auto-update balance and status

    def _auto_allocate_admission_payment(self, payment, apc):
        """
        Auto-allocate payment to admission fees

        Updates the Admission model directly with payment information.
        No PaymentAllocation needed as Admission tracks payment directly.

        Args:
            payment: Payment instance
            apc: Admission Payment Code (application_code)
        """
        from enrollment.models import Admission

        # Get admission by application_code
        try:
            admission = Admission.objects.get(application_code=apc)
        except Admission.DoesNotExist:
            # If admission not found, create suspense entry
            SuspenseAccount.objects.get_or_create(
                payment=payment,
                defaults={
                    'reason': 'Invalid APC',
                    'description': f'Admission not found for application code: {apc}'
                }
            )
            return

        # Update admission with payment information
        admission.has_paid = 1  # Mark as paid
        admission.amount = payment.amount  # Store the amount paid
        admission.adm_payment_ref = payment.payment_reference  # Store payment reference
        admission.payment_date = payment.payment_date.date()  # Store payment date (DateField)
        admission.save()

    def _auto_allocate_payment(self, payment, student):
        """
        Auto-allocate payment to outstanding fees with priority system:
        1. Overdue tuition fees (highest priority)
        2. Current term tuition fees
        3. Non-tuition fees (custom fees, by due_date, oldest first)
        4. Future term fees (if overpayment)
        """
        from django.db.models import Case, IntegerField, Q, Value, When
        from django.utils import timezone
        
        remaining_amount = payment.amount

        # Get current date for overdue calculation
        current_date = timezone.now().date()

        # Priority ordering:
        # Priority 1 (Overdue Tuition): due_date < today AND is_tuition = True
        # Priority 2 (Current Tuition): current term AND is_tuition = True
        # Priority 3 (Custom/Non-Tuition): by due_date, oldest first
        # Priority 4 (Future fees): future terms
        
        outstanding_fees = StudentFeeAssignment.objects.filter(
            student=student,
            balance__gt=0
        ).select_related('fee_structure', 'fee_structure__fee_type', 'term').annotate(
            priority=Case(
                # Priority 1: Overdue tuition fees
                When(
                    Q(due_date__lt=current_date) & 
                    Q(fee_structure__fee_type__is_tuition=True),
                    then=Value(1)
                ),
                # Priority 2: Current term tuition fees (not overdue)
                When(
                    Q(term=student.current_term) & 
                    Q(fee_structure__fee_type__is_tuition=True) &
                    (Q(due_date__gte=current_date) | Q(due_date__isnull=True)),
                    then=Value(2)
                ),
                # Priority 3: Custom/Non-tuition fees (by due_date)
                When(
                    Q(fee_structure__isnull=True) | Q(fee_structure__fee_type__is_tuition=False),
                    then=Value(3)
                ),
                # Priority 4: Future term fees
                default=Value(4),
                output_field=IntegerField()
            )
        ).order_by('priority', 'due_date', 'created_at')

        for fee_assignment in outstanding_fees:
            if remaining_amount <= 0:
                break

            # Allocate up to the balance amount
            allocation_amount = min(remaining_amount, fee_assignment.balance)

            # Create allocation record
            PaymentAllocation.objects.create(
                payment=payment,
                student_fee_assignment=fee_assignment,
                amount_allocated=allocation_amount,
                allocated_by=None  # Auto-allocation
            )

            # Update fee assignment
            fee_assignment.amount_paid += allocation_amount
            fee_assignment.save()  # save() will recalculate balance and status

            remaining_amount -= allocation_amount
    
    def _is_pesapal_ipn(self, request) -> bool:
        """
        Detect if the incoming request is a PesaPal IPN.
        
        PesaPal IPN contains OrderTrackingId and OrderMerchantReference parameters.
        """
        data = request.data
        return 'OrderTrackingId' in data and 'OrderMerchantReference' in data
    
    def _process_pesapal_ipn(self, request):
        """
        Process PesaPal IPN (Instant Payment Notification).
        
        This method handles payment notifications from PesaPal after a payment
        is completed. It queries the full transaction status, updates payment
        records, and allocates funds to appropriate fees.
        """
        from finance.models import PaymentGatewayTransaction
        from finance.utils import PesapalError, pesapal_api
        from transportation.models import StudentTransportBooking
        
        data = request.data
        order_tracking_id = data.get('OrderTrackingId')
        merchant_reference = data.get('OrderMerchantReference')
        
        if not order_tracking_id or not merchant_reference:
            return Response(
                {'error': 'Invalid PesaPal IPN format - missing required parameters'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Query full transaction status from PesaPal to verify authenticity
        try:
            transaction_status = pesapal_api.get_transaction_status(order_tracking_id)
        except PesapalError as e:
            return Response(
                {'error': f'Failed to verify transaction with PesaPal: {str(e)}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Extract payment code from merchant reference
        # Format: "HS-SPC-2025-0001-1702345678" or "TPC123456-1702345678"
        parts = merchant_reference.rsplit('-', 1)
        payment_code = parts[0] if len(parts) > 1 else merchant_reference
        
        # Detect payment code type
        spc = None
        tpc = None
        botpc = None
        apc = None
        if 'BOTPC' in payment_code or 'HS-BOTPC-' in payment_code:
            botpc = payment_code
        elif 'SPC' in payment_code or 'HS-SPC-' in payment_code:
            spc = payment_code
        elif 'TPC' in payment_code:
            tpc = payment_code
        elif 'APP-' in payment_code or 'APC' in payment_code or 'ADM-' in payment_code:
            apc = payment_code

        if not spc and not tpc and not botpc and not apc:
            return Response(
                {'error': 'Could not detect payment code type from merchant reference'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Determine payment status using multiple signals from PesaPal
        # PesaPal is inconsistent with payment_status_code (often returns empty string)
        # Use robust multi-signal validation instead

        pesapal_status_code = transaction_status.get('payment_status_code')
        # Convert empty string to None
        payment_status_description = transaction_status.get('payment_status_description', '')
        confirmation_code = transaction_status.get('confirmation_code')
        error = transaction_status.get('error')
        amount = transaction_status.get('amount', 0)

        # Normalize payment_status_code (handle empty strings)
        if pesapal_status_code == '' or pesapal_status_code is None:
            pesapal_status_code = None
        elif isinstance(pesapal_status_code, str):
            try:
                pesapal_status_code = int(pesapal_status_code)
            except (ValueError, TypeError):
                pesapal_status_code = None

        # Determine payment status using multiple signals
        # A payment is COMPLETED if ALL these conditions are true:
        # 1. payment_status_description == "Completed"
        # 2. confirmation_code is present (not None/empty)
        # 3. error.code is None/empty
        # 4. amount > 0

        is_completed = (
            payment_status_description and payment_status_description.lower() == 'completed'
            and confirmation_code and confirmation_code.strip()
            and (not error or not error.get('code'))
            and amount and float(amount) > 0
        )

        # Use status_code only as secondary indicator if available
        is_completed_by_code = pesapal_status_code == 1

        if is_completed or is_completed_by_code:
            payment_status = 'Valid'
            status_message = 'Payment completed successfully'
        elif pesapal_status_code == 0 or (error and error.get('code')):
            payment_status = 'Pending'
            status_message = 'Payment pending or incomplete'
        elif pesapal_status_code == 2:
            payment_status = 'Suspense'
            status_message = 'Payment failed'
        elif pesapal_status_code == 3:
            payment_status = 'Suspense'
            status_message = 'Payment reversed'
        else:
            payment_status = 'Pending'
            status_message = 'Payment status unknown'
        
        # Now process the payment regardless of status
        with transaction.atomic():
            # Find or create payment record
            student = None
            try:
                payment = Payment.objects.get(payment_reference=merchant_reference)
                
                # Update existing payment record
                payment.status = payment_status
                payment.payment_method = transaction_status.get('payment_method', 'Mobile Money')
                payment.webhook_data.update(transaction_status)
                payment.save()
                
                student = payment.student
                
            except Payment.DoesNotExist:
                # Create new payment record (shouldn't happen in normal flow)
                # This handles the case where IPN arrives before callback

                # Try to find student
                if spc:
                    try:
                        student = Student.objects.get(spc=spc)
                    except Student.DoesNotExist:
                        payment_status = 'Suspense'
                elif tpc:
                    try:
                        booking = StudentTransportBooking.objects.select_related('student').get(tpc=tpc)
                        student = booking.student
                    except StudentTransportBooking.DoesNotExist:
                        payment_status = 'Suspense'
                elif botpc:
                    try:
                        from bot.models import BotClearanceAssignment
                        assignment = BotClearanceAssignment.objects.select_related('student').get(botpc=botpc)
                        student = assignment.student
                    except BotClearanceAssignment.DoesNotExist:
                        payment_status = 'Suspense'
                elif apc:
                    # For admission payments, student may not exist yet
                    # We'll verify admission exists in auto-allocation
                    student = None

                # Create payment
                amount_value = transaction_status.get('amount', 0)
                # Handle empty string or None from PesaPal
                if not amount_value or amount_value == '':
                    amount_value = 0

                payment = Payment.objects.create(
                    payment_reference=merchant_reference,
                    student=student,
                    spc=spc,
                    tpc=tpc,
                    botpc=botpc,
                    apc=apc,
                    amount=Decimal(str(amount_value)),
                    payment_date=timezone.now(),
                    payment_method=transaction_status.get('payment_method', 'Mobile Money'),
                    payment_channel='PESAPAL',
                    status=payment_status,
                    validation_status='Auto Validated' if payment_status == 'Valid' else None,
                    webhook_data=transaction_status
                )
            
            # Update or create gateway transaction record
            gateway_txn, created = PaymentGatewayTransaction.objects.get_or_create(
                payment=payment,
                defaults={
                    'gateway_name': 'PESAPAL',
                    'gateway_reference': merchant_reference,
                    'gateway_order_id': order_tracking_id,
                }
            )
            
            # Update gateway transaction with latest status
            gateway_txn.gateway_status = transaction_status.get('payment_status_description')
            gateway_txn.gateway_status_code = pesapal_status_code
            gateway_txn.gateway_payment_method = transaction_status.get('payment_method')
            gateway_txn.gateway_payment_account = transaction_status.get('payment_account')
            gateway_txn.ipn_received_at = timezone.now()
            gateway_txn.gateway_response.update(transaction_status)
            gateway_txn.save()
            
            # If payment is valid, allocate to appropriate fees
            if payment_status == 'Valid':
                if apc:
                    # Allocate to admission fees (updates Admission model)
                    self._auto_allocate_admission_payment(payment, apc)
                elif botpc and student:
                    # Allocate to BOT clearance
                    self._auto_allocate_bot_payment(payment, botpc)
                elif tpc and student:
                    # Allocate to transport fees using existing method
                    self._auto_allocate_transport_payment(payment, tpc)
                elif spc and student:
                    # Allocate to tuition/custom fees using existing method
                    self._auto_allocate_payment(payment, student)
            elif payment_status == 'Suspense':
                # Create suspense account entry if not already exists
                if not hasattr(payment, 'suspense_entry'):
                    SuspenseAccount.objects.create(
                        payment=payment,
                        reason='PesaPal Payment Issue',
                        description=f'Payment status: {status_message}. Transaction: {order_tracking_id}'
                    )
        
        # Update daily reconciliation for this payment date
        from finance.utils import update_daily_reconciliation
        update_daily_reconciliation(payment.payment_date)

        return Response({
            'status': 'processed',
            'paymentId': payment.id,
            'message': status_message
        }, status=status.HTTP_200_OK)


class SuspenseAccountFilter(filters.FilterSet):
    """Filter for SuspenseAccount"""
    resolved = filters.BooleanFilter(field_name='resolved')
    date_from = filters.DateFilter(field_name='created_at', lookup_expr='gte')
    date_to = filters.DateFilter(field_name='created_at', lookup_expr='lte')

    class Meta:
        model = SuspenseAccount
        fields = ['resolved', 'date_from', 'date_to']


class SuspenseAccountViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for viewing Suspense Account entries"""
    queryset = SuspenseAccount.objects.select_related('payment', 'resolved_by').all()
    serializer_class = SuspenseAccountSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = SuspenseAccountFilter

    @swagger_auto_schema(
        operation_description="List all suspense account entries",
        responses={200: SuspenseAccountSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class PaymentValidationView(APIView):
    """Universal view to validate and correct payments in suspense for all payment types"""

    @swagger_auto_schema(
        operation_description="""
        Universal endpoint to validate payments from suspense for all payment types.
        
        Works for:
        - SPC: Student Payment Code (tuition/custom fees)
        - TPC: Transport Payment Code
        - BOTPC: BOT Payment Code
        - APC: Admission Payment Code
        
        If correctCode is provided, updates the payment code and validates.
        Otherwise, just validates the existing payment and triggers auto-allocation.
        
        Auto-allocation logic:
        - SPC → allocates to student fees (tuition/custom)
        - TPC → allocates to transport booking
        - BOTPC → allocates to BOT clearance
        - APC → updates admission model with payment
        """,
        request_body=PaymentValidationSerializer,
        responses={
            200: openapi.Response(
                description="Payment validated",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'payment': openapi.Schema(type=openapi.TYPE_OBJECT),
                        'allocations': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
            400: "Bad Request",
            404: "Not Found"
        }
    )
    def post(self, request, pk):
        """Universal payment validation and allocation for all payment types"""
        try:
            payment = Payment.objects.get(pk=pk)
        except Payment.DoesNotExist:
            return Response(
                {"error": "Payment not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Allow empty request body for simple validation/allocation
        serializer = PaymentValidationSerializer(data=request.data)
        serializer.is_valid()  # Don't fail on invalid - fields are optional

        correct_code = serializer.validated_data.get('correctCode') if serializer.is_valid() else None
        code_type = serializer.validated_data.get('codeType') if serializer.is_valid() else None
        notes = serializer.validated_data.get('notes', '') if serializer.is_valid() else ''

        with transaction.atomic():
            # If correctCode provided, update the payment code
            if correct_code and code_type:
                self._update_payment_code(payment, correct_code, code_type)

            # Determine the payment type from the payment record
            payment_type = self._get_payment_type(payment)

            if not payment_type:
                return Response(
                    {"error": "Unable to determine payment type. Payment has no valid SPC, TPC, BOTPC, or APC."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Get student if applicable
            student = self._get_student_for_payment(payment, payment_type)

            # Only update payment status if not already Valid
            was_already_valid = payment.status == 'Valid'
            if not was_already_valid:
                payment.status = 'Valid'
                payment.validation_status = 'Manual Review'
                payment.validated_by = request.user
                payment.validated_at = timezone.now()
                payment.save()

                # Resolve suspense account if exists
                if hasattr(payment, 'suspense_entry'):
                    suspense = payment.suspense_entry
                    suspense.resolved = True
                    suspense.resolved_by = request.user
                    suspense.resolved_at = timezone.now()
                    suspense.resolution_notes = notes
                    suspense.save()

            # Auto-allocate based on payment type (uses get_or_create to prevent duplicates)
            self._auto_allocate_by_type(payment, payment_type, student)

            # Get allocations for response
            allocations = PaymentAllocation.objects.filter(payment=payment)
            allocation_serializer = PaymentAllocationSerializer(allocations, many=True)

            # Update daily reconciliation for this payment date
            from finance.utils import update_daily_reconciliation
            update_daily_reconciliation(payment.payment_date)

        message = 'Payment allocated successfully' if was_already_valid else 'Payment validated and allocated successfully'
        return Response({
            'message': f'{message} for {payment_type}',
            'payment': PaymentSerializer(payment).data,
            'allocations': allocation_serializer.data
        }, status=status.HTTP_200_OK)
    
    def _update_payment_code(self, payment, correct_code, code_type):
        """Update payment with correct code based on type"""
        # Clear all payment codes first
        payment.spc = None
        payment.tpc = None
        payment.botpc = None
        payment.apc = None
        payment.student = None
        
        # Set the correct code
        if code_type == 'SPC':
            payment.spc = correct_code
            payment.student = Student.objects.get(spc=correct_code)
        elif code_type == 'TPC':
            payment.tpc = correct_code
            try:
                from transportation.models import StudentTransportBooking
                booking = StudentTransportBooking.objects.select_related('student').get(tpc=correct_code)
                payment.student = booking.student
            except:
                pass
        elif code_type == 'BOTPC':
            payment.botpc = correct_code
            try:
                from bot.models import BotClearanceAssignment
                assignment = BotClearanceAssignment.objects.select_related('student').get(botpc=correct_code)
                payment.student = assignment.student
            except:
                pass
        elif code_type == 'APC':
            payment.apc = correct_code
            # For APC, student might not exist yet (admission not approved)
            try:
                from enrollment.models import Admission
                admission = Admission.objects.select_related('student').get(application_code=correct_code)
                if hasattr(admission, 'student'):
                    payment.student = admission.student
            except:
                pass
        
        payment.save()
    
    def _get_payment_type(self, payment):
        """Determine payment type from payment record"""
        if payment.apc:
            return 'APC'
        elif payment.botpc:
            return 'BOTPC'
        elif payment.tpc:
            return 'TPC'
        elif payment.spc:
            return 'SPC'
        return None
    
    def _get_student_for_payment(self, payment, payment_type):
        """Get student based on payment type"""
        if payment.student:
            return payment.student
        
        # Try to find student based on payment type
        try:
            if payment_type == 'SPC':
                return Student.objects.get(spc=payment.spc)
            elif payment_type == 'TPC':
                from transportation.models import StudentTransportBooking
                booking = StudentTransportBooking.objects.select_related('student').get(tpc=payment.tpc)
                return booking.student
            elif payment_type == 'BOTPC':
                from bot.models import BotClearanceAssignment
                assignment = BotClearanceAssignment.objects.select_related('student').get(botpc=payment.botpc)
                return assignment.student
            elif payment_type == 'APC':
                # For admission, student might not exist
                return None
        except:
            return None
    
    def _auto_allocate_by_type(self, payment, payment_type, student):
        """Auto-allocate payment based on payment type"""
        if payment_type == 'SPC' and student:
            self._auto_allocate_to_fees(payment, student)
        elif payment_type == 'TPC':
            self._auto_allocate_transport_payment(payment, payment.tpc)
        elif payment_type == 'BOTPC':
            self._auto_allocate_bot_payment(payment, payment.botpc)
        elif payment_type == 'APC':
            self._auto_allocate_admission_payment(payment, payment.apc)

    def _auto_allocate_to_fees(self, payment, student):
        """
        Auto-allocate payment to outstanding fees with priority system:
        1. Overdue tuition fees (highest priority)
        2. Current term tuition fees
        3. Non-tuition fees (custom fees, by due_date, oldest first)
        4. Future term fees (if overpayment)

        Uses get_or_create to prevent duplicate allocations.
        """
        from django.db.models import Case, IntegerField, Q, Value, When
        from django.utils import timezone

        # Check if already allocated to any student fee
        existing_allocation = PaymentAllocation.objects.filter(
            payment=payment,
            student_fee_assignment__isnull=False
        ).first()
        if existing_allocation:
            return  # Already allocated, skip

        remaining_amount = payment.amount

        # Get current date for overdue calculation
        current_date = timezone.now().date()

        outstanding_fees = StudentFeeAssignment.objects.filter(
            student=student,
            balance__gt=0
        ).select_related('fee_structure', 'fee_structure__fee_type', 'term').annotate(
            priority=Case(
                # Priority 1: Overdue tuition fees
                When(
                    Q(due_date__lt=current_date) &
                    Q(fee_structure__fee_type__is_tuition=True),
                    then=Value(1)
                ),
                # Priority 2: Current term tuition fees (not overdue)
                When(
                    Q(term=student.current_term) &
                    Q(fee_structure__fee_type__is_tuition=True) &
                    (Q(due_date__gte=current_date) | Q(due_date__isnull=True)),
                    then=Value(2)
                ),
                # Priority 3: Custom/Non-tuition fees (by due_date)
                When(
                    Q(fee_structure__isnull=True) | Q(fee_structure__fee_type__is_tuition=False),
                    then=Value(3)
                ),
                # Priority 4: Future term fees
                default=Value(4),
                output_field=IntegerField()
            )
        ).order_by('priority', 'due_date', 'created_at')

        for fee_assignment in outstanding_fees:
            if remaining_amount <= 0:
                break

            allocation_amount = min(remaining_amount, fee_assignment.balance)

            # Use get_or_create to prevent duplicates
            allocation, created = PaymentAllocation.objects.get_or_create(
                payment=payment,
                student_fee_assignment=fee_assignment,
                defaults={
                    'amount_allocated': allocation_amount,
                    'allocated_by': payment.validated_by
                }
            )

            if created:
                fee_assignment.amount_paid += allocation_amount
                fee_assignment.save()

            remaining_amount -= allocation_amount
    
    def _auto_allocate_transport_payment(self, payment, tpc):
        """Auto-allocate payment to transport fees. Uses get_or_create to prevent duplicates."""
        from finance.models import TransportFeeAssignment
        from finance.utils import update_transport_booking_status
        from transportation.models import StudentTransportBooking

        try:
            # Try to get booking from payment's student first
            if payment.student:
                booking = payment.student.student_transport.get(tpc=tpc)
            else:
                booking = StudentTransportBooking.objects.get(tpc=tpc)
            transport_assignment = TransportFeeAssignment.objects.get(
                student_transport_booking=booking
            )
        except (TransportFeeAssignment.DoesNotExist, StudentTransportBooking.DoesNotExist, Exception):
            return

        # Check if already allocated
        existing = PaymentAllocation.objects.filter(
            payment=payment,
            transport_fee_assignment=transport_assignment
        ).exists()
        if existing:
            return  # Already allocated, skip

        remaining_amount = payment.amount

        if transport_assignment.balance > 0 and remaining_amount > 0:
            allocation_amount = min(remaining_amount, transport_assignment.balance)

            # Use get_or_create to prevent duplicates
            allocation, created = PaymentAllocation.objects.get_or_create(
                payment=payment,
                transport_fee_assignment=transport_assignment,
                defaults={'amount_allocated': allocation_amount}
            )

            if created:
                transport_assignment.amount_paid += allocation_amount
                transport_assignment.save()
                update_transport_booking_status(transport_assignment)

    def _auto_allocate_bot_payment(self, payment, botpc):
        """Auto-allocate payment to BOT clearance. Uses get_or_create to prevent duplicates."""
        from bot.models import BotClearanceAssignment

        try:
            clearance_assignment = BotClearanceAssignment.objects.get(botpc=botpc)
        except BotClearanceAssignment.DoesNotExist:
            return

        # Check if already allocated
        existing = PaymentAllocation.objects.filter(
            payment=payment,
            bot_clearance_assignment=clearance_assignment
        ).exists()
        if existing:
            return  # Already allocated, skip

        remaining_amount = payment.amount

        if clearance_assignment.balance > 0 and remaining_amount > 0:
            allocation_amount = min(remaining_amount, clearance_assignment.balance)

            # Use get_or_create to prevent duplicates
            allocation, created = PaymentAllocation.objects.get_or_create(
                payment=payment,
                bot_clearance_assignment=clearance_assignment,
                defaults={'amount_allocated': allocation_amount}
            )

            if created:
                clearance_assignment.amount_paid += allocation_amount
                clearance_assignment.save()

    def _auto_allocate_admission_payment(self, payment, apc):
        """Auto-allocate payment to admission fees. Checks if already paid to prevent duplicates."""
        from enrollment.models import Admission

        try:
            admission = Admission.objects.get(application_code=apc)
        except Admission.DoesNotExist:
            SuspenseAccount.objects.get_or_create(
                payment=payment,
                defaults={
                    'reason': 'Invalid APC',
                    'description': f'Admission not found for application code: {apc}'
                }
            )
            return

        # Check if already paid (prevent duplicate allocation)
        if admission.has_paid == 1 and admission.adm_payment_ref:
            return  # Already allocated, skip

        admission.has_paid = 1
        admission.amount = payment.amount
        admission.adm_payment_ref = payment.payment_reference
        admission.payment_date = payment.payment_date.date()
        admission.save()


class ManualPaymentAllocationView(APIView):
    """View to manually allocate payment to specific fees"""

    @swagger_auto_schema(
        operation_description="Manually allocate payment to specific fee assignments",
        request_body=ManualAllocationSerializer,
        responses={
            200: openapi.Response(
                description="Payment allocated",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'allocations': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
            400: "Bad Request",
            404: "Not Found"
        }
    )
    def post(self, request, pk):
        """Manually allocate payment amounts to specific fees"""
        try:
            payment = Payment.objects.get(pk=pk)
        except Payment.DoesNotExist:
            return Response(
                {"error": "Payment not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = ManualAllocationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        allocations_data = serializer.validated_data['allocations']

        # Calculate total allocation amount
        total_allocation = sum(Decimal(str(a['amount'])) for a in allocations_data)

        # Check if payment has sufficient amount
        already_allocated = PaymentAllocation.objects.filter(payment=payment).aggregate(
            total=Sum('amount_allocated')
        )['total'] or Decimal('0')

        available_amount = payment.amount - already_allocated

        if total_allocation > available_amount:
            return Response(
                {"error": f"Insufficient payment amount. Available: {available_amount}, Requested: {total_allocation}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        created_allocations = []

        with transaction.atomic():
            for allocation_data in allocations_data:
                fee_assignment = StudentFeeAssignment.objects.get(
                    id=allocation_data['student_fee_assignment_id']
                )
                amount = Decimal(str(allocation_data['amount']))

                # Create allocation
                allocation = PaymentAllocation.objects.create(
                    payment=payment,
                    student_fee_assignment=fee_assignment,
                    amount_allocated=amount,
                    allocated_by=request.user,
                    notes=allocation_data.get('notes', '')
                )

                # Update fee assignment
                fee_assignment.amount_paid += amount
                fee_assignment.save()

                created_allocations.append(allocation)

        allocation_serializer = PaymentAllocationSerializer(created_allocations, many=True)

        return Response({
            'message': 'Payment allocated successfully',
            'allocations': allocation_serializer.data
        }, status=status.HTTP_200_OK)


class StudentPaymentsView(APIView):
    """View to get all payments for a student by SPC"""

    @swagger_auto_schema(
        operation_description="Get all payments for a student by SPC",
        manual_parameters=[
            openapi.Parameter('spc', openapi.IN_PATH, description="Student Payment Code", type=openapi.TYPE_STRING),
            openapi.Parameter('date_from', openapi.IN_QUERY, description="Filter from date", type=openapi.TYPE_STRING),
            openapi.Parameter('date_to', openapi.IN_QUERY, description="Filter to date", type=openapi.TYPE_STRING),
        ],
        responses={
            200: PaymentSerializer(many=True),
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

        payments = Payment.objects.filter(student=student)

        # Apply filters
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if date_from:
            payments = payments.filter(payment_date__gte=date_from)
        if date_to:
            payments = payments.filter(payment_date__lte=date_to)

        serializer = PaymentSerializer(payments, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DailyReconciliationFilter(filters.FilterSet):
    """Filter for DailyReconciliation"""
    date_from = filters.DateFilter(field_name='reconciliation_date', lookup_expr='gte')
    date_to = filters.DateFilter(field_name='reconciliation_date', lookup_expr='lte')
    status = filters.CharFilter(field_name='status')

    class Meta:
        model = DailyReconciliation
        fields = ['date_from', 'date_to', 'status']


class DailyReconciliationViewSet(viewsets.ModelViewSet):
    """ViewSet for Daily Reconciliation"""
    queryset = DailyReconciliation.objects.select_related('reconciled_by').all()
    serializer_class = DailyReconciliationSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = DailyReconciliationFilter

    @swagger_auto_schema(
        operation_description="Create/complete daily reconciliation",
        request_body=DailyReconciliationSerializer,
        responses={
            201: DailyReconciliationSerializer,
            400: "Bad Request"
        }
    )
    def create(self, request, *args, **kwargs):
        """Create daily reconciliation report"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        reconciliation_date = serializer.validated_data['reconciliation_date']

        # Check if reconciliation already exists for this date
        if DailyReconciliation.objects.filter(reconciliation_date=reconciliation_date).exists():
            return Response(
                {"error": "Reconciliation for this date already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            # Calculate totals from payments on this date
            payments_on_date = Payment.objects.filter(
                payment_date__date=reconciliation_date
            )

            total_payments = payments_on_date.aggregate(total=Sum('amount'))['total'] or Decimal('0')
            valid_payments = payments_on_date.filter(status='Valid').aggregate(total=Sum('amount'))['total'] or Decimal('0')
            suspense_payments = payments_on_date.filter(status='Suspense').aggregate(total=Sum('amount'))['total'] or Decimal('0')

            payment_count = payments_on_date.count()
            suspense_count = SuspenseAccount.objects.filter(
                payment__in=payments_on_date,
                resolved=False
            ).count()

            initial_status = 'In Progress'

            # Create reconciliation record
            reconciliation = DailyReconciliation.objects.create(
                reconciliation_date=reconciliation_date,
                total_payments=total_payments,
                total_valid_payments=valid_payments,
                total_suspense_payments=suspense_payments,
                payment_count=payment_count,
                suspense_count=suspense_count,
                reconciled_by=request.user,
                status=initial_status,
                notes=serializer.validated_data.get('notes', ''),
                bank_statement_file=serializer.validated_data.get('bank_statement_file')
            )

        return Response(
            DailyReconciliationSerializer(reconciliation).data,
            status=status.HTTP_201_CREATED
        )

    @swagger_auto_schema(
        operation_description="Export reconciliation report",
        responses={
            200: "File download",
            404: "Not Found"
        }
    )
    @action(detail=True, methods=['get'])
    def export(self, request, pk=None):
        """Export reconciliation report (PDF/Excel) - TODO: Implement file generation"""
        reconciliation = self.get_object()
        
        # TODO: Generate PDF or Excel report
        # For now, return JSON data
        serializer = self.get_serializer(reconciliation)
        return Response(serializer.data, status=status.HTTP_200_OK)
