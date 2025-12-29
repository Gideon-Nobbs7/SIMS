from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.utils.decorators import method_decorator
from drf_yasg.utils import swagger_auto_schema
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Setting
# from rbac.decorators import require_role
from rbac.models import UserRole
from transportation.models import (FuelCoupon, FuelReconciliation, FuelRequest,
                                   FuelRequestApproval)
from transportation.serializers import (FuelCouponRedeemSerializer,
                                        FuelCouponSerializer,
                                        FuelCouponValidateSerializer,
                                        FuelReconciliationSerializer,
                                        FuelRequestApprovalSerializer,
                                        FuelRequestApproveItemSerializer,
                                        FuelRequestSerializer)
from transportation.throttle import RedeemRateThrottle


# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class FuelRequestViewSet(viewsets.ModelViewSet):
    queryset = FuelRequest.objects.all()
    serializer_class = FuelRequestSerializer

    # def get_queryset(self):
    #     user = self.request.user
    #     queryset = super().get_queryset()

    #     if hasattr(user, "fuel_request_driver"):
    #         return queryset.filter(
    #             driver=user
    #         )
    #     return queryset   

    def perform_create(self, serializer):
        serializer.save()


    @action(detail=False, methods=["get"])
    def my_requests(self, request):
        """Get driver's own fuel requests"""
        # if not hasattr(request.user, ):
        #     return Response(
        #         {"error": "Only drivers can access this endpoint"},
        #         status=status.HTTP_403_FORBIDDEN
        #     )
        
        requests = self.get_queryset().filter(
            driver=request.user
        )
        serializer = self.get_serializer(requests, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=False, methods=["get"])
    def pending_approval(self, request):
        """Get requests pending approval (for managers)"""

        # if not UserRole.objects.filter(role__name__in=["L1_Manager","L2_Manager"]).exists():
        #     return Response(
        #         {"error": "Only transport managers can access this"},
        #         status=status.HTTP_403_FORBIDDEN
        #     )
        
        pending = self.get_queryset().filter(
            status__in=['Pending Level 1', 'Pending Level 2', 'Pending Exceptional']
        )
        serializer = self.get_serializer(pending, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=True, methods=["post"])
    def submit_revision(self, request, pk=None):
        """FM-10: Submit revised request after rejection"""
        fuel_request = self.get_object()
        
        # check the current status and after revision, start from where it left
        if fuel_request.status != "Revision Required":
            return Response(
                {"error": "Request is not awaiting revision"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        request_approval = FuelRequestApproval.objects.get(
            fuel_request=fuel_request
        )
        old_level = request_approval.level
        
        serializer = self.get_serializer(
            fuel_request,
            data=request.data,
            partial=True
        )
        serializer.is_valid(raise_exception=True)
        
        with transaction.atomic():
            serializer.save()

            request_approval.level = old_level
            request_approval.action = "Pending"
            request_approval.comments = None
            request_approval.approved_at = None
            request_approval.save()
            
            fuel_request.status = f"Pending Level {old_level[-1]}" if old_level.startswith("L") else "Pending Exceptional"
            fuel_request.save()

            return Response(serializer.data, status=status.HTTP_201_CREATED)
    

    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get fuel request statistics"""
        queryset = self.get_queryset()
        
        stats = {
            "total_requests": queryset.count(),
            "pending": queryset.filter(
                status__in=['Pending Level 1', 'Pending Level 2']
            ).count(),
            "approved": queryset.filter(status='Approved').count(),
            "rejected": queryset.filter(status='Rejected').count(),
            "fulfilled": queryset.filter(status='Fulfilled').count(),
            "total_litres_requested": queryset.aggregate(
                total=Sum('request_litres')
            )['total'] or 0,
        }
        
        return Response(stats)


# @method_decorator(require_role("Admin"), name="dispatch")
class FuelRequestApprovalViewSet(viewsets.ModelViewSet):
    queryset = FuelRequestApproval.objects.all()
    serializer_class = FuelRequestApprovalSerializer

    def get_serializer_class(self):
        if self.action == "bulk":
            return FuelRequestApproveItemSerializer
        elif self.action in ["pending_L1_approval", "pending_L2_approval"]:
            return FuelRequestSerializer
        return self.serializer_class


    @action(detail=False, methods=['post'])
    def bulk(self, request):
        """
        FM-02: Fuel Request Approval (L1, L2). Can bulk approve
        Accepts: status and system checks the current level
                 and automatically sets the status 
        """                
        data = request.data
        if isinstance(data, dict):
            data = [data]

        if isinstance(data, list) and all(isinstance(x, str) for x in data):
            return Response(
                {"error": "Invalid payload. Expected list of objects, got list of strings."},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = FuelRequestApproveItemSerializer(
            data=data,
            many=True
        )
        serializer.is_valid(raise_exception=True)

        approvals = serializer.validated_data
        approved = []

        budget_ceiling = Setting.objects.filter(
        property="fuel_litres_budget_ceiling"
        ).first()
        
        if not budget_ceiling or not budget_ceiling.value:
            return Response(
                {"error": "Fuel request budget ceiling value does not exist"},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            for item in approvals:
                fuel_request = item["fuel_request"]
                print("Request id:", fuel_request)
                action = item["action"]
                comments = item.get("comments")

                exceptional = 1 if fuel_request.request_litres >= Decimal(budget_ceiling.value) else 0
                
                defaults = {
                    "action": action,
                    "comments": comments,
                    "approver": request.user,
                    "exceptional": exceptional
                }

                approval, created = FuelRequestApproval.objects.get_or_create(
                    fuel_request=fuel_request,
                    defaults=defaults
                )
                
                if not created:
                    approval.action = action
                    approval.comments = comments
                    approval.approver = request.user
                    approval.save()

                approved.append(approval)
        
        response_serializer = FuelRequestApprovalSerializer(approved, many=True)
        return Response(response_serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=False, methods=['get'])
    def pending_L1_approval(self, request):
        """Get requests pending current user's approval"""
        user = request.user

        pending_requests = FuelRequest.objects.filter(status="Pending Level 1")
        serializer = FuelRequestSerializer(pending_requests, many=True)
        
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=False, methods=['get'])
    def pending_L2_approval(self, request):
        """Get requests pending current user's approval"""
        user = request.user

        pending_requests = FuelRequest.objects.filter(status="Pending Level 2")
        serializer = FuelRequestSerializer(pending_requests, many=True)
        
        return Response(serializer.data, status=status.HTTP_200_OK)
    

# @method_decorator(require_role("Admin"), name="dispatch")
class FuelCouponViewSet(viewsets.ModelViewSet):
    queryset = FuelCoupon.objects.all()
    serializer_class = FuelCouponSerializer
    permission_classes = [permissions.AllowAny] 
    authentication_classes = []

    def get_serializer_class(self):
        if self.action == "redeem":
            return FuelCouponRedeemSerializer
        # elif self.action == "validate":
        #     return FuelCouponValidateSerializer
        return self.serializer_class 

    
    # def get_permissions(self):
    #     if self.action in ["redeem", "validate"]:
    #         permission_classes = [permissions.AllowAny]
    #     else:
    #         permission_classes = [permissions.IsAuthenticated]
    #     return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        """FM-06: Generate fuel coupon"""
        serializer.save()
    

    @action(detail=False, methods=['post'])
    def validate(self, request):
        """FM-07: Validate coupon"""
        coupon_serializer = FuelCouponValidateSerializer(data=request.data)
        coupon_serializer.is_valid(raise_exception=True)
        coupon_code = coupon_serializer.validated_data["coupon_code"]
        
        if not coupon_code:
            return Response(
                {"error": "Coupon code is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            coupon = FuelCoupon.objects.get(coupon_code=coupon_code)
            is_valid = coupon.is_valid()
            
            serializer = self.get_serializer(coupon)
            return Response({
                "valid": is_valid,
                "coupon": serializer.data,
                "message": "Coupon is valid" if is_valid else f"Coupon is {coupon.status}"
            }, status=status.HTTP_200_OK)
        except FuelCoupon.DoesNotExist:
            return Response(
                {"valid": False, "error": "Invalid coupon code"},
                status=status.HTTP_404_NOT_FOUND
            )
    
    # @action(detail=False, methods=["post"], permission_classes=[permissions.AllowAny])
    # def redeem(self, request):
    #     serializer = FuelCouponRedeemSerializer(
    #         data=request.data,
    #         context={"request": request}
    #     )
    #     serializer.is_valid(raise_exception=True)
    #     coupon = serializer.save()

    #     return Response({
    #         "message": "Fuel Coupon redeemed successfully",
    #         "coupon": FuelCouponSerializer(coupon).data
    #     }, status=status.HTTP_200_OK)
        
    
    @action(detail=False, methods=['get'])
    def active(self, request):
        """Get active coupons"""
        active_coupons = self.get_queryset().filter(
            status='Active',
            expiry_date__gte=timezone.now().date()
        )
        serializer = self.get_serializer(active_coupons, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=False, methods=['get'])
    def expired(self, request):
        """Get expired coupons"""
        expired_coupons = self.get_queryset().filter(
            Q(status='Expired') | Q(expiry_date__lt=timezone.now().date())
        )
        serializer = self.get_serializer(expired_coupons, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=False, methods=['get'])
    def expiring_soon(self, request):
        """Get coupons expiring within 48 hours"""
        expiring_days = Setting.objects.get(property="couponExpiryDays").value
        tomorrow = timezone.now().date() + timedelta(days=expiring_days)
        expiring = self.get_queryset().filter(
            status='Active',
            expiry_date__lte=tomorrow,
            expiry_date__gte=timezone.now().date()
        )
        serializer = self.get_serializer(expiring, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class FuelCouponRedeemView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @swagger_auto_schema(
        operation_description="Redeem Fuel Coupon",
        responses={
            200: "Success",
            400: "Bad Request",
        },
        request_body=FuelCouponRedeemSerializer
    )
    def post(self, request):
        with transaction.atomic():
            serializer = FuelCouponRedeemSerializer(
                data=request.data,
                context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            coupon = serializer.save()

            return Response({
                "message": "Fuel Coupon redeemed successfully",
                "coupon": FuelCouponSerializer(coupon).data
            }, status=status.HTTP_200_OK)
    

class FuelReconciliationViewSet(viewsets.ModelViewSet):
    queryset = FuelReconciliation.objects.all()
    serializer_class = FuelReconciliationSerializer

    @action(detail=False, methods=["get"])
    def pending(self, request):
        """Used coupons pending reconciliation"""
        used_coupons = FuelCoupon.objects.filter(
            status="Used",
            fuelissue_coupon__isnull=False,
            fuelissue_coupon__reconciliation__isnull=True
        ).distinct()

        serializer = FuelCouponSerializer(used_coupons, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


    @action(detail=False, methods=["post"])
    def submit(self, request):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
