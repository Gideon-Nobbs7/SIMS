from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from django.utils.html import strip_tags


def send_transport_booking_email(user, student, route, transport_type, amount):
    """
    Sends a professional transport booking confirmation email
    with invoice / receipt details after successful payment.

    Args:
        student: student model data
        route: route a student live on
        transport_type: one way/both ways
        amount: amount paid
    """

    subject = "Transport Booking Confirmation & Payment Receipt | Edunexus"

    invoice_number = f"INV-{timezone.now().strftime('%Y%m%d')}"
    payment_date = timezone.now().strftime("%d %B, %Y")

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
                        We are pleased to confirm that the <strong>school transport booking</strong>
                        for your child has been successfully completed and paid for.
                        This email also serves as your official <strong>payment receipt</strong>.
                    </p>

                    <!-- Booking Summary -->
                    <div style="margin: 20px 0; padding: 15px;
                        background-color: #f8f9fa; border-left: 5px solid #0d6efd;">
                        <p style="margin: 0; font-size: 16px;">
                            <strong>Transport Booking Summary</strong>
                        </p>
                        <ul style="margin: 10px 0 0; padding-left: 18px; color: #555;">
                            <li><strong>Student Name:</strong> {student.get_full_name()}</li>
                            <li><strong>Route:</strong> {route.name}</li>
                            <li><strong>Transport Type:</strong> {transport_type.name}</li>
                        </ul>
                    </div>

                    <!-- Invoice Section -->
                    <div style="margin: 20px 0; padding: 15px;
                        background-color: #f8f9fa; border-left: 5px solid #28a745;">
                        <p style="margin: 0; font-size: 16px;">
                            <strong>Payment Receipt</strong>
                        </p>
                        <ul style="margin: 10px 0 0; padding-left: 18px; color: #555;">
                            <li><strong>Invoice Number:</strong> {invoice_number}</li>
                            <li><strong>Payment Date:</strong> {payment_date}</li>
                            <li><strong>Amount Paid:</strong>UGX {amount}</li>
                            <li><strong>Payment Status:</strong>
                                <span style="color: #28a745; font-weight: bold;">Successful</span>
                            </li>
                        </ul>
                    </div>

                    <p style="line-height: 1.6; color: #555;">
                        The transport service will commence in accordance with the school’s
                        transport schedule. Kindly ensure that your child is available at the
                        designated pickup point on time.
                    </p>

                    <p style="line-height: 1.6; color: #555;">
                        If you require any clarification or need assistance regarding this booking,
                        please contact the school administration or transport office.
                    </p>

                    <p style="margin-top: 30px;">
                        Kind regards,<br>
                        <strong>Transport Management Team</strong><br>
                        <strong>Hillside Schools Naalya</strong>
                    </p>
                </td>
            </tr>

            <!-- Footer -->
            <tr>
                <td style="padding-top: 15px; border-top: 1px solid #eee;">
                    <p style="color: #777; font-size: 12px; margin: 0;">
                        This email serves as an official receipt for your payment.
                        Please keep it for your records.
                    </p>
                    <p style="color: #777; font-size: 12px; margin: 5px 0 0;">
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
