from django.db.models import Prefetch
from django.utils.decorators import method_decorator
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from rbac.decorators import require_role
from transportation.models import DriverBusRoute, DriverInfo, GPSTracking, Onboarding, Trip
from transportation.serializers import (AdminTripHistoryAssumedListSerializer,
                                        AdminTripHistoryGPSDataSerializer,
                                        AdminTripHistoryOnboardedListSerializer,
                                        DriverBusRouteSerializer,
                                        DriverInfoSerializer,
                                        TripCreateSerializer,
                                        TripHistorySerializer,
                                        TripInfoSerializer,
                                        StudentTransportBooking,
                                        )


# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class DriverInfoViewSet(viewsets.ModelViewSet):
    """Model Viewwset for Basic Driver Information"""
    queryset = DriverInfo.objects.all()
    serializer_class = DriverInfoSerializer
    # permission_classes = [IsAuthenticatedOrReadOnly]


# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class DriverTripViewSet(viewsets.ModelViewSet):
    """Model Viewwset for Driver Trips"""
    queryset = Trip.objects.all()
    serializer_class = TripCreateSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    lookup_url_kwarg = "tripID"

    def get_serializer_class(self):
        if self.action == "info":
            return TripInfoSerializer
        elif self.action == "history":
            return TripHistorySerializer
        return self.serializer_class
    
    
    @action(detail=False, methods=["get"])
    def info(self, request):
        user = request.user
        try:
            # driver = DriverInfo.objects.get(user=user)
            driver_bus_route = DriverBusRoute.objects.get(driver=user)
        except:
            return Response({
                "error": "You are not assigned to any bus and route or "
                "you do not have driver permissions"
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = self.get_serializer(driver_bus_route)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    # actual(onboarded) students table, assumed students table, gps - trip history to get actual and assumed, and gps
    @action(detail=False, methods=["get"])
    def history(self, request):
        user = request.user
        try:
            # driver = DriverInfo.objects.get(user=user)
            driver_bus_route = DriverBusRoute.objects.get(driver=user)
        except:
            return Response({
                "error": "You are not assigned to any bus and route"
            }, status=status.HTTP_404_NOT_FOUND)
        
        driver_trip = Trip.objects.filter(
            driver_bus_route=driver_bus_route, 
            status__in=["Completed", "Cancelled"]
        ).order_by("-id")
        serializer = self.get_serializer(driver_trip, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    # actual(onboarded) students table, assumed students table, gps - trip history to get actual and assumed, and gps
    @action(detail=False, methods=["get"])
    def admin_history(self, request):
        """Gets all trips for an admin/transport manager"""
        queryset = (
            self.get_queryset()
            .select_related("driver_bus_route", "driver_bus_route__route")
        )

        serializer = TripHistorySerializer(
            queryset, many=True
        )
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=True, methods=["get"], url_path='assumed_list')
    def assumed_list(self, request, tripID: None):
        try:
            queryset = (
                Trip.objects
                .select_related("driver_bus_route", "driver_bus_route__route")
                .prefetch_related(
                    Prefetch(
                        "driver_bus_route__route__route", 
                        queryset=StudentTransportBooking.objects.select_related("student"),
                        to_attr="assumed_students"
                    )
                ).get(id=tripID)
            )
            serializer = AdminTripHistoryAssumedListSerializer(queryset)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Trip.DoesNotExist:
            return Response({
                "detail": "Trip not found"
            }, status=status.HTTP_404_NOT_FOUND)
        

    @action(detail=True, methods=["get"], url_path="actual_list")
    def onboarded_list(self, request, tripID: None):
        try:
            queryset = (
                Trip.objects
                .prefetch_related(
                    Prefetch(
                        "driver_trip", queryset=Onboarding.objects.select_related("student")
                    )
                ).get(id=tripID)
            )
            serializer = AdminTripHistoryOnboardedListSerializer(queryset)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Trip.DoesNotExist:
            return Response({
                "detail": "Trip not found"
            }, status=status.HTTP_404_NOT_FOUND)
    

    @action(detail=True, methods=["get"], url_path="gps_data")
    def gps_data(self, request, tripID: None):
        try:
            queryset = (
                Trip.objects
                .prefetch_related(
                    Prefetch(
                        "gps_trip_tracking", queryset=GPSTracking.objects.select_related("trip"),
                    )
                ).get(id=tripID)
            )
            serializer = AdminTripHistoryGPSDataSerializer(queryset)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Trip.DoesNotExist:
            return Response({
                "detail": "Trip not found"
            }, status=status.HTTP_404_NOT_FOUND)
        

    @action(detail=False, methods=["get"])
    def ongoing(self, request):
        user = request.user        
        try:
            ongoing_trip = Trip.objects.filter(
                driver_bus_route__driver=user, status="Ongoing"
            ).first()
            serializer = TripCreateSerializer(ongoing_trip)
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        except Trip.DoesNotExist:
            return Response({
                "detail": "No ongoing trip"
            }, status=status.HTTP_200_OK)
        
    @action(detail=False, methods=["get"])
    def active(self, request):
        try:
            ongoing_trip = Trip.objects.filter(
                status="Ongoing"
            )
            serializer = TripHistorySerializer(ongoing_trip, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        except Trip.DoesNotExist:
            return Response({
                "detail": "No ongoing trip"
            }, status=status.HTTP_200_OK)
    

# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class DriverBusRouteViewSet(viewsets.ModelViewSet):
    """Model Viewwset for assigning Bus and Route to a Driver"""
    queryset = DriverBusRoute.objects.all()
    serializer_class = DriverBusRouteSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]