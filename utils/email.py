from django.conf import settings
from django.core.mail import EmailMessage, get_connection, send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags


def send_password_reset_email(user, token):
    """Send password reset email to user"""
    reset_url = f"{settings.FRONTEND_URL}/auth/reset-password?token={token}"

    subject = "Password Reset Request"

    html_message = f"""
        <html>
            <body>
                <h2>Password Reset Request</h2>
                <p>Hi {user.username},</p>
                <p>You requested to reset your password. Click the link below to reset it:</p>
                <p><a href="{reset_url}" style="background-color: #2196F3; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Reset Password</a></p>
                <p>Or copy and paste this link into your browser:</p>
                <p>{reset_url}</p>
                <p>This link will expire in 1 hour.</p>
                <p>If you didn't request this, please ignore this email.</p>
                <br>
                <p>Best regards,<br>Edunexus</p>
            </body>
        </html>
    """

    plain_message = strip_tags(html_message)

    send_mail(
        subject=subject,
        message=plain_message,
        html_message=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False
    )

    