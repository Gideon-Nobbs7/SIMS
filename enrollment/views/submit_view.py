from django.db import transaction
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import ADMISSION_STATUS, LOCKED_STATUS, Admission


class SubmitAPIView(APIView):

    @swagger_auto_schema(
        operation_description="Application Creation Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "admissionID": openapi.Schema(
                    type=openapi.TYPE_INTEGER, description="Admission ID for an application"),
            },
            required=["admissionID"]
        )
    )
    def post(self, request, *args, **kwargs):
        admission_id = request.data.get("admissionID")

        if not admission_id:
            return Response(
                {"error": "admissionID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        admission_status_exception = [
            "SUBMITTED", "REVIEWED", "INTERVIEW", "REJECTED", "ADMITTED",
            "ADMITTED_WITH_BOARDING"
        ]
        # print(admission_status_exception)
        
        try:
            with transaction.atomic():
                admission = Admission.objects.get(id=admission_id)
                print(admission.status)

                if admission.status in admission_status_exception:
                    return Response(
                        {
                            "error": "Invalid submission",
                            "message": "Admission has already been submitted."
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )
                elif admission.status == ADMISSION_STATUS.DRAFT:
                    admission.status = ADMISSION_STATUS.SUBMITTED
                    admission.locked = 1
                    admission.save(update_fields=["status", "locked"])
                    return Response(
                        {"message": f"Admission with ID {admission_id} submitted and locked successfully."},
                        status=status.HTTP_200_OK
                    )
                else:
                    return Response(
                        {"error": "Start admission process to submit"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
        except Admission.DoesNotExist:
            return Response(
                {"error": f"Admission with ID {admission_id} not found."},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        