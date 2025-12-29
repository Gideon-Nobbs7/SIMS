from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.parsers import (FileUploadParser, FormParser,
                                    MultiPartParser)
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Admission, Upload
from enrollment.serializers import (MultipleFileUploadSerializer,
                                    UploadFileSerializer)


class FileUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser, FileUploadParser]

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                name="files",
                in_=openapi.IN_FORM,
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_FILE),
                description="Upload one or more files (max 3)"
            ),
            openapi.Parameter(
                name="fileType",
                in_=openapi.IN_FORM,
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_STRING),
                description="Type for each file"
            ),
            openapi.Parameter(
                name="admissionID",
                in_=openapi.IN_FORM,
                type=openapi.TYPE_INTEGER,
                required=False,
                description="Provide admission ID or leave blank"
            ),
        ],
        responses={
                200: "Success",
                201: "Created",
                400: "Bad Request",
                401: "Unauthorised"
            },
        )
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        user = request.user
        file_types_submitted = request.data.getlist("fileType") 
        new_files_list = request.FILES.getlist("files")

        admission_id = request.data.get("admissionID")

        try:
            with transaction.atomic():
                if not admission_id or admission_id == 0:
                    admission, created = Admission.objects.select_for_update().create(user=user)
                else:
                    try:
                        # lock admission to ensure only one request can retrieve admission with a lock
                        admission = Admission.objects.select_for_update().get(id=admission_id)
                        if admission.user != user:
                            return Response(
                                {"error": "You do not have permission to access this admission."},
                                status=status.HTTP_403_FORBIDDEN
                            )
                    except Admission.DoesNotExist:
                        return Response(
                            {"error": f"Admission with ID {admission_id} not found."},
                            status=status.HTTP_401_UNAUTHORIZED
                        )
                
                if Upload.objects.filter(admission_id=admission, type__in=file_types_submitted).exists():
                    return Response(
                        {"error": "One or more of the provided file types have already been submitted for this admission."},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                MAX_FILES_TO_UPLOAD = 4

                existing_files_count = Upload.objects.filter(admission_id=admission).count()

                if existing_files_count >= MAX_FILES_TO_UPLOAD:
                    if new_files_list:
                        return Response(
                            {"error": "You cannot submit more than the required number of files"},
                            status=status.HTTP_400_BAD_REQUEST
                        )

                serializer = MultipleFileUploadSerializer(
                    data=request.data,
                    # context={"admission": admission, "request": request}
                )

                if serializer.is_valid(raise_exception=True):
                    uploaded_files = serializer.save(admission_id=admission)
                    response_serializer = UploadFileSerializer(uploaded_files, many=True)

                    return Response(
                        {
                            "userID": user.id,
                            "admissionID": admission.id,
                            "message": "Files uploaded successfully",
                            "files": response_serializer.data
                        }, status=status.HTTP_201_CREATED
                    )
                
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({
                "error": f"An error occured at: {str(e)}"
            }, status=status.HTTP_400_BAD_REQUEST)


    def get(self, request, *args, **kwargs):
        user = request.user
        admission_id = kwargs.get("admissionID")
        print(admission_id)

        if not admission_id:
            return Response(
                {"error": "admissionID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        cache_key = f"upload_{user.id}_{admission_id}"
        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data, status=status.HTTP_200_OK)
        
        try:        
            admission = Admission.objects.prefetch_related(
                Prefetch("upload", queryset=Upload.objects.all())
            ).get(id=admission_id)

            if not admission:
                return Response(
                        {"error": f"Admission with ID {admission_id} not found"},
                        status=status.HTTP_404_NOT_FOUND
                    )
            
            # if admission.user != user:
            #     return Response(
            #         {"error": "You do not have permission to access information about this admission."},
            #         status=status.HTTP_403_FORBIDDEN
            #     )

            upload = admission.upload
            serializer = UploadFileSerializer(upload, many=True)
            # cache.set(cache_key, serializer.data, 60 * 60)
            
            return Response({
                "admissionID": admission.id,
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        
        except Admission.DoesNotExist:
            return Response(
                {"error": f"Admission with ID {admission_id} not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        except Upload.DoesNotExist:
            return Response(
                {"error": f"No files are found with this admission"},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {"error": f"An error occured at: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
    
    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                name="files",
                in_=openapi.IN_FORM,
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_FILE),
                description="Upload a file"
            ),
            openapi.Parameter(
                name="fileType",
                in_=openapi.IN_FORM,
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_STRING),
                description="Type for each file"
            ),
            openapi.Parameter(
                name="admissionID",
                in_=openapi.IN_PATH,
                type=openapi.TYPE_INTEGER,
                required=True,
                description="Provide admission ID"
            ),
        ],
        responses={
                200: "Success",
                400: "Bad Request",
                401: "Unauthorised"
            },
        )
    def put(self, request, *args, **kwargs):
        user = request.user
        admission_id = kwargs.get("admissionID")
        file_type = request.data.get("fileType")

        if file_type is None:
            return Response(
                {"error": "Choose a file type update"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            instance = Upload.objects.get(type=file_type, admission_id=admission_id, admission_id__user=user)
        except Upload.DoesNotExist:
            return Response(
                {"detail": "File not found. Select the correct file type"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        serializer = UploadFileSerializer(instance, data=request.data, partial=True)
        if serializer.is_valid(raise_exception=True):
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
    def delete(self, request, *args, **kwargs):
        user = request.user
        admission_id = kwargs.get("admissionID")

        try:
            files = Upload.objects.filter(admission_id=admission_id, admission_id__user=user).all()
        except Upload.DoesNotExist:
            return Response(
                {"detail": "Files not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        files.delete()
        return Response(
            {"detail": "Files have been deleted successfully"},
            status=status.HTTP_200_OK
        )
    

class FileUploadDeleteView(APIView):
    def delete(self, request, *args, **kwargs):
        user = request.user
        file_id = kwargs.get("id")

        try:
            file = Upload.objects.get(id=file_id, admission_id__user=user)
        except Upload.DoesNotExist:
            return Response(
                {"detail": "File not found. Select the correct file type"},
                status=status.HTTP_404_NOT_FOUND
            )
        
        file.delete()
        return Response(
            {"detail": "File deleted successfully"},
            status=status.HTTP_200_OK
        )