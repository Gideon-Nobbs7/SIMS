from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_cookie, vary_on_headers
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Admission, InterviewScore
from enrollment.serializers import (InterviewScoreDeleteSerializer,
                                    InterviewScoreSerializer)


class InterviewScoreViewSet(viewsets.ModelViewSet):
    queryset = InterviewScore.objects.select_related("admission_id")
    serializer_class = InterviewScoreSerializer
    #permission_classes = [] # I will add permission class in the future

    @swagger_auto_schema(
        operation_description="InterviewScore Creation Docs",
        responses={
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=InterviewScoreSerializer
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    

    @swagger_auto_schema(
        operation_description="InterviewScore Updating Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=InterviewScoreSerializer
    )
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        partial = kwargs.pop("partial", False)

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid() 
        self.perform_update(serializer)
        return Response(
            {
                "message": "Interview score updated successfully",
                "data": serializer.data
            },
            status=status.HTTP_202_ACCEPTED
        )


class InterviewAPIView(APIView):

    def get(self, request, *args, **kwargs):
        user = request.user
        admission_id = kwargs.get("admissionID")
        print(admission_id)

        if not admission_id:
            return Response(
                {"error": "admissionID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        cache_key = f"interview_{user.id}_{admission_id}"
        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data, status=status.HTTP_200_OK)
        
        try:        
            admission = Admission.objects.prefetch_related(
                Prefetch("interview", queryset=InterviewScore.objects.all())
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

            interview = admission.interview
            serializer = InterviewScoreSerializer(interview, many=True)
            # cache.set(cache_key, serializer.data, 60 * 60)
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        except Admission.DoesNotExist:
            return Response(
                {"error": f"Admission with ID {admission_id} not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        except InterviewScore.DoesNotExist:
            return Response(
                {"error": f"Interview scores information not found with this admission"},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {"error": f"An error occured at: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
    
    @swagger_auto_schema(
        operation_description="InterviewScore Deletion Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised",
            404: "Not Found",
            500: "Internal Server Error"
        },
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "subject": openapi.Schema(
                    type=openapi.TYPE_STRING, description="Subject for an interview (Eg: Maths, Science)"),
            },
            required=["subject"]
        )
    )
    def delete(self, request, *args, **kwargs):
        admission_id = kwargs.get("admissionID")
        if not Admission.objects.filter(id=admission_id).exists():
            return Response(
                {"error": f"Admission ID {admission_id} not found"},
                status=status.HTTP_401_UNAUTHORIZED
            )
        try:
            # get interview_scores to delete a specific score when a subject is in payload
            interview_scores = InterviewScore.objects.filter(admission_id=admission_id)
            if not interview_scores.exists():
                return Response(
                    {"error": "No interview scores found for this admission"},
                    status=status.HTTP_404_NOT_FOUND
                )
            serializer = InterviewScoreDeleteSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            subject = serializer.validated_data.get("subject")

            if subject:
                scores_to_delete = interview_scores.filter(subject=subject)
                if scores_to_delete.exists():
                    scores_to_delete.delete()
                    return Response(
                        {"message": f"{subject} interview scores deleted successfully"},
                        status=status.HTTP_200_OK
                    )
                else:
                    return Response(
                        {"message": f"No {subject} interview scores found for this admission"},
                        status=status.HTTP_404_NOT_FOUND
                    ) 
            else:
                interview_scores.delete()
                return Response(
                        {"message": "All interview scores deleted successfully"},
                        status=status.HTTP_200_OK
                    )
        except Exception as e:
            return Response(
                {"error": f"An error occurred: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
