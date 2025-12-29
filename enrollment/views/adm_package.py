import json

from django.db import IntegrityError, transaction
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.parsers import (FileUploadParser, FormParser,
                                    MultiPartParser)
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import *
from enrollment.serializers import AdmissionPackageSerializer


class AdmissionPackageViewSet(APIView):
    parser_classes = [MultiPartParser, FormParser, FileUploadParser]
    # add permission class in the future

    # @swagger_auto_schema(
    #     operation_description="Create or update complete admission with files",
    #     request_body=AdmissionPackageSerializer,
    #     responses={
    #         201: openapi.Response("Created", AdmissionPackageSerializer),
    #         200: openapi.Response("Updated", AdmissionPackageSerializer),
    #         400: "Bad Request",
    #         404: "Not Found"
    #     }
    # )
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        user = request.user
        admission_id = request.data.get("admissionID")
        files = request.FILES.getlist("files")
        file_types = request.data.getlist("fileType")

        parsed_data = {}
        for key in ["admission", "guardian", "emergency", "student"]:
            if key in request.data:
                try:
                    parsed_data[key] = json.loads(request.data[key])
                except json.JSONDecodeError:
                    return Response(
                        {"error": f"Invalid JSON in {key} field"}
                    )
        
        if admission_id:
            parsed_data["admissionID"] = admission_id
        
        if files:
            parsed_data["files"] = files
        if file_types:
            parsed_data["fileType"] = file_types
        
        is_update = admission_id and admission_id != 0
        
        with transaction.atomic():
            if is_update:
                try:
                    admission = Admission.objects.select_for_update().get(
                        id=admission_id, 
                        user=user
                    )
                except Admission.DoesNotExist:
                    return Response(
                        {"error": f"Admission with ID {admission_id} not found."},
                        status=status.HTTP_404_NOT_FOUND
                    )
                
                guardian = ParentGuardian.objects.filter(admission_id=admission).first()
                emergency = EmergencyContact.objects.filter(admission_id=admission).first()
                student = Student.objects.filter(admission_id=admission).first()
                uploads = list(Upload.objects.filter(admission_id=admission))
                
                instance = {
                    "admission": admission,
                    "guardian": guardian,
                    "emergency": emergency,
                    "student": student,
                    "uploads": uploads
                }
                
                serializer = AdmissionPackageSerializer(
                    instance=instance,
                    data=parsed_data,
                    context={"request": request},
                    partial=True
                )
                serializer.is_valid(raise_exception=True)
                serializer.save()
                
                return Response(
                    {
                        "message": "Admission updated successfully",
                        "data": serializer.data
                    },
                    status=status.HTTP_200_OK
                )
            
            # CREATE MODE
            serializer = AdmissionPackageSerializer(
                data=parsed_data, 
                context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()
            
            return Response(
                {
                    "message": "Admission created successfully",
                    "data": serializer.data
                },
                status=status.HTTP_201_CREATED
            )
            

