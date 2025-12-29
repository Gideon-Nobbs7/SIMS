from celery import shared_task

from accounts.models import User
from accounts.utils.email import send_email_otp, send_password_reset_email
from enrollment.models import Student
from enrollment.utils.email import send_admission_status_update_email
from finance.models import TransportFeeAssignment
from finance.utils.email import send_transport_booking_email


@shared_task(bind=True, max_tries=3)
def send_password_reset_email_task(self, user_id, token):
    """Celery task to send password reset email to users with token"""
    try:
        user = User.objects.get(id=user_id)
        send_password_reset_email(user, token)
    except User.DoesNotExist:
        pass # prevent user_id enumeration
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)
    

@shared_task(bind=True, max_tries=3)
def send_email_otp_task(self, user_id, otp):
    """Celery task to send otp to user email"""
    try:
        user = User.objects.get(id=user_id)
        send_email_otp(user, otp)
    except User.DoesNotExist:
        pass # prevent user_id enumeration
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)
    

@shared_task(bind=True, max_tries=3)
def send_admission_update_email_task(self, user_id, student_id, admission_status):
    """Celery task to send admission update to parent email"""
    try:
        user = User.objects.get(id=user_id)
        student = Student.objects.get(id=student_id)
        send_admission_status_update_email(user, student, admission_status)
    except User.DoesNotExist:
        pass # prevent user_id enumeration
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)
    

@shared_task(bind=True, max_tries=3)
def send_transport_booking_email_task(self, transport_assignment_id):
    try:
        transport_assignment = (
            TransportFeeAssignment.objects.select_related("route", "student", "transport_type")
        ).get(id=transport_assignment_id)

        send_transport_booking_email(
            user=transport_assignment.student.admission_id.user,
            student=transport_assignment.student,
            route=transport_assignment.route,
            transport_type=transport_assignment.transport_type,
            amount=transport_assignment.amount_paid
        )
        
    except User.DoesNotExist:
        pass
    except TransportFeeAssignment.DoesNotExist:
        pass
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)
        
    