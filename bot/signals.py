"""
BOT Signals

Auto-create pickup lists when clearance assignments are paid.
"""

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from bot.models import BotClearanceAssignment, BotDistribution, BotPickupList


@receiver(post_save, sender=BotClearanceAssignment)
def auto_create_pickup_list_on_payment(sender, instance, created, **kwargs):
    """
    Auto-create pickup list when clearance assignment is marked as Paid.

    This signal triggers when:
    1. A clearance assignment's status changes to 'Paid'
    2. No pickup list exists for this assignment yet

    Business Rules:
    - Only creates pickup list for 'Paid' status
    - Skips if pickup list already exists
    - Creates distribution items from paid selections
    - Sets assignment status to 'Ready for Pickup'
    """
    # Only proceed if status is Paid
    if instance.status != 'Paid':
        return

    # Check if pickup list already exists for this assignment
    if BotPickupList.objects.filter(clearance_assignment=instance).exists():
        return

    # Get paid/confirmed selections
    selections = instance.selections.filter(status__in=['Paid', 'Confirmed'])

    if not selections.exists():
        # No selections to process
        return

    # Create pickup list automatically
    with transaction.atomic():
        # Create the pickup list
        pickup_list = BotPickupList.objects.create(
            clearance_assignment=instance,
            status='Pending',
            # No generated_by user since this is automatic
        )

        # Auto-generate distribution items from clearance selections
        for selection in selections:
            BotDistribution.objects.create(
                pickup_list=pickup_list,
                clearance_selection=selection,
                quantity_prepared=selection.quantity,
                status='Pending'
            )

        # Update assignment status to Ready for Pickup
        # Use update() instead of save() to avoid triggering this signal again
        BotClearanceAssignment.objects.filter(pk=instance.pk).update(
            status='Ready for Pickup'
        )

        # Update selection status
        selections.update(status='Paid')

        print(f"Auto-created pickup list {pickup_list.list_number} for assignment {instance.botpc}")
