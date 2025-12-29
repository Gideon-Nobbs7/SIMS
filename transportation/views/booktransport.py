from django.db import transaction
from django.utils import timezone
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from transportation.models import StudentTransportBooking, TransportTariff
from transportation.serializers import *


class BookTransport(APIView):
    @swagger_auto_schema(
        operation_description="Booking Transportation Docs",
        responses={
            200: "Success",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=StudentTransportBookingSerializer
    )

    def post(self, request, *args, **kwargs):
        """
        Booking for a transport for a student
        """

        with transaction.atomic():
            
            serializer = StudentTransportBookingSerializer(data=request.data)
            if serializer.is_valid(raise_exception=True):

                serializer.save()
            
                return Response({
                    "data": serializer.data,
                    # "tariff": f"UGX {tariff.tariff}"
                }, status=status.HTTP_201_CREATED)
            
            return Response({
                    "data": serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
        return Response({
            "detail": "Invalid request"
        }, status=status.HTTP_400_BAD_REQUEST)
    

    def get(self, request):
        """Endpoint to get all booked transports"""
        booked_transports = StudentTransportBooking.objects.all()
        serializer = StudentTransportBookingSerializer(
            booked_transports, many=True
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class MyBookTransport(APIView):
    """
    Endpoint to get user's booked transports
    """

    def get(self, request):
        user = request.user

        booked_transport = StudentTransportBooking.objects.filter(
            student__admission_id__user=user
        )
        
        serializer = StudentTransportBookingSerializer(
            booked_transport, many=True
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class StudentTransportRouteView(APIView):
    """
    Endpoint to get all registered routes a user is on and their active trips
    """
    def get(self, request):
        user = self.request.user
        try:
            booking = StudentTransportBooking.objects.filter(
                student__admission_id__user=user,
                status="Active"
            ).select_related("route", "student", "term")
        except Student.DoesNotExist:
            return StudentTransportBooking.objects.none()
        
        serializer = StudentTransportListSerializer(booking, many=True)
        return Response(
            {
                "message": "Routes retrieved successfully",
                "routes": serializer.data
            }, status=status.HTTP_200_OK
        )


class StudentTransportTripView(APIView):
    """
    Endpoint to get active trips detail for a user to join
    """
    def get(self, request, trip_id):
        user = request.user
        try:
            trip = Trip.objects.select_related(
                "driver_bus_route",
                "driver_bus_route__driver",
                "driver_bus_route__bus",
                "driver_bus_route__route"
            ).get(id=trip_id, status="Ongoing")

            booking = StudentTransportBooking.objects.filter(
                student__admission_id__user=user,
                route=trip.driver_bus_route.route,
                status="Active"
            ).first()

            if not booking:
                return Response(
                    {"error": "You are not registered for this route"},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            serializer = StudentTripDetailSerializer(
                trip, 
                context={"request": request}
            )

            return Response({
                "message": "Trip details retrieved successfully",
                "trip": serializer.data,
                "websocketUrl": f"wss://{request.get_host()}/ws/trip/{trip.id}/?token="
            }, status=status.HTTP_200_OK)
        
        except Trip.DoesNotExist:
            return Response(
                {"error": "No Active Trip"},
                status=status.HTTP_404_NOT_FOUND
            )


