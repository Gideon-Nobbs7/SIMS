from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from bootstrap.models import StatusModel
from bootstrap.serializers import StatusSerializer


class StatusViewSet(viewsets.ModelViewSet):
    queryset = StatusModel.objects.all()
    serializer_class = StatusSerializer
    """
    Status Endpoint

    Methods:
        Get(list), Post, Put(pk), Patch(pk), Delete(pk)
    """
    
    def list(self, request, *args, **kwargs):
        """Get all subjects or get a specific subject"""        
        statuses = self.get_queryset()
        serializer = self.get_serializer(statuses, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @swagger_auto_schema(
        operation_description="Status Creation Docs",
        responses={
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=StatusSerializer
    )
    def create(self, request):
        """Create a status with the serializer data"""
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_create(serializer)
            return Response(serializer.data, status=status.HTTP_201_CREATED)


    @swagger_auto_schema(
        operation_description="Subject Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=StatusSerializer
    )
    def update(self, request, *args, **kwargs):
        """Update a status(put) data"""
        status_instance = self.get_object()
        serializer = self.get_serializer(status_instance, data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @swagger_auto_schema(
        operation_description="Subject Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=StatusSerializer
    )
    def partial_update(self, request, *args, **kwargs):
        """Update a status(patch) data"""
        status_instance = self.get_object()
        serializer = self.get_serializer(status_instance, data=request.data, partial=True)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

    def delete(self, request, *args, **kwargs):
        """Delete a status"""
        status_instance = self.get_object()
        self.perform_destroy(status_instance)
        return Response(
            {"detail": "Subject has been deleted successfully"},
            status=status.HTTP_200_OK
        )
