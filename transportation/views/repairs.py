from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Prefetch, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import (FileUploadParser, FormParser,
                                    MultiPartParser)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from rbac.decorators import require_role
from rbac.models import UserRole
from transportation.models import (MaintenanceApproval, MaintenanceInvoice,
                                   MaintenanceJobCard, MaintenanceRequest,
                                   MaintenanceVerification)
from transportation.serializers import (MaintenanceApprovalItemSerializer,
                                        MaintenanceApprovalSerializer,
                                        MaintenanceInvoiceReturnSerializer,
                                        MaintenanceInvoiceSerializer,
                                        MaintenanceJobCardSerializer,
                                        MaintenanceRequestSerializer,
                                        MaintenanceVerificationSerializer,
                                        MultipleInvoiceUploadSerializer)


# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class MaintenanceRequestViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceRequest.objects.all()
    serializer_class = MaintenanceRequestSerializer

    # def get_queryset(self):
    #     user = self.request.user
    #     queryset = super().get_queryset()

    #     if hasattr(user, "reported_maintenance_user"):
    #         return queryset.filter(
    #             driver=user
    #         )
    #     return queryset   

    def perform_create(self, serializer):
        serializer.save()

    @action(detail=False, methods=["get"])
    def my_requests(self, request):
        """Get driver's own maintenance requests"""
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
        """Get requests pending approval"""

        # if not UserRole.objects.filter(role__name__in=["L1_Manager","L2_Manager"]).exists():
        #     return Response(
        #         {"error": "Only transport managers can access this"},
        #         status=status.HTTP_403_FORBIDDEN
        #     )
        
        pending = self.get_queryset().filter(
            driver=request.user, status="Pending Approval"
        )
        serializer = self.get_serializer(pending, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    # @action(detail=False, methods=["post"])
    # def submit_revision(self, request):
    #     """FM-10: Submit revised request after rejection"""
    #     maintenance_request = self.get_object()
        
    #     if maintenance_request.status != "Revision Required":
    #         return Response(
    #             {"error": "Request is not awaiting revision"},
    #             status=status.HTTP_400_BAD_REQUEST
    #         )
        
    #     serializer = self.get_serializer(
    #         maintenance_request,
    #         data=request.data,
    #         partial=True
    #     )
    #     serializer.is_valid(raise_exception=True)
    #     serializer.save()
        
    #     return Response(serializer.data, status=status.HTTP_201_CREATED)
    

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
class MaintenanceApprovalViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceApproval.objects.all()
    serializer_class = MaintenanceApprovalSerializer

    def get_serializer_class(self):
        if self.action == "bulk":
            return MaintenanceApprovalItemSerializer
        elif self.action == "pending_approval":
            return MaintenanceApprovalSerializer
        return self.serializer_class

    def perform_create(self, serializer):
        serializer.save()   
    
    @action(detail=False, methods=['get'])
    def pending_approval(self, request):
        """Get requests pending approval"""
        user = request.user

        pending_requests = MaintenanceRequest.objects.filter(status="Pending Approval")
        serializer = MaintenanceRequestSerializer(pending_requests, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=False, methods=["post"])
    def bulk(self, request):
        """
        FM-02: Maintenance Request Bulk Approval. 
        """  
        data = request.data
        if isinstance(data, dict):
            data = [data]
        
        if isinstance(data, list) and all(isinstance(x, str) for x in data):
            return Response(
                {"error": "Invalid payload. Expected list of objects, got list of strings."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = MaintenanceApprovalItemSerializer(
            data=data, many=True
        )
        serializer.is_valid(raise_exception=True)

        approvals = serializer.validated_data
        approved = []

        with transaction.atomic():
            for item in approvals:
                maintenance_request = item["maintenance_request"]
                action = item["action"]
                remarks = item.get("remarks")

                defaults = {
                    "action": action,
                    "remarks": remarks,
                    "approver": request.user
                }

                approval, created = MaintenanceApproval.objects.get_or_create(
                    maintenance_request=maintenance_request,
                    defaults=defaults
                )
                
                if not created:
                    approval.action = action
                    approval.remarks = remarks
                    approval.approver = request.user
                    approval.save()

                approved.append(approval)
        
        response_serializer = MaintenanceApprovalSerializer(approved, many=True)
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class MaintenanceJobCardViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceJobCard.objects.all()
    serializer_class = MaintenanceJobCardSerializer 

    def perform_create(self, serializer):
        """FM-06: Generate maintenance job card"""
        serializer.save()        
    
    @action(detail=False, methods=["get"])
    def active(self, request):
        """Get active mjc"""
        active_mjc = self.get_queryset().filter(
            status="Active"
        )
        serializer = self.get_serializer(active_mjc, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=["get"])
    def completed(self, request):
        """Get active mjc"""
        completed_mjc = self.get_queryset().filter(
            status="Completed"
        )
        serializer = self.get_serializer(completed_mjc, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=["get"])
    def cancelled(self, request):
        """Get cancelled mjc"""
        cancelled_mjc = self.get_queryset().filter(
            status="Cancelled"
        )
        serializer = self.get_serializer(cancelled_mjc, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class MaintenanceInvoiceView(APIView):
    parser_classes = [MultiPartParser, FormParser, FileUploadParser]
    
    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                name="totalCost",
                in_=openapi.IN_FORM,
                type=openapi.TYPE_STRING,
                required=True,
                description="Total cost of invoices"
            ),
            openapi.Parameter(
                name="files",
                in_=openapi.IN_FORM,
                type=openapi.TYPE_FILE,
                required=True,
                description="Upload up to 4 invoice files",
                multiple=True
            ),
            openapi.Parameter(
                name="maintenanceRequestID",
                in_=openapi.IN_FORM,
                type=openapi.TYPE_INTEGER,
                required=False,
                description="Provide maintenance request ID"
            ),
        ],
        responses={
            200: "Success", 
            201: "Created", 
            400: "Bad Request", 
            401: "Unauthorised"
        },
    )
    def post(self, request):
        user = request.user
        maintenance_request_id = request.data.get("maintenanceRequestID")
        total_cost = request.data.get("totalCost")
        invoice_files_list = request.FILES.getlist("files", [])

        try:
            with transaction.atomic():
                try:
                    maintenance_request = MaintenanceRequest.objects.select_for_update().get(
                        id=maintenance_request_id
                    )
                    if maintenance_request.driver != user:
                        return Response(
                            {"error": "You are not unauthorized"},
                            status=status.HTTP_403_FORBIDDEN
                        )
                except MaintenanceRequest.DoesNotExist:
                    return Response({
                        "error": "Maintenance request not found"
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                MAX_FILES_TO_UPLOAD = 4
                existing_files_count = MaintenanceInvoice.objects.filter(
                    maintenance_request=maintenance_request
                ).count()
                if existing_files_count >= MAX_FILES_TO_UPLOAD:
                    if invoice_files_list:
                        return Response({
                            "error": "You can only submit 4 files"
                        }, status=status.HTTP_400_BAD_REQUEST)
                
                serializer = MultipleInvoiceUploadSerializer(
                    data=request.data
                )

                serializer.is_valid(raise_exception=True)
                uploaded_invoices = serializer.save(request=maintenance_request)

                response_serializer = MaintenanceInvoiceSerializer(
                    uploaded_invoices, many=True
                )
                return Response({
                    "message": "Invoice data uploaded successfully",
                    "data": response_serializer.data
                }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            return Response({
                "error": f"An error occured at {str(e)}"
            }, status=status.HTTP_400_BAD_REQUEST)
    

    def get(self, request, maintenanceRequestID=None, *args, **kwargs):
        user = request.user

        if not maintenanceRequestID:
            return Response(
                {"error": "Provide a maintenance request ID"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            maintenance_request = MaintenanceRequest.objects.prefetch_related(
                Prefetch(
                    "invoice", queryset=MaintenanceInvoice.objects.all()
                )
            ).get(id=maintenanceRequestID)
            
            invoice = maintenance_request.invoice
            serializer = MaintenanceInvoiceReturnSerializer(invoice, many=True)

            return Response({
                "maintenanceRequestData": MaintenanceRequestSerializer(maintenance_request).data,
                "invoiceData": serializer.data
            }, status=status.HTTP_200_OK)
        
        except MaintenanceRequest.DoesNotExist:
            return Response({
                "error": "Maintenance Request not found"
            }, status=status.HTTP_404_NOT_FOUND)
        
        except MaintenanceInvoice.DoesNotExist:
            return Response({
                "error": "Invoice details not found"
            }, status=status.HTTP_404_NOT_FOUND)
        

# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class DeleteMaintenanceInvoice(APIView):
    # @swagger_auto_schema(
    #     manual_parameters=[
    #         openapi.Parameter(
    #             name="maintenanceRequestID",
    #             in_=openapi.IN_FORM,
    #             type=openapi.TYPE_INTEGER,
    #             required=False,
    #             description="Provide maintenance request ID"
    #         ),
    #     ],
    #     responses={
    #         200: "Success", 
    #         400: "Bad Request", 
    #         401: "Unauthorised"
    #     },
    # )
    def delete(self, request, id=None, *args, **kwargs):
        """Delete invoices for a maintenance request"""
        # if not maintenanceRequestID:
        #     return Response(
        #         {"error": "Provide a maintenance request ID"},
        #         status=status.HTTP_400_BAD_REQUEST
        #     )
        
        try:
            with transaction.atomic():
                # maintenance_request = MaintenanceRequest.objects.select_related().get(
                #     id=maintenanceRequestID
                # )
                invoice_file = MaintenanceInvoice.objects.get(
                    id=id, maintenance_request__driver=request.user
                )
                
                if invoice_file.maintenance_request.status in ["Approved", "Rejected"]:
                    return Response(
                        {"error": "Cannot delete invoice file after approval or rejection"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                invoice_file.delete()
                return Response(
                    {"message": f"Invoice(s) deleted successfully"}, 
                    status=status.HTTP_200_OK
                )
        except MaintenanceInvoice.DoesNotExist:
            return Response(
                {"error": "Maintenance invoice not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {"error": f"An error occurred: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

# @method_decorator(require_role("Admin"), name="dispatch")
class MaintenanceVerificationViewSet(viewsets.ModelViewSet):
    queryset = MaintenanceVerification.objects.all()
    serializer_class = MaintenanceVerificationSerializer

    def perform_create(self, serializer):
        serializer.save()   
    
    @action(detail=False, methods=['get'])
    def pending(self, request):
        """Get invoices yet to be verified"""
        user = request.user

        pending_requests = self.get_queryset().filter(status="Pending")
        serializer = self.get_serializer(pending_requests, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=False, methods=['get'])
    def verified(self, request):
        """Get verified invoices"""
        user = request.user

        verified_requests = self.get_queryset().filter(status="Verified")
        serializer = self.get_serializer(verified_requests, many=True)
        
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=['get'])
    def rejected(self, request):
        """Get rejected """
        user = request.user

        rejected_requests = self.get_queryset().filter(status="Rejected")
        serializer = self.get_serializer(rejected_requests, many=True)
        
        return Response(serializer.data, status=status.HTTP_200_OK)