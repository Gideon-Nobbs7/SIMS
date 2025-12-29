from django.db import transaction
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import LOCKED_STATUS, SubjectTeacher


class SubmitAPIView(APIView):

    @swagger_auto_schema(
        operation_description="Subject Teacher Submit Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "subjectTeacherID": openapi.Schema(
                    type=openapi.TYPE_INTEGER, description="Subject Teacher ID"),
            },
            required=["subjectTeacherID"]
        )
    )
    def post(self, request, *args, **kwargs):
        subject_teacher_id = request.data.get("subjectTeacherID")

        if not subject_teacher_id:
            return Response(
                {"error": "subjectTeacherID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        subject_teacher_status_exception = ["Submitted", "Approved", "Published"]

        try:
            with transaction.atomic():
                subject_teacher = SubjectTeacher.objects.get(id=subject_teacher_id)

                if subject_teacher.status in subject_teacher_status_exception:
                    return Response(
                        {
                            "error": "Invalid submission",
                            "message": "Score sheet data has already been submitted."
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )
                elif subject_teacher.status == "Assigned":
                    subject_teacher.status = "Submitted"
                    subject_teacher.locked = 1
                    subject_teacher.save(update_fields=["status", "locked"])
                    return Response(
                        {"message": f"Score sheet data submitted and locked successfully."},
                        status=status.HTTP_200_OK
                    )
                else:
                    return Response(
                        {"error": "Start admission process to submit"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
        except SubjectTeacher.DoesNotExist:
            return Response(
                {"error": f"Subject Teacher with ID {subject_teacher_id} not found."},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        


class UpdateStatusView(APIView):
    """
    Endpoint to update the status [Approved, Published, Released] of a subject teacher
    which determins what should be done to their related score sheet
    """
    @swagger_auto_schema(
        operation_description="Subject Teacher Update Status Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "subjectTeacherID": openapi.Schema(
                    type=openapi.TYPE_INTEGER, description="Subject Teacher ID"),
                "status": openapi.Schema(
                    type=openapi.TYPE_STRING, description="(Approved, Published, Released)"
                )
            },
            required=["subjectTeacherID"]
        )
    )
    def post(self, request):
        subject_teacher_id = request.data.get("subjectTeacherID")
        new_status = request.data.get("status")

        if not subject_teacher_id:
            return Response(
                {"error": "subjectTeacherID is required in payyload"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not status:
            return Response(
                {"error": "status is required in payload"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        valid_statuses = ["Approved", "Published", "Released"]
        if new_status not in valid_statuses:
            return Response({
                "error": f"Invalid status. Staus must be one of the following {', '.join(valid_statuses)}"
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            subject_teacher = SubjectTeacher.objects.get(id=subject_teacher_id)
            
            if new_status == "Released":
                subject_teacher.status = "Assigned"
                subject_teacher.locked = 0
                subject_teacher.save(update_fields=["status", "locked"])
                return Response(
                    {"message": f"Score sheet data has been released and unlocked successfully for an edit"},
                    status=status.HTTP_200_OK
                )
            else:
                subject_teacher.status = new_status
                subject_teacher.locked = 1
                subject_teacher.save(update_fields=["status", "locked"])
                return Response(
                        {"message": f"Score sheet data {new_status.lower()} and locked successfully."},
                        status=status.HTTP_200_OK
                    )
        except SubjectTeacher.DoesNotExist:
            return Response(
                {"error": f"Subject Teacher with ID {subject_teacher_id} not found."},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        