"""
BOT Portal Views

Parent/Student portal views for:
- Viewing clearance assignments
- Making item selections
- Checking payment status
- Initiating payments
"""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from bot.models import (BotBrand, BotClearanceAssignment,
                        BotClearanceSelection, BotItem, BotSizeVariant)
from bot.serializers import (BotClearanceAssignmentDetailSerializer,
                             BotClearanceSelectionCreateSerializer,
                             BotClearanceSelectionSerializer)
from enrollment.models import Student


class BotPortalClearanceView(APIView):
    """
    View clearance assignment details for a student

    Parents/Guardians can view their child's BOT clearance assignment,
    including required items, selections, and payment status.
    """

    @swagger_auto_schema(
        operation_description="Get BOT clearance assignment for a student by SPC or BOTPC",
        manual_parameters=[
            openapi.Parameter(
                'spc',
                openapi.IN_QUERY,
                description="Student Payment Code",
                type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                'botpc',
                openapi.IN_QUERY,
                description="BOT Payment Code",
                type=openapi.TYPE_STRING
            ),
        ],
        responses={
            200: BotClearanceAssignmentDetailSerializer,
            404: "Clearance assignment not found",
            400: "Bad Request"
        }
    )
    def get(self, request):
        """Get clearance assignment by SPC or BOTPC"""
        spc = request.query_params.get('spc')
        botpc = request.query_params.get('botpc')

        if not spc and not botpc:
            return Response(
                {'error': 'Either spc or botpc parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            if botpc:
                assignment = BotClearanceAssignment.objects.select_related(
                    'student', 'requirement_template', 'term', 'assigned_by'
                ).prefetch_related('selections').get(botpc=botpc)
            else:
                student = Student.objects.get(spc=spc)
                # Get the most recent active assignment
                assignment = BotClearanceAssignment.objects.select_related(
                    'student', 'requirement_template', 'term', 'assigned_by'
                ).prefetch_related('selections').filter(
                    student=student
                ).exclude(status='Cancelled').order_by('-created_at').first()

                if not assignment:
                    return Response(
                        {'error': 'No active clearance assignment found for this student'},
                        status=status.HTTP_404_NOT_FOUND
                    )

        except Student.DoesNotExist:
            return Response(
                {'error': 'Student not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except BotClearanceAssignment.DoesNotExist:
            return Response(
                {'error': 'Clearance assignment not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = BotClearanceAssignmentDetailSerializer(assignment)
        return Response(serializer.data, status=status.HTTP_200_OK)


class BotPortalSelectionView(APIView):
    """
    Make item selections for BOT clearance

    Parents/Guardians can select items, brands, and sizes for their child's
    BOT clearance requirements.
    """

    @swagger_auto_schema(
        operation_description="Submit item selections for a clearance assignment",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['botpc', 'selections'],
            properties={
                'botpc': openapi.Schema(type=openapi.TYPE_STRING, description='BOT Payment Code'),
                'selections': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'bot_item': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'bot_brand': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'size_variant': openapi.Schema(type=openapi.TYPE_INTEGER, nullable=True),
                            'quantity': openapi.Schema(type=openapi.TYPE_INTEGER, default=1),
                        }
                    )
                ),
            }
        ),
        responses={
            200: openapi.Response(
                description="Selections saved",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'assignment': openapi.Schema(type=openapi.TYPE_OBJECT),
                        'selections': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    }
                )
            ),
            400: "Bad Request",
            404: "Not Found"
        }
    )
    def post(self, request):
        """Submit item selections"""
        botpc = request.data.get('botpc')
        selections_data = request.data.get('selections', [])

        if not botpc:
            return Response(
                {'error': 'botpc is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not selections_data:
            return Response(
                {'error': 'At least one selection is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            assignment = BotClearanceAssignment.objects.select_related(
                'student', 'requirement_template'
            ).get(botpc=botpc)
        except BotClearanceAssignment.DoesNotExist:
            return Response(
                {'error': 'Clearance assignment not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Check if assignment is in valid state for selection
        if assignment.status not in ['Pending Selection', 'Items Selected']:
            return Response(
                {'error': f'Cannot modify selections. Current status: {assignment.status}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        created_selections = []
        total_amount = Decimal('0.00')

        with transaction.atomic():
            # Clear existing selections if resubmitting
            assignment.selections.all().delete()

            # Create new selections
            for selection_data in selections_data:
                bot_item_id = selection_data.get('bot_item')
                bot_brand_id = selection_data.get('bot_brand')
                size_variant_id = selection_data.get('size_variant')
                quantity = selection_data.get('quantity', 1)

                # Validate item, brand, and size
                try:
                    bot_item = BotItem.objects.get(id=bot_item_id, is_active=1)
                    bot_brand = BotBrand.objects.get(id=bot_brand_id, is_active=1, is_available=True)

                    if size_variant_id:
                        size_variant = BotSizeVariant.objects.get(id=size_variant_id, is_active=1)
                    else:
                        size_variant = None

                except BotItem.DoesNotExist:
                    return Response(
                        {'error': f'Item {bot_item_id} not found or inactive'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                except BotBrand.DoesNotExist:
                    return Response(
                        {'error': f'Brand {bot_brand_id} not found or unavailable'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                except BotSizeVariant.DoesNotExist:
                    return Response(
                        {'error': f'Size variant {size_variant_id} not found'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Validate brand belongs to item
                if bot_brand.bot_item != bot_item:
                    return Response(
                        {'error': f'Brand {bot_brand.name} does not belong to item {bot_item.name}'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Validate size belongs to item if provided
                if size_variant and size_variant.bot_item != bot_item:
                    return Response(
                        {'error': f'Size {size_variant.size_name} does not belong to item {bot_item.name}'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Create selection
                selection = BotClearanceSelection.objects.create(
                    clearance_assignment=assignment,
                    bot_item=bot_item,
                    bot_brand=bot_brand,
                    size_variant=size_variant,
                    quantity=quantity,
                    unit_price=bot_brand.price,
                    status='Selected'
                )
                created_selections.append(selection)
                total_amount += selection.total_price

            # Update assignment totals and status
            assignment.total_amount = total_amount
            assignment.status = 'Items Selected' if total_amount > 0 else 'Pending Selection'
            assignment.save()

        # Prepare response
        selections_serializer = BotClearanceSelectionSerializer(created_selections, many=True)
        assignment_serializer = BotClearanceAssignmentDetailSerializer(assignment)

        return Response({
            'message': 'Selections saved successfully',
            'assignment': assignment_serializer.data,
            'selections': selections_serializer.data
        }, status=status.HTTP_200_OK)

    @swagger_auto_schema(
        operation_description="Confirm selections and mark ready for payment",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['botpc'],
            properties={
                'botpc': openapi.Schema(type=openapi.TYPE_STRING, description='BOT Payment Code'),
            }
        ),
        responses={
            200: openapi.Response(
                description="Selections confirmed",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'assignment': openapi.Schema(type=openapi.TYPE_OBJECT),
                        'payment_url': openapi.Schema(type=openapi.TYPE_STRING, description='PesaPal payment URL'),
                    }
                )
            ),
            400: "Bad Request",
            404: "Not Found"
        }
    )
    def put(self, request):
        """Confirm selections and initiate payment"""
        from finance.utils import PesapalError, pesapal_api

        botpc = request.data.get('botpc')

        if not botpc:
            return Response(
                {'error': 'botpc is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            assignment = BotClearanceAssignment.objects.select_related('student').get(botpc=botpc)
        except BotClearanceAssignment.DoesNotExist:
            return Response(
                {'error': 'Clearance assignment not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Validate assignment has selections
        if assignment.selections.count() == 0:
            return Response(
                {'error': 'No items selected. Please make selections first.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate assignment is in correct state
        if assignment.status not in ['Items Selected', 'Pending Payment']:
            return Response(
                {'error': f'Cannot confirm selections. Current status: {assignment.status}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            # Update selections to confirmed
            assignment.selections.update(status='Confirmed')

            # Update assignment status
            if assignment.balance > 0:
                assignment.status = 'Pending Payment'
                assignment.save()

                # Generate PesaPal payment request
                try:
                    # Get parent/guardian info from admission (if available)
                    try:
                        guardian = assignment.student.admission_id.parent
                        email_address = guardian.email
                        phone_number = guardian.phone_primary
                        # Split full_name into first and last
                        name_parts = guardian.full_name.split(maxsplit=1)
                        first_name = name_parts[0] if name_parts else 'Parent'
                        last_name = name_parts[1] if len(name_parts) > 1 else ''
                        description = f'BOT Clearance Payment - {guardian.full_name}'
                    except Exception:
                        # Fallback to student info if guardian not available
                        email_address = assignment.student.admission_id.user.email if assignment.student.admission_id else 'parent@school.com'
                        phone_number = assignment.student.admission_id.user.username if assignment.student.admission_id else '0700000000'
                        first_name = assignment.student.first_name
                        last_name = assignment.student.last_name
                        description = f'BOT Clearance Payment - {assignment.student.get_full_name()}'

                    # Submit order to PesaPal (uses payment_code as first param, not merchant_reference)
                    response_data = pesapal_api.submit_order(
                        payment_code=assignment.botpc,
                        amount=Decimal(str(assignment.balance)),
                        description=description,
                        billing_address={
                            'email_address': email_address,
                            'phone_number': phone_number,
                            'first_name': first_name,
                            'last_name': last_name,
                        }
                    )

                    payment_url = response_data.get('redirect_url')

                    return Response({
                        'message': 'Selections confirmed. Please proceed to payment.',
                        'assignment': BotClearanceAssignmentDetailSerializer(assignment).data,
                        'payment_url': payment_url
                    }, status=status.HTTP_200_OK)

                except PesapalError as e:
                    return Response(
                        {'error': f'Failed to initiate payment: {str(e)}'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                # No payment needed (shouldn't happen, but handle gracefully)
                assignment.status = 'Paid'
                assignment.save()

                return Response({
                    'message': 'Selections confirmed.',
                    'assignment': BotClearanceAssignmentDetailSerializer(assignment).data,
                }, status=status.HTTP_200_OK)
