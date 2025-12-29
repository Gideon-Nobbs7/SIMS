from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from accounts.models import User
from enrollment.models import (ParentGuardian, Setting, Student,
                               validate_file_extension, validate_file_size)
from enrollment.serializers import (ParentGuardianSerializer,
                                    StudentAdmissionSerializer,
                                    StudentSerializer)
from rbac.models import Role, UserRole

from .models import *


class DriverInfoSerializer(serializers.ModelSerializer):
    """Serializer for DriverInfo"""
    userID = serializers.PrimaryKeyRelatedField(
        source="user", queryset=User.objects.all()
    )
    driverID = serializers.IntegerField(source="id", required=False)
    driverName = serializers.CharField(source="user.full_name", read_only=True)
    licenseNumber = serializers.CharField(source="license_number")
    licenseExpiry = serializers.DateField(source="license_expiry")
    status = serializers.ChoiceField(
        choices=DriverInfo.STATUS
    )

    class Meta:
        model = DriverInfo
        fields = ["userID", "driverID", "driverName", "licenseNumber", "licenseExpiry", "status"]
        read_only_fields = ["created_at"]
    
    def create(self, validated_data):
        driver_id = validated_data.pop("id", None)
        driver = validated_data.get("user")
        defaults = validated_data

        driver_role_name = Setting.objects.get(
            property="driverRoleName"
        ).value

        try:
            driver_role = Role.objects.get(name=driver_role_name)
        except Role.DoesNotExist:
            raise serializers.ValidationError(
                f"Role {driver_role_name} does not exist. Create it first"
            )
        
        has_role = UserRole.objects.filter(
            user=driver,
            role=driver_role
        ).exists()

        if not has_role:
            raise serializers.ValidationError(
                f"User does not have {driver_role_name} role. Set it first"
            )
        
        obj, created = DriverInfo.objects.update_or_create(
            id=driver_id,
            defaults=defaults
        )
        return obj
    

class TransportTypeSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = TransportType
        fields = ["id", "name"]
    
    def create(self, validated_data):
        transport_type_id = validated_data.pop("id", None)
        defaults = validated_data

        obj, created = TransportType.objects.update_or_create(
            id=transport_type_id,
            defaults=defaults
        )
        return obj
    

class TransportTariffSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    transportTypeID = serializers.PrimaryKeyRelatedField(
        source="transport_type", queryset=TransportType.objects.all()
    )
    transportTypeName = serializers.CharField(source="transport_type.name", read_only=True)
    routeID = serializers.PrimaryKeyRelatedField(
        source="route", queryset=Route.objects.all()
    )
    routeName = serializers.CharField(source="route.name", read_only=True)

    class Meta:
        model = TransportTariff
        fields = ["id", "transportTypeID", "transportTypeName", 
                  "routeID", "routeName", "tariff"
        ]
    
    def create(self, validated_data):
        transport_tariff_id = validated_data.pop("id", None)
        defaults = validated_data

        obj, created = TransportTariff.objects.update_or_create(
            id=transport_tariff_id,
            defaults=defaults
        )
        return obj
    

class BusSerializer(serializers.ModelSerializer):
    """serializer for Bus"""
    id = serializers.IntegerField(required=False)
    busNumber = serializers.CharField(source="bus_number")
    plateNumber = serializers.CharField(source="plate_number")

    class Meta:
        model = Bus
        fields = [
            "id", "busNumber", "plateNumber", "capacity", "status"
        ]
        read_only_fields = ["created_at"]
    
    def create(self, validated_data):
        bus_id = validated_data.pop("id", None)
        defaults = validated_data

        obj, created = Bus.objects.update_or_create(
            id=bus_id,
            defaults=defaults
        )
        return obj


# class RouteSerializer(serializers.ModelSerializer):
#     """Serializer for Route"""
#     id = serializers.IntegerField(required=False)
#     distanceKm = serializers.DecimalField(
#         source="distance_km", 
#         max_digits=8, 
#         decimal_places=2
#     )

#     class Meta:
#         model = Route
#         fields = ["id", "name", "distanceKm"]
#         read_only_fields = ["created_at"]
    
#     def create(self, validated_data):
#         route_id = validated_data.pop("id", None)
#         defaults = validated_data

#         obj, created = Route.objects.update_or_create(
#             id=route_id,
#             defaults=defaults
#         )
#         return obj


class RouteSerializer(serializers.ModelSerializer):
    """serializer for Stop (Bus Stop)"""
    id = serializers.IntegerField(required=False)
    distanceKm = serializers.DecimalField(
        source="distance_km", 
        max_digits=8, 
        decimal_places=2
    )

    class Meta:
        model = Route
        fields = [
            "id", "name", "description", 
            "latitude", "longitude", "distanceKm"
        ]
        read_only_fields = ["created_at", "updated_at"]
    
    def create(self, validated_data):
        route_id = validated_data.pop("id", None)
        defaults = validated_data

        obj, created = Route.objects.update_or_create(
            id=route_id,
            defaults=defaults
        )
        return obj


class DriverBusRouteSerializer(serializers.ModelSerializer):
    """Serializer for assigning a driver to a bus on a route by an admin"""
    id = serializers.IntegerField(required=False)
    driverID = serializers.PrimaryKeyRelatedField(
        source="driver", queryset=User.objects.all()
    )
    driverName = serializers.CharField(
        source="driver.full_name", read_only=True
    )
    busID = serializers.PrimaryKeyRelatedField(
        source="bus", queryset=Bus.objects.all()
    )
    busPlate = serializers.CharField(
        source="bus.plate_number", read_only=True
    )
    busCapacity = serializers.CharField(
        source="bus.capacity", read_only=True
    )
    routeID = serializers.PrimaryKeyRelatedField(
        source="route", queryset=Route.objects.all()
    )
    routeName = serializers.CharField(
        source="route.name", read_only=True
    )
    routeDistanceKm = serializers.CharField(
        source="route.distance_km", read_only=True
    )

    class Meta:
        model = DriverBusRoute
        fields = [
            "id", "driverID", "driverName", "busID", "busPlate", 
            "busCapacity", "routeID", "routeName", "routeDistanceKm"
        ]
    
    def create(self, validated_data):
        driver_bus_route_id = validated_data.pop("id", None)
        driver = validated_data.get("driver")
        bus = validated_data.get("bus")
        route = validated_data.get("route")
        defaults = validated_data

        if DriverBusRoute.objects.get(driver=driver):
            raise serializers.ValidationError(
                "Driver has already been assigned to a bus and route"
            )
        
        obj, created = DriverBusRoute.objects.update_or_create(
            id=driver_bus_route_id,
            defaults=defaults
        )
        return obj


class StudentTransportBookingSerializer(serializers.ModelSerializer):
    """serializer for Booking a Transport"""
    studentID = serializers.PrimaryKeyRelatedField(
        source="student", queryset=Student.objects.all()
    )
    studentName = serializers.SerializerMethodField()
    routeID = serializers.PrimaryKeyRelatedField(
        source="route", queryset=Route.objects.all()
    )
    routeName = serializers.CharField(source="route.name", read_only=True)
    transportTypeID = serializers.PrimaryKeyRelatedField(
        source="transport_type", queryset=TransportType.objects.all()
    )
    transportTypeName = serializers.CharField(source="transport_type.name", read_only=True)
    dateBooked = serializers.SerializerMethodField()
    tariff = serializers.SerializerMethodField()
    tpcCode = serializers.CharField(source="tpc", read_only=True)

    class Meta:
        model = StudentTransportBooking
        fields = [
            "id", "studentID", "studentName", "routeID", "routeName",
            "transportTypeID", "transportTypeName", "status", "dateBooked", "tariff", "tpcCode"
        ]
    
    def get_studentName(self, obj):
        return obj.student.get_full_name()
    
    def get_dateBooked(self, obj):
        return obj.created_at.date()
    
    def get_tariff(self, obj):
        route = obj.route
        transport_type = obj.transport_type

        tariff = TransportTariff.objects.filter(
            route=route, transport_type=transport_type
        ).first()
        return str(tariff.tariff) if tariff else None

    def create(self, validated_data):
        student = validated_data.get("student")
        route = validated_data.get("route")
        transport_type = validated_data.get("transport_type")
        status = validated_data.get("status")
        
        validated_data["tpc"] = StudentTransportBooking.generate_tpc()

        obj, created = StudentTransportBooking.objects.update_or_create(
            student=student,
            defaults={
                "route": route,
                "transport_type": transport_type,
                "term": student.current_term,
                "acadyr": student.current_acadyr,
                "tpc": validated_data["tpc"]
            }
        )
        if not created:
            raise serializers.ValidationError(
                f"Transport already exists"
            )
        return obj
    

class StudentTransportListSerializer(serializers.ModelSerializer):
    routeName = serializers.CharField(source="route.name", read_only=True)
    driverName = serializers.SerializerMethodField()
    busPlate = serializers.SerializerMethodField()
    transportTypeName = serializers.CharField(source="transport_type.name", read_only=True)
    hasOngoingTrip = serializers.SerializerMethodField()
    ongoingTripId = serializers.SerializerMethodField()
    ongoingTripType = serializers.SerializerMethodField()
    tariff = serializers.SerializerMethodField()
    tpcCode = serializers.CharField(source="tpc", read_only=True)

    class Meta:
        model = StudentTransportBooking
        fields = [
            "routeName", "driverName", "busPlate", "transportTypeName", 
            "hasOngoingTrip", "ongoingTripId", "ongoingTripType", "tariff", "tpcCode"
        ]
    
    def get_driverName(self, obj):
        try:
            driver_bus_route = DriverBusRoute.objects.get(route=obj.route)
            return driver_bus_route.driver.full_name if driver_bus_route.driver else driver_bus_route.driver.email
        except DriverBusRoute.DoesNotExist:
            return "No driver assigned"
    
    def get_tariff(self, obj):
        route = obj.route
        transport_type = obj.transport_type

        tariff = TransportTariff.objects.filter(
            route=route, transport_type=transport_type
        ).first()
        return str(tariff.tariff) if tariff else None
    
    def get_busPlate(self, obj):
        try:
            driver_bus_route = DriverBusRoute.objects.get(route=obj.stop.route)
            return driver_bus_route.bus.plate_number if driver_bus_route.bus else "N/A"
        except DriverBusRoute.DoesNotExist:
            return "No bus assigned"
    
    def get_hasOngoingTrip(self, obj):
        try:
            driver_bus_route = DriverBusRoute.objects.get(route=obj.route)
            active_trip = Trip.objects.filter(
                driver_bus_route=driver_bus_route,
                status="Ongoing",
                date=timezone.now().date()
            ).exists()
            return active_trip
        except DriverBusRoute.DoesNotExist:
            return False
        
    def get_ongoingTripId(self, obj):
        try:
            driver_bus_route = DriverBusRoute.objects.get(route=obj.route)
            active_trip = Trip.objects.filter(
                driver_bus_route=driver_bus_route,
                status="Ongoing",
                date=timezone.now().date()
            ).first()
            return active_trip.id if active_trip else None
        except DriverBusRoute.DoesNotExist:
            return None
        
    def get_ongoingTripType(self, obj):
        try:
            driver_bus_route = DriverBusRoute.objects.get(route=obj.route)
            active_trip = Trip.objects.filter(
                driver_bus_route=driver_bus_route,
                status="Ongoing",
                date=timezone.now().date()
            ).first()
            return active_trip.trip_type if active_trip else None
        except DriverBusRoute.DoesNotExist:
            return None


class StudentTripDetailSerializer(serializers.ModelSerializer):
    routeName = serializers.CharField(
        source="driver_bus_route.route.name", 
        read_only=True
    )
    driverName = serializers.CharField(
        source="driver_bus_route.driver.full_name", 
        read_only=True
    )
    driverCountryCode = serializers.CharField(
        source="driver_bus_route.driver.country_code", 
        read_only=True
    )
    driverPhone = serializers.CharField(
        source="driver_bus_route.driver.phone", 
        read_only=True
    )
    busPlate = serializers.CharField(
        source="driver_bus_route.bus.plate_number", 
        read_only=True
    )
    tripType = serializers.CharField(source="trip_type", read_only=True)
    studentRoute = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = [
            "routeName", "driverName", "driverCountryCode",
            "driverPhone", "busPlate", "tripType", "studentRoute"
        ]
    
    def get_studentRoute(self, obj):
        user = self.context["request"].user
        try:
            booking = StudentTransportBooking.objects.filter(
                student__admission_id__user=user,
                # status="Active"
            )
            for book in booking:
                if book.route:
                    return {
                        "id": str(book.route.id),
                        "name": book.route.name,
                        "latitude": float(book.route.latitude),
                        "longitude": float(book.route.longitude)
                    }
                continue
        except (Student.DoesNotExist, StudentTransportBooking.DoesNotExist):
            pass
        return None
    

class TripInfoSerializer(serializers.ModelSerializer):
    """serializer for Trip History"""
    busID = serializers.IntegerField(
        source="bus.id", read_only=True
    )
    busPlate = serializers.CharField(
        source="bus.plate_number", read_only=True
    )
    routeName = serializers.CharField(
        source="route.name", read_only=True
    )
    driverName = serializers.CharField(
        source="driver.full_name", read_only=True
    )
    numberOfStudents = serializers.SerializerMethodField()
    distanceKm = serializers.CharField(
        source="route.distance_km", read_only=True
    )
    
    class Meta:
        model = DriverBusRoute
        fields = [
            "id", "busID", "busPlate", "routeName", "driverName", "numberOfStudents", "distanceKm"
        ]

    def get_numberOfStudents(self, obj):
        return StudentTransportBooking.objects.filter(route=obj.route).count()


class TripCreateSerializer(serializers.ModelSerializer):
    """serializer for Creating Trip"""
    id = serializers.IntegerField(required=False)
    busID = serializers.IntegerField(
        source="driver_bus_route.bus.id", read_only=True
    )
    busPlate = serializers.CharField(
        source="driver_bus_route.bus.plate_number", read_only=True
    )
    routeName = serializers.CharField(
        source="driver_bus_route.route.name", read_only=True
    )
    driverName = serializers.CharField(
        source="driver_bus_route.driver.full_name", read_only=True
    ) 
    tripType = serializers.ChoiceField(
        source="trip_type",
        choices=Trip.TRIP_TYPE_CHOICES,
        required=False  # Set to False to allow upsert to end trips
    )
    createdAt = serializers.DateTimeField(source="created_at", required=False)
    updatedAt = serializers.DateTimeField(
        source="updated_at", allow_null=True, required=False
    )
    status = serializers.ChoiceField(
        choices=Trip.STATUS_CHOICES,
    )
    timeTaken = serializers.SerializerMethodField()
    studentData = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = [
            "id", "busID", "busPlate", "routeName", "driverName", "tripType", 
            "createdAt", "updatedAt", "status", "timeTaken", "studentData"
        ]
        read_only_fields = [
            "timeTaken", "studentData"
        ]

    def get_timeTaken(self, obj):
        if obj.updated_at and obj.created_at:
            time_diff = obj.updated_at - obj.created_at
            minutes = int(time_diff.total_seconds() // 60)
            return f"{minutes} min"
        return None
    
    def get_studentData(self, obj):
        student_transport_data = StudentTransportBooking.objects.filter(
            route=obj.driver_bus_route.route
        ).select_related("student")

        admission_ids = [sr.student.admission_id for sr in student_transport_data]

        guardians = ParentGuardian.objects.filter(
            admission_id__in=admission_ids
        )
        guardians_dict = {g.admission_id: g for g in guardians}

        student_list = []
        for data in student_transport_data:
            student = data.student
            guardian_data = guardians_dict.get(student.admission_id)

            student_data = StudentSerializer(student).data
            student_data["route"] = data.route.name

            onboarded = Onboarding.objects.filter(trip=obj, student=student).exists()

            if guardian_data:
                student_data["parent"] = ParentGuardianSerializer(guardian_data).data
            else:
                student_data["parent"] = None
            
            student_data["onboarded"] = onboarded if onboarded else None

            student_list.append(student_data)
        return student_list

    def create(self, validated_data):
        """A driver(user) initiates a trip using update_or_create logic"""
        trip_id = validated_data.pop("id", None)
        status = validated_data.get("status")
        trip_type = validated_data.get("trip_type")

        request = self.context["request"]
        user = request.user

        with transaction.atomic():
            try:
                driver_bus_route = DriverBusRoute.objects.get(
                    driver=user
                )
            except DriverBusRoute.DoesNotExist:
                raise serializers.ValidationError(
                    {
                        "error": "You have not been assigned to a bus and route to start a trip",
                    }
                )
            
            if trip_id:
                defaults = {
                    "status": status,
                    "updated_at": timezone.now() if status in ["Completed", "Cancelled"] else None
                }
            else:
                defaults = {
                    "driver_bus_route": driver_bus_route,
                    "status": status,
                    "trip_type": trip_type,
                    "updated_at": None
                }

            if driver_bus_route.driver != user:
                raise serializers.ValidationError(
                    {
                        "error": "You are not authorised to start a trip",
                        "status": 403
                    }
                )
            
            # validated_data["driver_bus_route"] = driver_bus_route
            obj, created = Trip.objects.update_or_create(
                id=trip_id,
                defaults=defaults
            )
            # return super().create(validated_data)
            return obj
    

class TripHistorySerializer(serializers.ModelSerializer):
    """Serializer for a Driver Trips History"""
    busID = serializers.IntegerField(
        source="driver_bus_route.bus.id", read_only=True
    )
    busPlate = serializers.CharField(
        source="driver_bus_route.bus.plate_number", read_only=True
    )
    routeName = serializers.CharField(
        source="driver_bus_route.route.name", read_only=True
    )
    driverName = serializers.CharField(
        source="driver_bus_route.driver.full_name", read_only=True
    )
    tripType = serializers.ChoiceField(
        source="trip_type",
        choices=Trip.TRIP_TYPE_CHOICES,
    )
    numberOfStudents = serializers.SerializerMethodField()
    status = serializers.ChoiceField(
        choices=Trip.STATUS_CHOICES,
    )
    timeTaken = serializers.SerializerMethodField()
    date = serializers.DateField(read_only=True)

    class Meta:
        model = Trip
        fields = [
            "id", "routeName", "tripType", "date", "busID", "busPlate",
            "status", "timeTaken", "numberOfStudents", "driverName"
        ]
    
    def get_numberOfStudents(self, obj):
        return StudentTransportBooking.objects.filter(
            route=obj.driver_bus_route.route
        ).count()
    
    def get_timeTaken(self, obj):
        if obj.updated_at and obj.created_at:
            time_diff = obj.updated_at - obj.created_at
            minutes = int(time_diff.total_seconds() // 60)
            return f"{minutes} min"
        return None


class GPSTrackingSerializer(serializers.ModelSerializer):
    """serializer for GPS Tracking"""
    tripID = serializers.PrimaryKeyRelatedField(
        source="trip", queryset=Trip.objects.all()
    )

    class Meta:
        model = GPSTracking
        fields = ["id", "tripID", "latitude", "longitude", "timestamp"]
        read_only_fields = ["created_at", "timestamp"]
    

class AdminTripHistoryAssumedListSerializer(serializers.ModelSerializer):
    """Serializer for getting assumed list of students for a trip"""
    id = serializers.IntegerField(required=False)
    assumedStudents = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = ["id",  "assumedStudents"]
    
    def get_assumedStudents(self, trip):
        route = trip.driver_bus_route.route
        student_transport_data = getattr(route, "assumed_students", [])

        results = []

        for data in student_transport_data:
            student = data.student
            guardian = ParentGuardian.objects.filter(
                admission_id=student.admission_id
            ).first()

            student_data = StudentSerializer(student).data
            student_data["parent"] = (
                ParentGuardianSerializer(guardian).data if guardian else None
            )
            results.append(student_data)
        return results


class AdminTripHistoryOnboardedListSerializer(serializers.ModelSerializer):
    """Serializer for getting onboarded list of students for a trip"""
    id = serializers.IntegerField(required=False)
    onboardedStudents = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = ["id",  "onboardedStudents"]

    def get_onboardedStudents(self, trip):
        onboardings = trip.driver_trip.all()

        results = []
        for onboarding in onboardings:
            student = onboarding.student
            student_data = StudentSerializer(student).data

            guardian = ParentGuardian.objects.filter(
                admission_id=student.admission_id
            ).first()

            student_data["parent"] = (
                ParentGuardianSerializer(guardian).data if guardian else None
            )
            results.append(student_data)
        return results


class AdminTripHistoryGPSDataSerializer(serializers.ModelSerializer):
    """Serializer for getting gps data for a trip"""
    tripID = serializers.IntegerField(source="id", required=False)
    gpsData = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = ["tripID",  "gpsData"]

    def get_gpsData(self, trip):
        gps_data = trip.gps_trip_tracking.all()

        results = []
        for data in gps_data:
            gps = GPSTrackingSerializer(data).data
            results.append(gps)
        return results


class OnboardingSerializer(serializers.ModelSerializer):
    """Serializer for Student Trip"""
    tripID = serializers.PrimaryKeyRelatedField(
        source="trip", queryset=Trip.objects.all()
    )
    studentID = serializers.PrimaryKeyRelatedField(
        source="student", queryset=Student.objects.all()
    )

    class Meta:
        model = Onboarding
        fields = ["id", "tripID", "studentID"]
        read_only_fields = ["tripID", "studentID"]







""""
============================================================
                FUEL MANAGEMENT SERIALIZERS
============================================================
"""


class FuelRequestSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    requestNumber = serializers.CharField(source="request_number", read_only=True)
    requestLitres = serializers.DecimalField(
        source="request_litres",
        max_digits=10,
        decimal_places=2
    )
    driverName = serializers.CharField(
        source="driver.full_name",
        read_only=True
    )
    # busPlateNumber = serializers.SerializerMethodField()
    status = serializers.ChoiceField(
        choices=REQUEST_STATUS,
        read_only=True
    )
    comments = serializers.SerializerMethodField()
    exceptional = serializers.SerializerMethodField()
    couponCode = serializers.SerializerMethodField()

    class Meta:
        model = FuelRequest
        fields = [
            "id", "driverName", "requestNumber", "exceptional",
            "requestLitres", "purpose", "status", "date", "couponCode",
            "comments"
        ]
    
    def validate_requestLitres(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Request litrres must be greater than 0"
            )
        return value

    # def get_busPlateNumber(self, obj):
    #     driver_bus_route = DriverBusRoute.objects.get(
    #         driver=obj.driver
    #     )
    #     return driver_bus_route.bus.plate_number
    
    def get_couponCode(self, obj):
        try:
            coupon = obj.coupon_fuel_request
            return coupon.coupon_code
        except FuelCoupon.DoesNotExist:
            return None
        except AttributeError:
            return None
        
    def get_exceptional(self, obj):
        try:
            return obj.request_approval.exceptional
        except FuelRequestApproval.DoesNotExist:
            return None
        except AttributeError:
            return None
    
    def get_comments(self, obj):
        try:
            return obj.request_approval.comments
        except FuelRequestApproval.DoesNotExist:
            return None
        except AttributeError:
            return None
        
    def create(self, validated_data):
        with transaction.atomic():
            request_id = validated_data.pop("id", None)
            user = self.context["request"].user

            try:
                DriverBusRoute.objects.filter(
                    driver=user
                ).exists()
            except DriverBusRoute.DoesNotExist:
                raise serializers.ValidationError(
                    f"You have not been assigned to any bus and route so request for a fuel"
                )
            
            # pending_request = FuelRequest.objects.filter(
            #     driver=user,
            #     status__in=["Pending Level 1", "Pending Level 2", "Pending Exceptional"]
            # ).exists()

            # if pending_request:
            #     raise serializers.ValidationError(
            #         "You already have a pending fuel request. Please wait for approval."
            #     )

            validated_data["driver"] = user

            if request_id:
                try: 
                    instance = FuelRequest.objects.get(id=request_id)
                except FuelRequest.DoesNotExist:
                    raise serializers.ValidationError("Invalid request ID")
                
                instance.request_litres = validated_data.get("request_litres", instance.request_litres)
                instance.purpose = validated_data.get("purpose", instance.purpose)
                instance.save()
                return instance
            
            validated_data["request_number"] = FuelRequest.generate_request_number()
            defaults = validated_data
            obj, created =  FuelRequest.objects.update_or_create(
                id=request_id,
                defaults=defaults
            )
            return obj
    
    def update(self, instance, validated_data):
        # if instance.status != "Revision Required":
        #     raise serializers.ValidationError(
        #         f"Can only update fuel requests with Revision Required status"
        #     )
        return super().update(instance, validated_data)
    

class FuelRequestApprovalSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    fuelRequestID = serializers.PrimaryKeyRelatedField(
        source="fuel_request", queryset=FuelRequest.objects.all()
    )
    requestNumber = serializers.CharField(
        source="fuel_request.request_number",
        read_only=True
    )
    couponCode = serializers.SerializerMethodField()
    approverName = serializers.CharField(
        source="approver.full_name",
        read_only=True
    )
    action = serializers.ChoiceField(
        choices=APPROVAL_ACTION,
    )
    exceptional = serializers.IntegerField(read_only=True) # exceptional is set when above ceiling
    approvedAt = serializers.DateTimeField(
        source="approved_at",
        read_only=True
    )
    # process column fuel requests to see if coupon code has been generated

    class Meta:
        model = FuelRequestApproval
        fields = [
            "id", "fuelRequestID", "requestNumber", "level", "couponCode",
            "approverName", "action", "comments", "approvedAt", "exceptional"
        ]
    
    def get_couponCode(self, obj):
        try:
            coupon = obj.fuel_request.coupon_fuel_request
            return coupon.coupon_code
        except FuelCoupon.DoesNotExist:
            return None
        except AttributeError:
            return None
    
    def validate(self, attrs):
        budget_ceiling = Setting.objects.filter(property="fuel_litres_budget_ceiling").first()
        fuel_request = attrs["fuel_request"]

        if not budget_ceiling or not budget_ceiling.value:
            raise serializers.ValidationError(
                "Fuel request budget ceiling value does not exist"
            )
        if Decimal(fuel_request.request_litres) >= Decimal(budget_ceiling.value):
            attrs["exceptional"] = 1
        return attrs
    
    def create(self, validated_data):
        with transaction.atomic():
            approval_id = validated_data.pop("id", None)
            validated_data["approver"] = self.context["request"].user

            obj, created = FuelRequestApproval.objects.update_or_create(
                id=approval_id,
                defaults=validated_data
            )
            return obj
    

class FuelRequestApproveItemSerializer(serializers.Serializer):
    fuelRequestID = serializers.PrimaryKeyRelatedField(
        source="fuel_request", queryset=FuelRequest.objects.all()
    )
    action = serializers.ChoiceField(
        choices=APPROVAL_ACTION,
    )
    comments = serializers.CharField(required=False)
    exceptional = serializers.IntegerField(required=False, read_only=True)

    class Meta:
        model = FuelRequestApproval
        fields = ["fuelRequestID", "action", "comments", "exceptional"]

    



    
class FuelCouponSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    couponCode = serializers.CharField(source="coupon_code", read_only=True)
    fuelRequestID = serializers.PrimaryKeyRelatedField(
        source="fuel_request", queryset=FuelRequest.objects.all()
    )
    requestNumber = serializers.CharField(
        source="fuel_request.request_number", read_only=True
    )
    requestLitres = serializers.CharField(
        source="fuel_request.request_litres", read_only=True
    )
    purpose = serializers.CharField(
        source="fuel_request.purpose", read_only=True
    )
    driverID = serializers.IntegerField(source="fuel_request.driver.id", read_only=True)
    driverName = serializers.CharField(
        source="fuel_request.driver.full_name", read_only=True
    )
    date = serializers.DateField(
        source="fuel_request.driver.date", read_only=True
    )
    expiryDate = serializers.DateField(source="expiry_date", required=False)
    status = serializers.ChoiceField(
        choices=COUPON_STATUS,
        required=False
    )
    isValid = serializers.SerializerMethodField()
    issuedAt = serializers.DateTimeField(source="issued_at", read_only=True)
    litres = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)

    class Meta:
        model = FuelCoupon
        fields = [
            "id", "couponCode", "fuelRequestID", "driverID", "driverName", 
            "issuedAt", "expiryDate", "status", "isValid", "litres",
            "requestNumber", "requestLitres", "purpose", "date"
        ]
    
    def get_isValid(self, obj):
        return obj.is_valid()
    
    def validate_fuelRequestID(self, value):
        if value.status != "Coupon To Be Generated":
            raise serializers.ValidationError(
                f"Fuel request must be approved by L2 before generating coupon"
            )
        elif hasattr(value, "coupon_fuel_request"):
            raise serializers.ValidationError(
                "Coupon code already exists for this fuel request. " \
                "Delete it and regenerate a new coupon if it has expired"
            )
        return value
    
    def create(self, validated_data):
        coupon_id = validated_data.get("id")
        fuel_request = validated_data['fuel_request']
        validated_data["litres"] = fuel_request.request_litres
        
        defaults = validated_data
        # coupon = super().create(validated_data)      
        obj, created = FuelCoupon.objects.update_or_create(
            id=coupon_id,
            defaults=defaults
        )
        
        fuel_request.status = "Coupon Generated"
        fuel_request.save()
        
        return obj
        

class FuelCouponValidateSerializer(serializers.ModelSerializer):
    couponCode = serializers.CharField(source="coupon_code")

    class Meta:
        model = FuelCoupon
        fields = ["couponCode"]


class FuelCouponRedeemSerializer(serializers.Serializer):
    """Serializer to redeem fuel coupons"""
    couponCode = serializers.CharField()
    litresIssued = serializers.DecimalField(max_digits=10, decimal_places=2)

    def validate_couponCode(self, value):
        try:
            coupon = FuelCoupon.objects.get(coupon_code=value)
            self.context["coupon"] = coupon
        except FuelCoupon.DoesNotExist:
            raise serializers.ValidationError("Invalid coupon code")
        return value
    
    def validate(self, data):
        coupon = self.context.get("coupon")

        if not coupon.is_valid():
            raise serializers.ValidationError(
                f"Coupon is {coupon.status} and cannot be redeemed"
            )
        
        if data["litresIssued"] > coupon.litres:
            raise serializers.ValidationError(
                f"Cannot issue more than the approved litres: {coupon.litres}L"
            )
        if isinstance(data["litresIssued"], int):
            raise serializers.ValidationError(
                f"Litres should be a str"
            )
        return data
    
    def create(self, validated_data):
        coupon = self.context.get("coupon")
        coupon.status = "Used"
        coupon.issued_at = timezone.now()
        coupon.litres = validated_data.get("litresIssued")
        coupon.save()
        return coupon
    

class FuelIssueSerializer(serializers.ModelSerializer):
    couponCodeID = serializers.PrimaryKeyRelatedField(
        source="coupon", queryset=FuelCoupon.objects.all()
    )
    couponCode = serializers.CharField(
        source="coupon.coupon_code", 
        read_only=True
    )
    fuelStationID = serializers.PrimaryKeyRelatedField(
        source="station", queryset=FuelStation.objects.all()
    )

    class Meta:
        model = FuelIssue
        fields = [
            "id", "couponCodeID", "couponCode", 
            "fuelStationID", "litres"
        ]
    
    def validate_couponCode(self, value):
        try:
            coupon = FuelCoupon.objects.get(coupon_code=value)
            self.context["coupon"] = coupon
        except FuelCoupon.DoesNotExist:
            raise serializers.ValidationError("Invalid coupon code")
        return value
    
    def validate(self, data):
        coupon = self.context["coupon"]

        if not coupon.is_valid():
            raise serializers.ValidationError(
                f"Coupon is {coupon.status} and cannot be redeemed"
            )
        
        if data["litres"] > coupon.litres:
            raise serializers.ValidationError(
                f"Cannot issue more than the approved litres {coupon.litres}L"
            )
        return data
    
    def save(self):
        coupon = self.context["coupon"]
        coupon.status = "Used"
        return coupon


class FuelReconciliationSerializer(serializers.ModelSerializer):
    couponID = serializers.PrimaryKeyRelatedField(
        source="issue.coupon",
        queryset=FuelCoupon.objects.filter(status="Used")
    )
    couponCode = serializers.CharField(
        source="issue.coupon.coupon_code", 
        read_only=True
    )
    reconciledByID = serializers.PrimaryKeyRelatedField(
        source="reconciled_by",
        queryset=User.objects.all(),
        required=False
    )
    reconciledByName = serializers.CharField(
        source="reconciled_by.full_name",
        read_only=True
    )

    class Meta:
        model = FuelReconciliation
        fields = [
            "id", "couponID", "couponCode", 
            "reconciledByID", "reconciledByName", "remarks"
        ]
    
    def validate_couponID(self, value):
        if value.status != "Used":
            raise serializers.ValidationError(
                f"Can only reconcile used coupons"
            )
        
        if hasattr(value, "reconciliation"):
            raise serializers.ValidationError(
                "This coupon has already been reconciled"
            )
        return value
    
    def create(self, validated_data):
        if "reconciled_by" not in validated_data:
            validated_data["reconciled_by"] = self.context["request"].user
        return super().create(validated_data)






""""
============================================================
                REPAIRS AND MAINTENANCE SERIALIZER
============================================================
"""

class MaintenanceRequestSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    maintenanceRequestNumber = serializers.CharField(
        source="request_number", read_only=True
    )
    driverName = serializers.CharField(
        source="driver.full_name", read_only=True
    )
    busID = serializers.PrimaryKeyRelatedField(
        source="bus", queryset=Bus.objects.all(), required=False
    )
    busPlateNumber = serializers.CharField(
        source="bus.plate_number", read_only=True
    )
    maintenanceType = serializers.ChoiceField(
        source="maintenance_type",
        choices=MAINTENANCE_TYPE
    )
    status = serializers.ChoiceField(
        choices=REPAIR_REQUEST_STATUS,
        read_only=True
    )
    date = serializers.DateField(required=False)
    remarks = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(
        source="created_at", read_only=True
    )


    class Meta:
        model = MaintenanceRequest
        fields = [
            "id", "maintenanceRequestNumber", "driverName", "busID", "busPlateNumber",
            "maintenanceType", "issue", "description", "date", "remarks", "status", "createdAt"
        ]
    
    def get_remarks(self, obj):
        approval = MaintenanceApproval.objects.filter(maintenance_request=obj).first()
        if approval is not None and approval.remarks is not None and len(approval.remarks) != 0:
            return approval.remarks
        return None
    
    def create(self, validated_data):
        request_id = validated_data.pop("id", None)
        validated_data["driver"] = self.context["request"].user

        if validated_data.get("bus") is None:
            bus = DriverBusRoute.objects.get(driver=validated_data.get("driver"))
            validated_data["bus"] = bus.bus
        
        if validated_data.get("date") is None:
            validated_data["date"] = timezone.now().date()

        defaults = validated_data

        obj, created = MaintenanceRequest.objects.update_or_create(
            id=request_id,
            defaults=defaults
        )
        return obj
    
    def update(self, instance, validated_data):
        # if instance.status != "Revision Required":
        #     raise serializers.ValidationError(
        #         f"Can only update repair requests with Revision Required status"
        #     )
        # reset to pending approval after revision
        # instance.status = "Pending Approval"
        return super().update(instance, validated_data)


class MaintenanceApprovalSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    maintenanceRequestID = serializers.PrimaryKeyRelatedField(
        source="maintenance_request", queryset=MaintenanceRequest.objects.all()
    )
    maintenanceRequestNumber = serializers.CharField(
        source="maintenance_request.request_number",
        read_only=True
    )
    busID = serializers.IntegerField(
        source="maintenance_request.bus.id",
        read_only=True
    )
    busPlateNumber = serializers.CharField(
        source="maintenance_request.bus.plate_number", 
        read_only=True
    )
    maintenanceType = serializers.ChoiceField(
        choices=MAINTENANCE_TYPE,
        read_only=True
    )
    issue = serializers.CharField(
        source="maintenance_request.issue",
        read_only=True
    )
    description = serializers.CharField(
        source="maintenance_request.description",
        read_only=True
    )
    requestDate = serializers.DateField(
        source="maintenance_request.date",
        read_only=True
    )
    approverID = serializers.PrimaryKeyRelatedField(
        source="approver",
        queryset=User.objects.all(),
        required=False,
        allow_null=True
    )
    approverName = serializers.CharField(
        source="approver.full_name",
        read_only=True
    )
    action = serializers.ChoiceField(
        choices=APPROVAL_ACTION,
    )
    remarks = serializers.CharField(required=False)
    approvedAt = serializers.DateTimeField(
        source="approved_at",
        read_only=True
    )

    class Meta:
        model = FuelRequestApproval
        fields = [
            "id", "maintenanceRequestID", "maintenanceRequestNumber", "requestDate", 
            "maintenanceType", "issue", "description", "busID", "busPlateNumber",
            "approverID", "approverName", "action", "remarks", "approvedAt"
        ]
    
    def create(self, validated_data):
        approval_id = validated_data.pop("id", None)

        if "approver" not in validated_data:
            validated_data["approver"] = self.context["request"].user
        
        if validated_data.get("action") == "Rejected" and validated_data.get("remarks") is None:
            raise serializers.ValidationError(
                f"Provide a remark for this rejection"
            )
        
        defaults = validated_data

        obj, created = MaintenanceApproval.objects.update_or_create(
            id=approval_id,
            defaults=defaults
        )
        return obj
    

class MaintenanceApprovalItemSerializer(serializers.Serializer):
    maintenanceRequestID = serializers.PrimaryKeyRelatedField(
        source="maintenance_request", queryset=MaintenanceRequest.objects.all()
    )
    action = serializers.ChoiceField(
        choices=APPROVAL_ACTION,
    )
    remarks = serializers.CharField(required=False)

    class Meta:
        model = FuelRequestApproval
        fields = ["maintenanceRequestID", "action", "remarks"]
    

class MaintenanceJobCardSerializer(serializers.ModelSerializer):
    mjcCode = serializers.CharField(source="mjc_code", read_only=True)
    maintenanceRequestID = serializers.PrimaryKeyRelatedField(
        source="maintenance_request", queryset=MaintenanceRequest.objects.all()
    )
    driverID = serializers.IntegerField(
        source="maintenance_request.driver.full_name", 
        read_only=True
    )
    driverName = serializers.CharField(
        source="maintenance_request.driver.full_name", read_only=True
    )
    busPlateNumber = serializers.SerializerMethodField()
    partsRequired = serializers.ListField(
        source="parts_required",
        child=serializers.CharField()
    )
    authorizedCost = serializers.DecimalField(
        source="authorized_cost",
        max_digits=10,
        decimal_places=2
    )
    completionDate = serializers.DateField(source="completion_date")
    status = serializers.ChoiceField(
        choices=MJC_STATUS
    )

    class Meta:
        model = MaintenanceJobCard
        fields = [
            "id", "mjcCode", "maintenanceRequestID", "driverID", "driverName",
            "busPlateNumber", "partsRequired", "completionDate", "status",
            "authorizedCost"
        ]
    
    def get_busPlateNumber(self, obj):
        driver_bus_route = DriverBusRoute.objects.get(
            driver=obj.fuel_request.driver
        )
        return driver_bus_route.bus.plate_number
    
    def create(self, validated_data):
        maintenance_request = validated_data['maintenance_request']
        
        # validated_data["issue_description"] = maintenance_request.issue_description
        
        job_card = super().create(validated_data)
        
        maintenance_request.status = "MJC Generated"
        maintenance_request.save()
        return job_card
    

class MaintenanceInvoiceSerializer(serializers.ModelSerializer):
    maintenanceRequestID = serializers.PrimaryKeyRelatedField(
        source="maintenance_request", read_only=True
    )
    maintenanceRequestNumber = serializers.CharField(
        source="maintenance_request.request_number",
        read_only=True
    )
    totalCost = serializers.DecimalField(
        source="total_cost",
        max_digits=10,
        decimal_places=2
    )
    invoiceFile = serializers.FileField(
        source="invoice_file", 
        validators=[validate_file_extension, validate_file_size]
    )
    invoiceFileName = serializers.CharField(
        source="invoice_file_name", read_only=True
    )
    createdAt = serializers.DateTimeField(
        source="created_at", read_only=True
    )

    class Meta:
        model = MaintenanceInvoice
        fields = [
            "id", "maintenanceRequestID", "maintenanceRequestNumber",
            "totalCost", "invoiceFile", "invoiceFileName", "createdAt"
        ]

    def create(self, validated_data):
        file_obj = validated_data.get("invoice_file")
        if file_obj and not validated_data.get("invoice_file_name"):
            validated_data["invoice_file_name"] = file_obj.name
        return super().create(validated_data)
        

class MultipleInvoiceUploadSerializer(serializers.Serializer):
    totalCost = serializers.DecimalField(max_digits=10, decimal_places=2)
    files = serializers.ListField(
        child=serializers.FileField(validators=[validate_file_extension, validate_file_size]),
        min_length=1,
        max_length=4,
        help_text="Invoice files to upload"
    )

    def save(self, request):
        total_cost = self.validated_data.get("totalCost")
        invoice_files = self.validated_data.get("files")

        uploaded_invoice_files = []
        for file_obj in invoice_files:
            invoice = MaintenanceInvoice.objects.create(
                maintenance_request=request,
                total_cost=total_cost,
                invoice_file=file_obj,
                invoice_file_name=file_obj.name
            )
            uploaded_invoice_files.append(invoice)
        return uploaded_invoice_files


class MaintenanceInvoiceReturnSerializer(serializers.ModelSerializer):
    invoiceFile = serializers.FileField(
        source="invoice_file", 
        validators=[validate_file_extension, validate_file_size],
        read_only=True
    )
    invoiceFileName = serializers.CharField(
        source="invoice_file_name", read_only=True
    )
    createdAt = serializers.DateTimeField(
        source="created_at", read_only=True
    )

    class Meta:
        model = MaintenanceInvoice
        fields = ["id", "invoiceFile", "invoiceFileName", "createdAt"]
        

class MaintenanceVerificationSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    totalCost = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        source="invoice.total_cost",
        read_only=True
    )
    invoiceFileUrls = serializers.SerializerMethodField()
    verifiedByID = serializers.PrimaryKeyRelatedField(
        source="verified_by", read_only=True
    )
    verifiedByName = serializers.CharField(
        source="verified_by.full_name",
        read_only=True
    )
    workCompleted = serializers.BooleanField(source="work_completed")
    status = serializers.ChoiceField(
        choices=VERIFICATION_STATUS
    )
    verifiedAt = serializers.DateTimeField(source="verified_at", required=False)

    class Meta:
        model = MaintenanceVerification
        fields = [
            "id", "totalCost", "verifiedByID", "verifiedByName", 
            "workCompleted", "status", "verifiedAt", "invoiceFileUrls"
        ]

    def get_invoiceFileUrls(self, obj):
        try:
            maintenance_request = obj.invoice.maintenance_request
            all_related_invoices = MaintenanceInvoice.objects.filter(
                maintenance_request=maintenance_request
            )

            invoice_urls = []
            for invoice in all_related_invoices:
                if invoice.invoice_file and hasattr(invoice.invoice_file, "url"):
                    invoice_urls.append(invoice.invoice_file.url)
            return invoice_urls
        
        except AttributeError:
            return []
        except MaintenanceInvoice.DoesNotExist:
            return []
    
    def create(self, validated_data):
        request_id = validated_data.pop("id", None)

        user = self.context["request"].user
        
        validated_data["verified_by"] = user
        defaults = validated_data

        obj, created = MaintenanceVerification.objects.update_or_create(
            id=request_id,
            defaults=defaults
        )
        return obj
        
