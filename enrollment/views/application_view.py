from django.core.cache import cache
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_cookie, vary_on_headers
from django_filters import rest_framework as filters
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.filters import AdmissionFilter
from enrollment.models import ADMISSION_STATUS, LOCKED_STATUS, Admission
from enrollment.serializers import (AdmissionSerializer,
                                    StudentAdmissionSerializer,
                                    StudentSerializer)


class AdmissionAPIView(APIView):

    def get(self, request, *args, **kwargs):
        user = request.user
        admission_id = kwargs.get("admissionID")

        if not admission_id:
            return Response(
                {"error": "Start admission process to obtain Admission ID"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        cache_key = f"admission_{user.id}_{admission_id}"

        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data, status=status.HTTP_200_OK)
        
        try:
            admission = Admission.objects.get(id=admission_id)
            serializer = AdmissionSerializer(admission)
            # print(serializer.data.keys())
            data = serializer.data
            # cache.set(cache_key, data, 60 * 60)
            return Response(data, status=status.HTTP_200_OK)
        
        except Admission.DoesNotExist:
            return Response(
                {"error": f"Admission with ID {admission_id} not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        

class UserAdmissionAPIView(APIView):
    """
    Get admission records for a user
    Parameters: user_id
    """

    def get(self, request, *args, **kwargs):
        user = request.user
        try:
            user_admissions = Admission.objects.select_related("student", "student__class_applied").filter(user=user).all()
            admissions_data = []

            # for user_adm in user_admissions:
            #     student = getattr(user_adm, "student", None)

            #     admissions_data.append({
            #         "admissionID": user_adm.id,
            #         "admissionCode": user_adm.application_code,
            #         "status": user_adm.status,
            #         "locked": user_adm.locked,
            #         "academicYear": user_adm.acadyr,
            #         "hasPaid": user_adm.has_paid,
            #         "dateSubmitted": user_adm.updated_at.strftime("%Y-%m-%d"),
            #         "studentData": StudentSerializer(student).data if student else None
            #     })

            serializer = AdmissionSerializer(user_admissions, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        except Admission.DoesNotExist:
            return Response(
                {"error": f"There are no admission records found"},
                status=status.HTTP_404_NOT_FOUND
            )
        

class AdmissionListAPIView(ListAPIView):
    serializer_class = StudentAdmissionSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = AdmissionFilter

    def get_queryset(self):
        user = self.request.user
        admission = Admission.objects.select_related("student", "user").filter(user=user)
        return admission


class AdmissionPaymentDetailAPIView(APIView):
    """
    Get detailed payment information for an admission
    Returns payment history and status for the admission fee
    """

    def get(self, request, admissionID, *args, **kwargs):
        try:
            admission = Admission.objects.get(id=admissionID, user=request.user)
        except Admission.DoesNotExist:
            return Response(
                {"error": f"Admission with ID {admissionID} not found or access denied."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Import Payment model
        from finance.models import Payment

        # Get all payments for this admission's application_code
        payments = Payment.objects.filter(apc=admission.application_code).order_by('-payment_date')

        # Calculate totals
        total_paid = sum(p.amount for p in payments if p.status == 'Valid')
        expected_amount = admission.amount if admission.amount else 0

        # Build payment list
        payment_list = []
        for payment in payments:
            payment_list.append({
                "paymentReference": payment.payment_reference,
                "amount": str(payment.amount),
                "status": payment.status,
                "paymentMethod": payment.payment_method,
                "paymentChannel": payment.payment_channel,
                "paymentDate": payment.payment_date.isoformat(),
                "validationStatus": payment.validation_status,
            })

        response_data = {
            "admissionID": admission.id,
            "applicationCode": admission.application_code,
            "admissionStatus": admission.status,
            "hasPaid": admission.has_paid,
            "expectedAmount": str(expected_amount),
            "totalPaid": str(total_paid),
            "balance": str(max(expected_amount - total_paid, 0)),
            "payments": payment_list,
            "lastPaymentDate": admission.payment_date.isoformat() if admission.payment_date else None,
        }

        return Response(response_data, status=status.HTTP_200_OK)