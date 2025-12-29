from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Admission, Remark, User
from enrollment.serializers import RemarkSerializer


class RemarkView(APIView):
    """
    Admission Remarks Endpoint

    Methods:
        Get(list), Get(admisionID), Post, Put(admissionID), Patch(admissionID), Delete(admissionID)
    """
    
    def get(self, request, *args, **kwargs):
        """Get all remarks or get admission related remarks"""
        admission_id = kwargs.get("admissionID")
        
        if admission_id is not None:
            remarks = Remark.objects.filter(admission_id=admission_id)
            if not remarks.exists():
                return Response(
                    {"detail": "Remarks information not found for this admission"},
                    status=status.HTTP_404_NOT_FOUND
                )
            
        else:
            remarks = Remark.objects.all()

        serializer = RemarkSerializer(remarks, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @swagger_auto_schema(
        operation_description="Remark Creation Docs",
        responses={
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RemarkSerializer
    )
    def post(self, request):
        """Create a remark with the serializer data"""
        serializer = RemarkSerializer(data=request.data)
        if serializer.is_valid():
            try:
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            except Admission.DoesNotExist:
                return Response(
                    {'detail': 'Admission not found'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            except User.DoesNotExist:
                pass
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @swagger_auto_schema(
        operation_description="Remark Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RemarkSerializer
    )
    def put(self, request, admissionID, *args, **kwargs):
        """Update an admission related remark"""
        remark_instance = get_object_or_404(Remark, admission_id=admissionID)
        serializer = RemarkSerializer(remark_instance, data=request.data)
        if serializer.is_valid(raise_exception=True):
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @swagger_auto_schema(
        operation_description="Remark Update (PATCH) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RemarkSerializer
    )
    def patch(self, request, admissionID, *args, **kwargs):
        """Partial update an admission related remark"""
        remark_instance = get_object_or_404(Remark, admission_id=admissionID)
        serializer = RemarkSerializer(remark_instance, data=request.data, partial=True)
        if serializer.is_valid(raise_exception=True):
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

    def delete(self, request, admissionID, *args, **kwargs):
        """Delete an admission related remark"""
        remark_instance = get_object_or_404(Remark, admission_id=admissionID)
        remark_instance.delete()
        return Response(
            {"detail": "Remarks has been deleted successfully"},
            status=status.HTTP_200_OK
        )
