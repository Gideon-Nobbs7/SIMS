"""
SchoolPay Transaction Sync Service

This service handles synchronization of payments from SchoolPay to the system,
including deduplication, student matching, and auto-allocation to fees.
"""

import logging
from datetime import datetime
from decimal import Decimal
from typing import Dict, List

from django.db import transaction
from django.db.models import Case, IntegerField, Q, Value, When
from django.utils import timezone

from enrollment.models import Student
from finance.models import (Payment, PaymentAllocation,
                            PaymentGatewayTransaction, StudentFeeAssignment)
from finance.utils.schoolpay import SchoolPayError, schoolpay_api

logger = logging.getLogger(__name__)


class SchoolPaySyncService:
    """
    Service for syncing transactions from SchoolPay
    """

    def __init__(self):
        self.api = schoolpay_api

    def sync_transactions_by_date(self, date_str: str) -> Dict:
        """
        Sync transactions for a specific date.

        Args:
            date_str: Date in format "YYYY-MM-DD"

        Returns:
            Dict with sync results:
                - total_transactions: Total fetched
                - processed: Successfully processed
                - duplicates: Skipped duplicates
                - errors: Failed transactions
                - error_details: List of error messages
        """
        try:
            # Call SchoolPay API to get transactions
            response = self.api.sync_transactions_by_date(date_str)
            transactions = response.get('transactions', [])

            return self._process_transactions(transactions)

        except SchoolPayError as e:
            logger.error(f"SchoolPay API error syncing {date_str}: {str(e)}")
            raise

    def sync_transactions_by_date_range(self, from_date: str, to_date: str) -> Dict:
        """
        Sync transactions for a date range.

        Args:
            from_date: Start date in format "YYYY-MM-DD"
            to_date: End date in format "YYYY-MM-DD"

        Returns:
            Dict with sync results
        """
        try:
            # Call SchoolPay API to get transactions
            response = self.api.sync_transactions_by_date_range(from_date, to_date)
            transactions = response.get('transactions', [])

            return self._process_transactions(transactions)

        except SchoolPayError as e:
            logger.error(f"SchoolPay API error syncing {from_date} to {to_date}: {str(e)}")
            raise

    def _process_transactions(self, transactions: List[Dict]) -> Dict:
        """
        Process a list of SchoolPay transactions.

        Args:
            transactions: List of transaction dictionaries from SchoolPay

        Returns:
            Dict with processing statistics
        """
        stats = {
            'total_transactions': len(transactions),
            'processed': 0,
            'duplicates': 0,
            'errors': 0,
            'error_details': []
        }

        for txn_data in transactions:
            try:
                result = self._process_single_transaction(txn_data)
                if result == 'duplicate':
                    stats['duplicates'] += 1
                elif result == 'success':
                    stats['processed'] += 1
            except Exception as e:
                stats['errors'] += 1
                error_msg = f"Transaction {txn_data.get('schoolpayReceiptNumber', 'unknown')}: {str(e)}"
                stats['error_details'].append(error_msg)
                logger.error(f"Error processing transaction: {error_msg}")

        return stats

    @transaction.atomic
    def _process_single_transaction(self, txn_data: Dict) -> str:
        """
        Process a single SchoolPay transaction.

        Transaction data format:
        {
            "schoolpayReceiptNumber": "50535697",
            "studentPaymentCode": "1003759570",
            "amount": "1800000",
            "paymentDateAndTime": "2025-12-18 09:38:02",
            "sourcePaymentChannel": "MTN MobileMoney",
            "transactionCompletionStatus": "Completed"
        }

        Args:
            txn_data: Transaction dictionary from SchoolPay

        Returns:
            str: 'duplicate', 'success', or raises exception
        """
        # Extract data
        schoolpay_receipt = txn_data.get('schoolpayReceiptNumber')
        student_payment_code = txn_data.get('studentPaymentCode')
        amount = Decimal(txn_data.get('amount', '0'))
        payment_date_str = txn_data.get('paymentDateAndTime')
        source_channel = txn_data.get('sourcePaymentChannel', 'SchoolPay')
        status = txn_data.get('transactionCompletionStatus', 'Completed')

        # Skip if not completed
        if status.lower() != 'completed':
            logger.info(f"Skipping incomplete transaction {schoolpay_receipt}: {status}")
            return 'skipped'

        # Check for duplicate using schoolpayReceiptNumber
        if Payment.objects.filter(payment_reference=schoolpay_receipt).exists():
            logger.info(f"Duplicate transaction found: {schoolpay_receipt}")
            return 'duplicate'

        # Parse payment date
        try:
            payment_date = datetime.strptime(payment_date_str, "%Y-%m-%d %H:%M:%S")
            payment_date = timezone.make_aware(payment_date)
        except (ValueError, TypeError):
            payment_date = timezone.now()

        # Determine payment method from source channel
        payment_method = self._map_payment_method(source_channel)

        # Find student by SPC
        try:
            student = Student.objects.get(spc=student_payment_code)
            payment_status = 'Valid'
        except Student.DoesNotExist:
            # Student not found - create as suspense
            logger.warning(f"Student not found for SPC {student_payment_code}")
            student = None
            payment_status = 'Suspense'

        # Create Payment record
        payment = Payment.objects.create(
            payment_reference=schoolpay_receipt,
            spc=student_payment_code,
            student=student,
            amount=amount,
            payment_date=payment_date,
            payment_method=payment_method,
            payment_channel='SCHOOLPAY',
            status=payment_status,
            validation_status='Auto Validated',
            webhook_data=txn_data
        )

        # Create PaymentGatewayTransaction record
        PaymentGatewayTransaction.objects.create(
            payment=payment,
            gateway_name='SCHOOLPAY',
            gateway_reference=schoolpay_receipt,
            gateway_payment_method=source_channel,
            gateway_response=txn_data,
            gateway_status=status
        )

        # Auto-allocate if student found
        if student:
            self._auto_allocate_payment(payment, student)
            logger.info(f"Processed and allocated payment {schoolpay_receipt} for student {student.spc}")
        else:
            logger.info(f"Payment {schoolpay_receipt} created in suspense (student not found)")

        return 'success'

    def _map_payment_method(self, source_channel: str) -> str:
        """
        Map SchoolPay payment channel to internal payment method.

        Args:
            source_channel: SchoolPay channel (e.g., "MTN MobileMoney", "Bank Transfer")

        Returns:
            str: Internal payment method
        """
        channel_lower = source_channel.lower()

        if 'mobile' in channel_lower or 'momo' in channel_lower or 'mtn' in channel_lower or 'airtel' in channel_lower:
            return 'Mobile Money'
        elif 'bank' in channel_lower:
            return 'Bank Transfer'
        elif 'card' in channel_lower:
            return 'Card'
        else:
            return 'Mobile Money'  # Default

    def _auto_allocate_payment(self, payment, student):
        """
        Auto-allocate payment to outstanding fees with priority system:
        1. Overdue tuition fees (highest priority)
        2. Current term tuition fees
        3. Non-tuition fees (custom fees, by due_date, oldest first)
        4. Future term fees (if overpayment)

        Args:
            payment: Payment instance
            student: Student instance
        """
        remaining_amount = payment.amount

        # Get current date for overdue calculation
        current_date = timezone.now().date()

        # Priority ordering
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

            logger.debug(
                f"Allocated {allocation_amount} to fee {fee_assignment.id} "
                f"(priority {fee_assignment.priority})"
            )


# Singleton instance for easy import
schoolpay_sync_service = SchoolPaySyncService()
