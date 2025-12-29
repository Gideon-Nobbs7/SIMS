from celery import shared_task
from django.contrib.auth import get_user_model

from .utils.email import send_password_reset_email

User = get_user_model()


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
