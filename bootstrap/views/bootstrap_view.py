from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.forms.models import model_to_dict
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from bootstrap.models import BootstrapRule, BootstrapRuleTable
from bootstrap.serializers import (BOOTSTRAPTABLE_SERIALIZER_REGISTRY,
                                   BootstrapRuleSerializer,
                                   BootstrapRuleTableSerializer)


class BootstrapSetupView(viewsets.ModelViewSet):
    serializer_class = BootstrapRuleTableSerializer
    queryset = BootstrapRuleTable.objects.all()

    """
    Bootstrap endpoint to get the various tables for SchoolClass, KlassStatusTransition, 
    Nationality, SubjectModel, StatusModel
    """

    # @method_decorator(cache_page(60*10))
    def list(self, request, *args, **kwargs):
        response_data = {}

        rules = self.get_queryset()

        model_map = {
            model._meta.object_name: model
            for model in apps.get_models()
        }

        for rule in rules:
            if rule.block:
                continue

            table_name = rule.table_name
            alias = rule.alias

            model = model_map.get(table_name)

            if not model:
                response_data[alias] = {
                    "error": f"Model '{table_name}' not found in project"
                }
                continue

            queryset = model.objects.all()
            serialized = [model_to_dict(qs) for qs in queryset]

            response_data[alias] = serialized
        return Response(response_data, status=status.HTTP_200_OK)
    
    
    @swagger_auto_schema(
        operation_description="BootStrap Table Creation Docs." \
        "" \
        "Bootstrap for the frontend. It dynamically queries for tables in the BootstrapRuleTable",
        responses={
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=BootstrapRuleTableSerializer
    )
    def create(self, request):
        """Add a table to be bootstraped with the serializer data"""
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_create(serializer)
            return Response(serializer.data, status=status.HTTP_201_CREATED)


    @swagger_auto_schema(
        operation_description="BootStrap Table Update Docs." \
        "" \
        "Bootstrap for the frontend. It dynamically queries for tables in the BootstrapRuleTable",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=BootstrapRuleTableSerializer
    )
    def update(self, request, *args, **kwargs):
        """Update a table to be bootstraped with the serializer data only if the table exists"""
        table_instance = self.get_object()
        serializer = self.get_serializer(table_instance, data=request.data)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @swagger_auto_schema(
        operation_description="BootStrap Table Update Docs." \
        "" \
        "Bootstrap for the frontend. It dynamically queries for tables in the BootstrapRuleTable",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=BootstrapRuleTableSerializer
    )
    def partial_update(self, request, *args, **kwargs):
        """Update a table to be bootstraped with the serializer data only if the table exists"""
        table_instance = self.get_object()
        serializer = self.get_serializer(table_instance, data=request.data, partial=True)
        if serializer.is_valid(raise_exception=True):
            self.perform_update(serializer)
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

    def delete(self, request, *args, **kwargs):
        """Remove a table to be bootstraped with the serializer data only if the table exists"""
        table_instance = self.get_object()
        self.perform_destroy(table_instance)
        return Response(
            {"detail": f"Table {table_instance.table_name} has been removed successfully"},
            status=status.HTTP_200_OK
        )


class BootstrapRuleView(APIView):
    """
    Bootstrap rule endpoint to get the various rules for bootstrap setup
    """
    def get(self, request):
        rules = BootstrapRule.objects.all()
        serializer = BootstrapRuleSerializer(rules, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)