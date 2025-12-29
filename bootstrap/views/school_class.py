from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from bootstrap.models import SchoolClass
from bootstrap.serializers import SchoolClassSerializer


class SchoolClassViewSet(viewsets.ModelViewSet):
    queryset = SchoolClass.objects.all()
    serializer_class = SchoolClassSerializer
    """
    School Class Endpoint

    Methods:
        Get(list), Post, Put(pk), Patch(pk), Delete(pk)
    """
    
    def list(self, request, *args, **kwargs):
        """Get all school classes or get a specific school class"""        
        school_classes = self.get_queryset()
        serializer = self.get_serializer(school_classes, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @swagger_auto_schema(
        operation_description="School Class Creation Docs",
        responses={
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=SchoolClassSerializer
    )
    def create(self, request):
        """Create a remark with the serializer data"""
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_create(serializer)
            return Response(serializer.data, status=status.HTTP_201_CREATED)


    @swagger_auto_schema(
        operation_description="School Class Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=SchoolClassSerializer
    )
    def update(self, request, *args, **kwargs):
        """Update an admission related remark"""
        klass_instance = self.get_object()
        serializer = self.get_serializer(klass_instance, data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @swagger_auto_schema(
        operation_description="School Class Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=SchoolClassSerializer
    )
    def partial_update(self, request, *args, **kwargs):
        """Update an admission related remark"""
        klass_instance = self.get_object()
        serializer = self.get_serializer(klass_instance, data=request.data, partial=True)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

    def delete(self, request, *args, **kwargs):
        """Delete a school class"""
        klass_instance = self.get_object()
        self.perform_destroy(klass_instance)
        return Response(
            {"detail": "Class has been deleted successfully"},
            status=status.HTTP_200_OK
        )
