from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from bootstrap.models import Nationality
from bootstrap.serializers import NationalitySerializer


class NationalityViewSet(viewsets.ModelViewSet):
    queryset = Nationality.objects.all()
    serializer_class = NationalitySerializer
    """
    Nationality Endpoint

    Methods:
        Get(list), Post, Put(pk), Patch(pk), Delete(pk)
    """
    
    def list(self, request, *args, **kwargs):
        """Get all Nationalitys or get a specific Nationality"""        
        nations = self.get_queryset()
        serializer = self.get_serializer(nations, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @swagger_auto_schema(
        operation_description="Nationality Creation Docs",
        responses={
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=NationalitySerializer
    )
    def create(self, request):
        """Create a Nationality with the serializer data"""
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_create(serializer)
            return Response(serializer.data, status=status.HTTP_201_CREATED)


    @swagger_auto_schema(
        operation_description="Nationality Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=NationalitySerializer
    )
    def update(self, request, *args, **kwargs):
        """Update a Nationality(put) data"""
        nation_instance = self.get_object()
        serializer = self.get_serializer(nation_instance, data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @swagger_auto_schema(
        operation_description="Nationality Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=NationalitySerializer
    )
    def partial_update(self, request, *args, **kwargs):
        """Update a Nationality(patch) data"""
        nation_instance = self.get_object()
        serializer = self.get_serializer(nation_instance, data=request.data, partial=True)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

    def delete(self, request, *args, **kwargs):
        """Delete a Nationality"""
        nation_instance = self.get_object()
        self.perform_destroy(nation_instance)
        return Response(
            {"detail": f"Nation {nation_instance.country} has been deleted successfully"},
            status=status.HTTP_200_OK
        )