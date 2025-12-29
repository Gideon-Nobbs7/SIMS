from django.db import transaction
from django.shortcuts import render
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Admission, PayItem, Student, StudentPayment


class PaymentAPIView(APIView):
    def post(self, request, *args, **kwargs):
        admission_id = request.data.get("admissionID")

        if not admission_id:
            return Response(
                {"error": "admissionID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        return
