"""
Transport Fee Utilities

Helper functions for managing transport fee assignments and bookings.
"""


def create_transport_fee_from_booking(booking):
    """
    Create TransportFeeAssignment from StudentTransportBooking.
    
    This function creates a fee assignment for a transport booking by looking up
    the appropriate tariff based on the bus stop and transport type.
    
    Args:
        booking: StudentTransportBooking instance
    
    Returns:
        TransportFeeAssignment instance or None if tariff not found
    """
    from finance.models import TransportFeeAssignment
    from transportation.models import TransportTariff

    # Check if assignment already exists
    if hasattr(booking, 'transport_fee_assignment'):
        return booking.transport_fee_assignment
    
    if not booking.student:
        raise ValueError(f"Booking {booking.id} has no student assigned!")
    
    # Get tariff for this booking
    tariff = TransportTariff.objects.filter(
        route=booking.route,
        transport_type=booking.transport_type
    ).first()
    
    if not tariff:
        # No tariff found, cannot create assignment
        return None
    
    # Create transport fee assignment
    assignment = TransportFeeAssignment.objects.create(
        student_transport_booking=booking,
        student=booking.student,
        term=booking.term,
        acadyr=booking.acadyr,
        route=booking.route if booking.route else None,
        transport_type=booking.transport_type,
        amount_due=tariff.tariff
    )
    
    return assignment


def update_transport_booking_status(transport_fee_assignment):
    """
    Update StudentTransportBooking status when transport fee is fully paid.
    
    When a transport fee is fully paid, this function updates the corresponding
    transport booking status to 'Active'.
    
    Args:
        transport_fee_assignment: TransportFeeAssignment instance
    """
    if transport_fee_assignment.status == 'Fully Paid':
        booking = transport_fee_assignment.student_transport_booking
        booking.status = 'Active'
        booking.save(update_fields=['status', 'updated_at'])
