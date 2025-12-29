"""
Reconciliation Utilities

Functions to update daily reconciliation records when payments are created or validated.
"""
from decimal import Decimal

from django.db.models import Sum


def update_daily_reconciliation(payment_date):
    """
    Update or create daily reconciliation record for the given date.

    This function recalculates all reconciliation totals based on the current
    state of payments for that date. It should be called whenever:
    - A new payment is created
    - A payment is validated (moved from suspense to valid)
    - A payment status changes

    Args:
        payment_date: datetime or date object representing the payment date
    """
    from finance.models import DailyReconciliation, Payment, SuspenseAccount

    # Convert datetime to date if needed
    if hasattr(payment_date, 'date'):
        reconciliation_date = payment_date.date()
    else:
        reconciliation_date = payment_date

    # Get all payments for this date
    payments_on_date = Payment.objects.filter(
        payment_date__date=reconciliation_date
    )

    # Calculate totals
    total_payments = payments_on_date.aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0')

    valid_payments = payments_on_date.filter(
        status='Valid'
    ).aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0')

    suspense_payments = payments_on_date.filter(
        status='Suspense'
    ).aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0')

    payment_count = payments_on_date.count()

    suspense_count = SuspenseAccount.objects.filter(
        payment__in=payments_on_date,
        resolved=False
    ).count()

    # Check if reconciliation already exists
    existing_reconciliation = None
    try:
        existing_reconciliation = DailyReconciliation.objects.get(
            reconciliation_date=reconciliation_date
        )
    except DailyReconciliation.DoesNotExist:
        pass

    if existing_reconciliation:
        if existing_reconciliation.status == 'Completed':
            # If was completed and totals changed, needs review
            if (existing_reconciliation.total_payments != total_payments or
                existing_reconciliation.payment_count != payment_count):
                status = 'Requires Review'
            else:
                status = 'Completed'
        else:
            status = existing_reconciliation.status
    else:
        # New reconciliation always starts as 'In Progress'
        status = 'In Progress'

    # Update or create reconciliation record
    reconciliation, _ = DailyReconciliation.objects.update_or_create(
        reconciliation_date=reconciliation_date,
        defaults={
            'total_payments': total_payments,
            'total_valid_payments': valid_payments,
            'total_suspense_payments': suspense_payments,
            'payment_count': payment_count,
            'suspense_count': suspense_count,
            'status': status,
        }
    )

    return reconciliation


def get_reconciliation_for_date(payment_date):
    """
    Get the daily reconciliation record for a specific date.

    Args:
        payment_date: datetime or date object

    Returns:
        DailyReconciliation instance or None
    """
    from finance.models import DailyReconciliation

    # Convert datetime to date if needed
    if hasattr(payment_date, 'date'):
        reconciliation_date = payment_date.date()
    else:
        reconciliation_date = payment_date

    try:
        return DailyReconciliation.objects.get(reconciliation_date=reconciliation_date)
    except DailyReconciliation.DoesNotExist:
        return None
