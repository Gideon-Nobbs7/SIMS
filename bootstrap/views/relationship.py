from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from bootstrap.models import Relationship
from bootstrap.serializers import RelationshipSerializer


class RelationshipViewSet(viewsets.ModelViewSet):
    queryset = Relationship.objects.all()
    serializer_class = RelationshipSerializer
    """
    Relationship Endpoint

    Methods:
        Get(list), Post, Put(pk), Patch(pk), Delete(pk)
    """
    
    def list(self, request, *args, **kwargs):
        """Get all relationships or get a specific relationship"""        
        statuses = self.get_queryset()
        serializer = self.get_serializer(statuses, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @swagger_auto_schema(
        operation_description="Relationship Creation Docs",
        responses={
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RelationshipSerializer
    )
    def create(self, request):
        """Create a relationship with the serializer data"""
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_create(serializer)
            return Response(serializer.data, status=status.HTTP_201_CREATED)


    @swagger_auto_schema(
        operation_description="Relationship Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RelationshipSerializer
    )
    def update(self, request, *args, **kwargs):
        """Update a relationship(put) data"""
        relation_instance = self.get_object()
        serializer = self.get_serializer(relation_instance, data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @swagger_auto_schema(
        operation_description="Relationship Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RelationshipSerializer
    )
    def partial_update(self, request, *args, **kwargs):
        """Update a relationship(patch) data"""
        relation_instance = self.get_object()
        serializer = self.get_serializer(relation_instance, data=request.data, partial=True)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

    def delete(self, request, *args, **kwargs):
        """Delete a status"""
        relation_instance = self.get_object()
        self.perform_destroy(relation_instance)
        return Response(
            {"detail": "Relationship data has been deleted successfully"},
            status=status.HTTP_200_OK
        )
