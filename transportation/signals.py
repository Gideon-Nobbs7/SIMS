from django.db.models.signals import post_save
from django.dispatch import receiver

from transportation.models import StudentTransportBooking


@receiver(post_save, sender=StudentTransportBooking)
def create_transport_fee_assignment(sender, instance, created, **kwargs):
    """
    Auto-create TransportFeeAssignment when StudentTransportBooking is created
    
    This signal ensures that whenever a student books transport, a corresponding
    finance record is automatically created for payment tracking.
    """
    if created:
        # Avoid circular import
        from finance.utils import create_transport_fee_from_booking

        # Create the transport fee assignment
        assignment = create_transport_fee_from_booking(instance)
        
        if assignment:
            # TODO: Trigger notification to parent about transport fee
            # This would send SMS/Email with TPC and amount details
            pass
