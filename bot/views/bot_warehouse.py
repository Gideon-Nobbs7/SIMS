"""
BOT Warehouse Views

Warehouse management views for:
- Pickup list generation
- Item preparation
- Distribution tracking
- Collection verification
"""

from django.db import transaction
from django.utils import timezone
from django_filters import rest_framework as filters
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from bot.models import BotClearanceAssignment, BotDistribution, BotPickupList
from bot.serializers import (BotDistributionCreateSerializer,
                             BotDistributionSerializer,
                             BotPickupListCreateSerializer,
                             BotPickupListDetailSerializer,
                             BotPickupListListSerializer)


class BotPickupListFilter(filters.FilterSet):
    """Filter for BOT Pickup Lists"""
    clearance_assignment = filters.NumberFilter(field_name='clearance_assignment')
    botpc = filters.CharFilter(field_name='clearance_assignment__botpc')
    status = filters.CharFilter(field_name='status')
    generated_date_from = filters.DateTimeFilter(field_name='generated_at', lookup_expr='gte')
    generated_date_to = filters.DateTimeFilter(field_name='generated_at', lookup_expr='lte')

    class Meta:
        model = BotPickupList
        fields = ['clearance_assignment', 'botpc', 'status', 'generated_date_from', 'generated_date_to']


class BotPickupListViewSet(viewsets.ModelViewSet):
    """ViewSet for managing BOT Pickup Lists"""
    queryset = BotPickupList.objects.select_related(
        'clearance_assignment__student',
        'generated_by',
        'prepared_by'
    ).all()
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = BotPickupListFilter

    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action == 'list':
            return BotPickupListListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return BotPickupListCreateSerializer
        return BotPickupListDetailSerializer

    @swagger_auto_schema(
        operation_description="List all pickup lists with filtering",
        responses={200: BotPickupListListSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Get pickup list details (includes distributions)",
        responses={200: BotPickupListDetailSerializer, 404: "Not Found"}
    )
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Create a new pickup list",
        request_body=BotPickupListCreateSerializer,
        responses={201: BotPickupListDetailSerializer, 400: "Bad Request"}
    )
    def create(self, request, *args, **kwargs):
        """Create pickup list and auto-generate distribution items"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        clearance_assignment_id = serializer.validated_data['clearance_assignment'].id

        # Verify clearance assignment is in correct state
        try:
            assignment = BotClearanceAssignment.objects.select_related('student').get(id=clearance_assignment_id)
        except BotClearanceAssignment.DoesNotExist:
            return Response(
                {'error': 'Clearance assignment not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        if assignment.status not in ['Paid', 'Ready for Pickup']:
            return Response(
                {'error': f'Cannot create pickup list. Assignment status must be Paid or Ready for Pickup. Current: {assignment.status}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            # Create pickup list
            pickup_list = serializer.save()

            # Auto-generate distribution items from clearance selections
            selections = assignment.selections.filter(status__in=['Paid', 'Confirmed'])

            for selection in selections:
                BotDistribution.objects.create(
                    pickup_list=pickup_list,
                    clearance_selection=selection,
                    quantity_prepared=selection.quantity,
                    status='Pending'
                )

            # Update assignment status
            assignment.status = 'Ready for Pickup'
            assignment.save()

            # Update selection status
            selections.update(status='Paid')

        return Response(
            BotPickupListDetailSerializer(pickup_list).data,
            status=status.HTTP_201_CREATED
        )

    @swagger_auto_schema(
        operation_description="Mark pickup list as prepared",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'notes': openapi.Schema(type=openapi.TYPE_STRING),
            }
        ),
        responses={
            200: BotPickupListDetailSerializer,
            404: "Not Found",
            400: "Bad Request"
        }
    )
    @action(detail=True, methods=['post'])
    def mark_prepared(self, request, pk=None):
        """Mark pickup list as prepared (warehouse finished packing)"""
        pickup_list = self.get_object()

        if pickup_list.status not in ['Pending', 'In Preparation']:
            return Response(
                {'error': f'Cannot mark as prepared. Current status: {pickup_list.status}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            # Update pickup list
            pickup_list.status = 'Ready'
            pickup_list.prepared_by = request.user
            pickup_list.prepared_at = timezone.now()
            pickup_list.notes = request.data.get('notes', pickup_list.notes)
            pickup_list.save()

            # Update all distributions to prepared
            pickup_list.distributions.filter(status='Pending').update(status='Prepared')

            # Update clearance assignment
            assignment = pickup_list.clearance_assignment
            assignment.status = 'Ready for Pickup'
            assignment.save()

        return Response(
            BotPickupListDetailSerializer(pickup_list).data,
            status=status.HTTP_200_OK
        )

    @swagger_auto_schema(
        operation_description="Notify parent that items are ready for pickup",
        responses={
            200: openapi.Response(
                description="Parent notified",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                    }
                )
            ),
            404: "Not Found",
            400: "Bad Request"
        }
    )
    @action(detail=True, methods=['post'])
    def notify_parent(self, request, pk=None):
        """Send notification to parent that items are ready for pickup"""
        pickup_list = self.get_object()

        if pickup_list.status != 'Ready':
            return Response(
                {'error': 'Can only notify parent when pickup list is Ready'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # TODO: Implement actual notification (email/SMS)
        # For now, just mark as notified
        pickup_list.parent_notified_at = timezone.now()
        pickup_list.save()

        return Response({
            'message': 'Parent notified successfully (notification system pending implementation)'
        }, status=status.HTTP_200_OK)


class BotDistributionFilter(filters.FilterSet):
    """Filter for BOT Distributions"""
    pickup_list = filters.NumberFilter(field_name='pickup_list')
    status = filters.CharFilter(field_name='status')
    discrepancy = filters.BooleanFilter(field_name='discrepancy')
    verified = filters.BooleanFilter(field_name='verified')

    class Meta:
        model = BotDistribution
        fields = ['pickup_list', 'status', 'discrepancy', 'verified']


class BotDistributionViewSet(viewsets.ModelViewSet):
    """ViewSet for managing BOT Distributions"""
    queryset = BotDistribution.objects.select_related(
        'pickup_list',
        'clearance_selection__bot_item',
        'clearance_selection__bot_brand',
        'clearance_selection__size_variant',
        'collected_by_user',
        'verified_by'
    ).all()
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = BotDistributionFilter

    def get_serializer_class(self):
        """Return appropriate serializer based on action"""
        if self.action in ['create', 'update', 'partial_update']:
            return BotDistributionCreateSerializer
        return BotDistributionSerializer

    @swagger_auto_schema(
        operation_description="List all distributions with filtering",
        responses={200: BotDistributionSerializer(many=True)}
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @swagger_auto_schema(
        operation_description="Mark item as collected",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['quantity_collected', 'collected_by'],
            properties={
                'quantity_collected': openapi.Schema(type=openapi.TYPE_INTEGER),
                'collected_by': openapi.Schema(type=openapi.TYPE_STRING, description='Name of person collecting'),
                'notes': openapi.Schema(type=openapi.TYPE_STRING),
            }
        ),
        responses={
            200: BotDistributionSerializer,
            404: "Not Found",
            400: "Bad Request"
        }
    )
    @action(detail=True, methods=['post'])
    def mark_collected(self, request, pk=None):
        """Mark distribution item as collected"""
        distribution = self.get_object()

        quantity_collected = request.data.get('quantity_collected')
        collected_by = request.data.get('collected_by')
        notes = request.data.get('notes', '')

        if quantity_collected is None:
            return Response(
                {'error': 'quantity_collected is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not collected_by:
            return Response(
                {'error': 'collected_by (collector name) is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            quantity_collected = int(quantity_collected)
        except (ValueError, TypeError):
            return Response(
                {'error': 'quantity_collected must be an integer'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if quantity_collected > distribution.quantity_prepared:
            return Response(
                {'error': f'Cannot collect more than prepared ({distribution.quantity_prepared})'},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            # Update distribution
            # Add to existing quantity for subsequent collections
            previous_collected = distribution.quantity_collected or 0
            total_collected = previous_collected + quantity_collected

            # Ensure we don't exceed prepared quantity
            if total_collected > distribution.quantity_prepared:
                return Response(
                    {'error': f'Total collected ({total_collected}) would exceed prepared quantity ({distribution.quantity_prepared})'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            distribution.quantity_collected = total_collected
            distribution.collected_by = collected_by
            distribution.collected_by_user = request.user
            distribution.collection_date = timezone.now()
            distribution.notes = notes

            # Set status based on total collected vs prepared
            if total_collected == distribution.quantity_prepared:
                distribution.status = 'Collected'
                distribution.clearance_selection.status = 'Collected'
            else:
                # Partial collection
                distribution.status = 'Partially Collected'
                distribution.clearance_selection.status = 'Partially Collected'

            distribution.save()
            distribution.clearance_selection.save()

            # Check overall collection status for pickup list
            pickup_list = distribution.pickup_list
            all_distributions = pickup_list.distributions.all()
            total_count = all_distributions.count()

            # Count fully collected items (exact quantity match)
            fully_collected_statuses = ['Collected', 'Verified', 'Discrepancy']
            fully_collected_count = all_distributions.filter(status__in=fully_collected_statuses).count()

            # Count any collected items (including partial)
            any_collected_statuses = ['Collected', 'Partially Collected', 'Verified', 'Discrepancy']
            any_collected_count = all_distributions.filter(status__in=any_collected_statuses).count()

            assignment = pickup_list.clearance_assignment

            if fully_collected_count == total_count:
                # All items fully collected with exact quantities
                pickup_list.status = 'Completed'
                pickup_list.save()

                # Update clearance assignment to "Fully Collected" not "Cleared"
                assignment.status = 'Fully Collected'
                assignment.save()
            elif any_collected_count > 0:
                # Some items collected (either partially or fully)
                pickup_list.status = 'Partially Collected'
                pickup_list.save()

                assignment.status = 'Partially Collected'
                assignment.save()

        return Response(
            BotDistributionSerializer(distribution).data,
            status=status.HTTP_200_OK
        )

    @swagger_auto_schema(
        operation_description="Verify collected item",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'discrepancy': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=False),
                'discrepancy_notes': openapi.Schema(type=openapi.TYPE_STRING),
            }
        ),
        responses={
            200: BotDistributionSerializer,
            404: "Not Found",
            400: "Bad Request"
        }
    )
    @action(detail=True, methods=['post'])
    def verify(self, request, pk=None):
        """Verify collected item (quality/quantity check)"""
        distribution = self.get_object()

        if distribution.status != 'Collected':
            return Response(
                {'error': 'Can only verify collected items'},
                status=status.HTTP_400_BAD_REQUEST
            )

        discrepancy = request.data.get('discrepancy', False)
        discrepancy_notes = request.data.get('discrepancy_notes', '')

        with transaction.atomic():
            distribution.verified = True
            distribution.verified_by = request.user
            distribution.verified_at = timezone.now()
            distribution.discrepancy = discrepancy
            distribution.discrepancy_notes = discrepancy_notes
            distribution.status = 'Discrepancy' if discrepancy else 'Verified'
            distribution.save()
            
            # Check if all items are now verified
            pickup_list = distribution.pickup_list
            all_distributions = pickup_list.distributions.all()
            total_count = all_distributions.count()
            
            # Count verified items (both Verified and Discrepancy count as verified)
            verified_count = all_distributions.filter(status__in=['Verified', 'Discrepancy']).count()
            
            if verified_count == total_count:
                # All items verified - mark assignment as Cleared
                assignment = pickup_list.clearance_assignment
                assignment.status = 'Cleared'
                assignment.save()

        return Response(
            BotDistributionSerializer(distribution).data,
            status=status.HTTP_200_OK
        )
