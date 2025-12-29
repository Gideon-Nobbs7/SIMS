from django.conf import settings
from django.core.mail import send_mail
from django.utils.html import strip_tags

from enrollment.models import ADMISSION_STATUS


def send_admission_status_update_email(user, student, admission_status):
    """
    Sends a professional admission status update email based on the admission status.
    """

    subject = "Admission Status Update | Edunexus"

    # ---- Status-specific messaging ----
    if admission_status == ADMISSION_STATUS.INTERVIEW.value:
        status_color = "#f0ad4e"  # amber
        status_title = "Interview Invitation"
        status_message = (
            f"We are pleased to inform you that your application for {student.get_full_name()} has been shortlisted. "
            "You have been invited to proceed to the interview stage."
        )
        next_steps = (
            "Contact the school to know more about your interview schedule."
        )

    elif admission_status == ADMISSION_STATUS.ADMITTED.value:
        status_color = "#28a745"  # green
        status_title = "Admission Offered"
        status_message = (
            f"Congratulations! We are delighted to inform you that an application for {student.get_full_name()} has been "
            "offered admission."
        )
        next_steps = (
            "Kindly log in to your dashboard to pay 40% of your tuition fees, "
            "and also book and pay for a transport for your admitted child."
        )

    elif admission_status == ADMISSION_STATUS.REJECTED.value:
        status_color = "#dc3545"  # red
        status_title = "Application Outcome"
        status_message = (
            f"Thank you for your interest in our institution. "
            f"After careful consideration, we regret to inform you that "
            f"your application for {student.get_full_name()} was not successful."
        )
        next_steps = (
            "We encourage you to explore future opportunities and wish you "
            "every success in your academic pursuits."
        )
    
    elif admission_status == ADMISSION_STATUS.SUBMITTED.value:
        status_color = "#0d6efd"  # soft blue
        status_title = "Application Submitted"
        status_message = (
            f"Your application for {student.get_full_name()} has been successfully submitted "
            f"and received by the Hillside Schools Naalya Admissions Office. "
            f"Our team will review the application, and you will be notified of the next steps "
            f"in due course."
        )

    else:
        raise ValueError(
            f"Unsupported admission status for email: {admission_status}"
        )


    html_message = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{subject}</title>
    </head>
    <body style="font-family: Arial, sans-serif; background-color: #f4f4f4; margin: 0; padding: 0;">
        <table role="presentation" align="center" width="100%"
            style="max-width: 600px; background-color: #ffffff; padding: 24px;
            border: 1px solid #e0e0e0; border-radius: 8px; margin: 30px auto;">

            <!-- Body -->
            <tr>
                <td style="padding: 25px 0; color: #333;">
                    <p style="font-size: 16px;">
                        Hello,
                    </p>

                    <p style="line-height: 1.6; color: #555;">
                        {status_message}
                    </p>

                    <div style="margin: 20px 0; padding: 15px;
                        background-color: #f8f9fa; border-left: 5px solid {status_color};">
                        <p style="margin: 0; font-size: 16px;">
                            <strong>Status:</strong>
                            <span style="color: {status_color}; font-weight: bold;">
                                {status_title}
                            </span>
                        </p>
                    </div>

                    <p style="line-height: 1.6; color: #555;">
                        {next_steps}
                    </p>

                    <p style="margin-top: 30px;">
                        Kind regards,<br>
                        <strong>Hillside Schools Naalya</strong>
                    </p>
                </td>
            </tr>

            <!-- Footer -->
            <tr>
                <td style="padding-top: 15px; border-top: 1px solid #eee;">
                    <p style="color: #777; font-size: 12px; margin: 0;">
                        Please do not reply to this email.
                    </p>
                    <p style="color: #777; font-size: 12px; margin: 5px 0 0;">
                        &copy; 2025 Edunexus. All rights reserved.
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
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        html_message=html_message,
        fail_silently=False,
    )
