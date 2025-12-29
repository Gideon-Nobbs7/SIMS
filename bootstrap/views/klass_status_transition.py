from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from bootstrap.models import KlassStatusTransition, NormalStatusTransition
from bootstrap.serializers import (KlassStatusTransitionSerializer,
                                   NormalStatusTransitionSerializer)


class KlassStatusTransitionViewSet(viewsets.ModelViewSet):
    queryset = KlassStatusTransition.objects.filter(klass__isnull=False)
    serializer_class = KlassStatusTransitionSerializer
    """
    Class Status Transition Endpoint

    Methods:
        Get(list), Post, Put(pk), Patch(pk), Delete(pk)
    """
    
    def list(self, request, *args, **kwargs):
        """Get all class status transitions or get a specific class status transition"""        
        status_transition = self.get_queryset()
        serializer = self.get_serializer(status_transition, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @swagger_auto_schema(
        operation_description="Class Status Transition Creation Docs",
        responses={
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=KlassStatusTransitionSerializer
    )
    def create(self, request):
        """Create a class status transition with the serializer data"""
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_create(serializer)
            return Response(serializer.data, status=status.HTTP_201_CREATED)


    @swagger_auto_schema(
        operation_description="Class Status Transition Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=KlassStatusTransitionSerializer
    )
    def update(self, request, *args, **kwargs):
        """Update a class status transition(put) data"""
        status_transition_instance = self.get_object()
        serializer = self.get_serializer(status_transition_instance, data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @swagger_auto_schema(
        operation_description="Class Status Transition Update (PUT) Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=KlassStatusTransitionSerializer
    )
    def partial_update(self, request, *args, **kwargs):
        """Update a class status transition(patch) data"""
        status_transition_instance = self.get_object()
        serializer = self.get_serializer(status_transition_instance, data=request.data, partial=True)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

    def delete(self, request, *args, **kwargs):
        """Delete a class status transition"""
        subject_instance = self.get_object()
        self.perform_destroy(subject_instance)
        return Response(
            {"detail": "Class status transition has been deleted successfully"},
            status=status.HTTP_200_OK
        )
    

class NullableKlassStatusView(APIView):
    def get(self, request):
        nullable_klass = NormalStatusTransition.objects.all()
        serializer = NormalStatusTransitionSerializer(nullable_klass, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
