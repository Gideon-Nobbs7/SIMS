from django.db import models, transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from enrollment.models import Student
from finance.models import FeeStructure, StudentFeeAssignment


@receiver(post_save, sender=Student)
def auto_assign_fees_on_spc_assignment(sender, instance, created, **kwargs):
    """
    Auto-assign active fee structures when a student gets SPC assigned.

    This signal triggers when:
    1. A student's SPC is set (from None to a value)
    2. A new student is created with SPC already set

    Business Rules:
    - Only assigns fees from ACTIVE fee structures (is_active=1)
    - Matches based on: acadyr, school_class (if specified), term (if specified)
    - Skips fee structures that are already assigned to the student
    - Uses atomic transaction to ensure all-or-nothing assignment
    """
    # Only proceed if student has an SPC
    if not instance.spc:
        return

    # For updates (not new students), check if this is an SPC assignment
    # by seeing if any fee assignments already exist
    # If student already has fee assignments, this is likely not the first time SPC is set
    if not created:
        existing_assignments = StudentFeeAssignment.objects.filter(student=instance).exists()
        if existing_assignments:
            # Student already has assignments, likely SPC was already set before
            # Skip to avoid redundant processing (the assignment loop below also checks for duplicates)
            return

    # Find all active fee structures matching this student's criteria
    fee_structures_query = FeeStructure.objects.filter(
        is_active=1,
        acadyr=instance.current_acadyr
    )

    # Filter by class if student has a class assigned
    if instance.class_applied:
        # Include fee structures that match this class OR have no class specified (apply to all)
        fee_structures_query = fee_structures_query.filter(
            models.Q(school_class=instance.class_applied) | models.Q(school_class__isnull=True)
        )
    else:
        # Student has no class, only assign fee structures with no class requirement
        fee_structures_query = fee_structures_query.filter(school_class__isnull=True)

    # Filter by term if student has a current term
    if instance.current_term:
        # Include fee structures that match this term OR have no term specified (annual fees)
        fee_structures_query = fee_structures_query.filter(
            models.Q(term=instance.current_term) | models.Q(term__isnull=True)
        )
    else:
        # Student has no current term, only assign annual fees (no term requirement)
        fee_structures_query = fee_structures_query.filter(term__isnull=True)

    fee_structures = fee_structures_query.all()
    assigned_count = 0

    with transaction.atomic():
        for fee_structure in fee_structures:
            # Check if assignment already exists
            if not StudentFeeAssignment.objects.filter(
                student=instance,
                fee_structure=fee_structure,
                term=fee_structure.term,
                acadyr=fee_structure.acadyr
            ).exists():
                # Create new fee assignment
                StudentFeeAssignment.objects.create(
                    student=instance,
                    fee_structure=fee_structure,
                    term=fee_structure.term,
                    acadyr=fee_structure.acadyr,
                    amount_due=fee_structure.amount,
                    amount_paid=0,
                    auto_assigned=True
                )
                assigned_count += 1

    # Log for debugging (optional - can be removed in production)
    if assigned_count > 0:
        print(f"Auto-assigned {assigned_count} fee structure(s) to student {instance.spc}")
