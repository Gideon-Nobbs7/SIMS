from django.conf import settings
from django.core.mail import EmailMessage, get_connection, send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from accounts.models import User


def send_password_reset_email(user, token):
    """Send password reset email to user"""
    reset_url = f"{settings.FRONTEND_URL}/auth/reset/confirm?token={token}"
    # user_first_name = user.full_name.split(" ")[0] if user.full_name else None
    user_first_name = ""

    subject = "Password Reset Request"

    html_message = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Password Reset Request</title>
        </head>
        <body style="font-family: Arial, sans-serif; background-color: #f4f4f4; margin: 0; padding: 0;">
            <table role="presentation" align="center" cellspacing="0" cellpadding="0" width="100%" 
                style="max-width: 600px; background-color: #ffffff; padding: 20px; 
                border: 1px solid #e0e0e0; border-radius: 8px; margin: 20px auto;">
                
                <!-- Header / Logo -->
                <tr>
                    <td style="text-align: center; padding-bottom: 20px; border-bottom: 1px solid #eee;">
                        <h1 style="color: #0056b3; margin: 0;">Edunexus</h1>
                    </td>
                </tr>

                <!-- Main Content -->
                <tr>
                    <td style="padding: 20px 0;">
                        <h2 style="color: #333333;">Hello {user_first_name},</h2>
                        <p style="color: #555555; line-height: 1.6;">
                            We received a request to reset your password.  
                            Click the button below to proceed with creating a new password.
                        </p>
                    </td>
                </tr>

                <!-- Reset Button -->
                <tr>
                    <td style="text-align: center; padding: 20px 0;">
                        <a href="{reset_url}" 
                            style="background-color: #0056b3; color: white; padding: 12px 25px; 
                            text-decoration: none; border-radius: 6px; font-size: 16px; display: inline-block;">
                            Reset Password
                        </a>
                    </td>
                </tr>

                <!-- Backup Link -->
                <tr>
                    <td style="padding: 10px 0;">
                        <p style="color: #555555; line-height: 1.5;">
                            If the button doesn't work, copy and paste the link below into your browser:
                        </p>
                        <p style="color: #0056b3; font-size: 14px; word-break: break-all;">
                            {reset_url}
                        </p>
                        <p style="color: #777777; font-size: 12px;">
                            This password reset link will expire in 1 hour for security reasons.
                        </p>
                    </td>
                </tr>

                <!-- Footer -->
                <tr>
                    <td style="padding-top: 20px; border-top: 1px solid #eee;">
                        <p style="color: #777777; font-size: 12px;">
                            If you did not request a password reset, you can safely ignore this email.
                        </p>
                        <p style="color: #777777; font-size: 12px; margin: 0;">
                            &copy; 2025 Edunexus.
                        </p>
                    </td>
                </tr>

            </table>
        </body>
        </html>
    """


    plain_message = strip_tags(html_message)
    # If html template is being used
    # email_body = render_to_string(html_message)

    send_mail(
        subject=subject,
        message=plain_message,
        html_message=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False
    )

    # Celery task is not working...logs: please run connect() first

    # A connection for a new email
    # connection = get_connection(
    #     host=settings.EMAIL_HOST,
    #     port=settings.EMAIL_PORT,
    #     username=settings.EMAIL_HOST_USER,
    #     password=settings.EMAIL_HOST_PASSWORD,
    #     use_tls=settings.EMAIL_USE_TLS,
    #     fail_silently=False,
    # )

    # try:

    #     connection.open()

    #     email = EmailMessage(
    #         subject=subject,
    #         body=html_message,
    #         from_email=settings.DEFAULT_FROM_EMAIL,
    #         to=[user.email],
    #         connection=connection
    #     )
    #     email.content_subtype = "html"

    #     email.send()

    # except Exception as e:
    #     raise
    # finally:
    #     connection.close()


def send_email_otp(user, otp):
    """Send otp to registered user email"""
    subject = "Edunexus Account Verification Code (OTP)"
    # user_first_name = user.full_name.split(" ")[0]
    user_first_name = ""

    html_message = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>{subject}</title>
        </head>
        <body style="font-family: Arial, sans-serif; background-color: #f4f4f4; margin: 0; padding: 0;">
            <table role="presentation" align="center" cellspacing="0" cellpadding="0" width="100%" style="max-width: 600px; background-color: #ffffff; padding: 20px; border: 1px solid #e0e0e0; border-radius: 8px; margin: 20px auto;">
                
                <!-- Header/Logo Section -->
                <tr>
                    <td style="text-align: center; padding-bottom: 20px; border-bottom: 1px solid #eee;">
                        <!-- Replace with your actual logo image if you have one -->
                        <h1 style="color: #0056b3; margin: 0;">Edunexus</h1>
                    </td>
                </tr>

                <!-- Content Section -->
                <tr>
                    <td style="padding: 20px 0;">
                        <h2 style="color: #333333;">Hello {user_first_name},</h2>
                        <p style="color: #555555; line-height: 1.5;">
                            Please use the following One-Time Password (OTP) to verify your account. This code is valid for 5 minutes.
                        </p>
                    </td>
                </tr>

                <!-- OTP Code Section -->
                <tr>
                    <td style="text-align: center; padding: 15px; background-color: #eaf2f8; border-radius: 5px;">
                        <p style="font-size: 28px; font-weight: bold; color: #0056b3; margin: 0; letter-spacing: 3px;">
                            {otp}
                        </p>
                    </td>
                </tr>

                <!-- Footer/Instructions Section -->
                <tr>
                    <td style="padding-top: 20px; border-top: 1px solid #eee; margin-top: 20px;">
                        <p style="color: #777777; font-size: 12px;">
                            If you did not request this code, please ignore this email. Do not share your OTP with anyone.
                        </p>
                        <p style="color: #777777; font-size: 12px; margin: 0;">
                            &copy; 2025 Edunexus.
                        </p>
                    </td>
                </tr>

            </table>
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