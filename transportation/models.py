import os
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.models import User
from core.models import BaseModel
from enrollment.models import (ACADEMIC_YEAR_CHOICES, Setting, Student, Term,
                               validate_file_extension)

""""
============================================================
                 TRANSPORT MANAGEMENT SCHEMA
============================================================
"""
class TransportType(BaseModel):
    name = models.CharField(
        _("type of transport: one way(pickup/dropoff) or both")
    )

    class Meta:
        indexes = [
            models.Index(fields=["id"]),
            models.Index(fields=["name"]),
        ]

    def __str__(self):
        return self.name


class DriverInfo(BaseModel):
    """DriverInfo Model for Edunex"""
    STATUS = (
        ("Active", "Active"),
        ("Inactive", "Inactive"),
    )

    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)
    license_number = models.CharField(
        _("license number"),
        max_length=50,
    )
    license_expiry = models.DateField()
    status = models.CharField(
        _("status of a driver info"),
        max_length=20,
        choices=STATUS,
        default="Active",
        null=True
    )

    class Meta:
        indexes = [
            models.Index(fields=["license_number"])
        ]

    # def __str__(self):
    #     return f"{self.user.email}"


class Bus(BaseModel):
    """
    Bus Model for Edunex. A driver is assigned to a bus
    """
    bus_number = models.CharField(
        _("bus number"),
        max_length=100
    )
    plate_number = models.CharField(
        _("plate number"),
        max_length=50
    )
    capacity = models.IntegerField(
        _("bus capacity"),
        default=0
    )
    status = models.CharField(
        _("license status"),
        choices=[("ACTIVE", "ACTIVE"), ("RETIRED", "RETIRED"), ("MAINTENANCE", "MAINTENANCE")],
        default="ACTIVE"
    )

    class Meta:
        indexes = [
            models.Index(fields=["bus_number"]),
        ]
    
    def __str__(self):
        return f"{self.plate_number} - {self.capacity}"
    

# class Route(BaseModel):
#     """
#     Route Model for Edunex.
#     """
#     name = models.CharField(
#         _("route name"),
#         max_length=100
#     )
#     distance_km = models.DecimalField(
#         _("distance between school and last point"),
#         max_digits=8,
#         decimal_places=2,
#         default=0
#     ) 

#     class Meta:
#         indexes = [
#             models.Index(fields=["name"]),
#         ]

#     def __str__(self):
#         return f"{self.name}"
    

class Route(BaseModel):
    """
    Route Model for Edunex.
    """

    # route = models.ForeignKey(
    #     Route,
    #     on_delete=models.SET_NULL,
    #     related_name="stop",
    #     null=True,
    #     blank=True
    # )
    name = models.CharField(
        _("stop name"),
        max_length=200
    )
    description = models.TextField(null=True, blank=True)
    latitude = models.DecimalField(
        _("latitude of a stop"),
        max_digits=10,
        decimal_places=5,
        null=True
    )
    longitude = models.DecimalField(
        _("longitude of a stop"),
        max_digits=10,
        decimal_places=5,
        null=True
    )
    distance_km = models.DecimalField(
        _("distance between school and this bus stop"),
        max_digits=8,
        decimal_places=2,
        default=0
    ) 

    class Meta:
        indexes = [
            models.Index(fields=["name"]),
        ]

    def __str__(self):
        return f"{self.name}"
    

class DriverBusRoute(BaseModel):
    driver = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    bus = models.ForeignKey(
        Bus, 
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    route = models.ForeignKey(
        Route, 
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    def __str__(self):
        return f"Driver {self.driver.email} with bus {self.bus.plate_number} on route {self.route.name}"


class StudentTransportBooking(BaseModel):
    TRANSPORT_TYPE_CHOICES = (
        ("Pickup", "Pickup"),
        ("Dropoff", "Dropoff"),
        ("Both", "Both"),
    )

    STATUS = (
        ("Active", "Active"),
        ("Inactive", "Inactive"),
    )

    student = models.OneToOneField(
        Student, 
        on_delete=models.CASCADE, 
        related_name="student_transport"
    )
    route = models.ForeignKey(
        Route, 
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="route"
    )
    transport_type = models.ForeignKey(
        TransportType, 
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_transport_type"
    )
    term = models.ForeignKey(
        Term,
        on_delete=models.SET_NULL,
        null=True
    )
    acadyr = models.CharField(
        _("academic year of a student"),
        choices=ACADEMIC_YEAR_CHOICES,
        default="2025/2026",
        null=True
    )
    tpc = models.CharField(
        _("transport payment code"),
        max_length=150,
        unique=True,
        null=True,
        blank=True
    )
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=STATUS,
        default="Inactive",
        null=True,
        blank=True
    )
    
    @staticmethod
    def generate_tpc():
        """
        Generate unique Student Payment Code in format HS-SPC-YYYY-NNNN
        """
        year = datetime.now().year
        prefix = f"HS-TPC-{year}-"

        last_booking = StudentTransportBooking.objects.filter(
            tpc__startswith=prefix
        ).order_by("-tpc").first()

        if last_booking:
            try:
                last_num = int(last_booking.tpc.split("-")[-1])
                next_num = last_num + 1
            except (ValueError, IndexError):
                next_num = 1
        else:
            next_num = 1

        return f"{prefix}{next_num:04d}"
    
    def __str__(self):
        return f"student {self.student.first_name} on Route {self.route.name}"
    

class TransportTariff(BaseModel):
    transport_type = models.ForeignKey(
        TransportType,
        on_delete=models.CASCADE,
        related_name="tariff_transport_type"
    )
    route = models.ForeignKey(
        Route,
        on_delete=models.SET_NULL,
        related_name="tariff_route",
        null=True,
        blank=True
    )
    tariff = models.DecimalField(
        _("flat rate for a route"),
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        default=0
    )

    class Meta:
        indexes = [
            models.Index(fields=["id", "tariff"]),
            models.Index(fields=["transport_type", "route"])
        ]

    def __str__(self):
        return f"{self.route.name} - {self.transport_type.name} @ {self.tariff}"


class Trip(BaseModel):
    """
    Model for a Driver to start Trip for Edunex Transportation
    """
    TRIP_TYPE_CHOICES = (
        ("Pickup", "Pickup"),
        ("Dropoff", "Dropoff"),
    )

    STATUS_CHOICES = (
        ("Ongoing", "Ongoing"),
        ("Completed", "Completed"),
        ("Cancelled", "Cancelled"),
    )

    driver_bus_route = models.ForeignKey(
        DriverBusRoute, 
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="trip_driver_bus_route"
    )
    trip_type = models.CharField(
        _("type of trip: pickup or dropoff"),
        max_length=20,
        choices=TRIP_TYPE_CHOICES,
        default="Pickup",
        null=True
    )
    date = models.DateField(auto_now_add=True)
    status = models.CharField(
        _("status of a trip"),
        max_length=30,
        choices=STATUS_CHOICES,
        default="Ongoing",
        null=True
    )

    class Meta:
        indexes = [
            models.Index(fields=["id"]),
            models.Index(fields=["date"])
        ]
    
    def __str__(self):
        return f"{self.driver_bus_route.route.name} by {self.driver_bus_route.driver.email}"


class Onboarding(BaseModel):
    """
    Student Records for a Trip
    """

    ACTION_CHOICES = (
        ("Pickup", "Pickup"),
        ("Dropoff", "Dropoff"),
    )

    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name="driver_trip"
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="onboard_student",
        null=True
    )

    class Meta:
        indexes = [
            models.Index(fields=["trip", "student"])
        ]

    def __str__(self):
        return f"{self.trip.id} - {self.student.get_full_name()}"


class GPSTracking(models.Model):
    """
    GPS Tracking for buses
    """

    trip = models.ForeignKey(
        Trip,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gps_trip_tracking"
    )
    timestamp = models.DateTimeField()
    latitude = models.DecimalField(max_digits=10, decimal_places=7, default=0)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, default=0)

    # def __str__(self):
    #     return f"{self.trip.driver_bus_route.driver.email} @ {self.timestamp}"





""""
============================================================
                FUEL MANAGEMENT SCHEMA
============================================================
"""

REQUEST_STATUS = [
    ("Pending Level 1", "Pending Level 1"),
    ("Rejected", "Rejected"),
    ("Revision Required", "Revision Required"),
    ("Pending Level 2", "Pending Level 2"),
    ("Pending Exceptional", "Pending Exceptional"),
    ("Approved", "Approved"),
    ("Coupon To Be Generated", "Coupon To Be Generated"),
    ("Coupon Generated", "Coupon Generated"),
    ("Fulfilled", "Fulfilled"),
]

APPROVAL_ACTION = [
    ("Rejected", "Rejected"),
    ("Revision Required", "Revision Required"),
    ("Approved", "Approved"),
    ("Pending", "Pending")
]

APPROVAL_LEVELS = [
    ("L1", "L1"),
    ("L2", "L2"),
    ("Exceptional", "Exceptional")
]

COUPON_STATUS = [
    ("Active", "Active"),
    ("Used", "Used"),
    ("Expired", "Expired"),
    ("Invalid", "Invalid")
]


class FuelRequest(BaseModel):
    """BaseModel to request for a fuel"""
    request_number = models.CharField(
        max_length=50,
        unique=True,
        editable=False
    )
    driver = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="fuel_request_driver"
    )
    request_litres = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    purpose = models.TextField(
        null=True,
        blank=True
    )
    status = models.CharField(
        _("status of fuel request"),
        max_length=50,
        choices=REQUEST_STATUS,
        default="Pending Level 1"
    )
    date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]
    
    def save(self, *args, **kwargs):
        if not self.request_number:
            self.request_number = FuelRequest.generate_request_number()
        super().save(*args, **kwargs)

    @staticmethod
    def generate_request_number():
        """Generate unique request number: HSP-FR-YYYYMMDD-XXXX"""
        today = timezone.now().strftime("%Y%m%d")

        with transaction.atomic():
            last_request = (
                FuelRequest.objects
                .select_for_update()
                .filter(request_number__startswith=f"HSP-FR-{today}")
                .order_by("-request_number")
                .first()
            )

            if last_request:
                last_seq = int(last_request.request_number.split("-")[-1])
                new_seq = last_seq + 1
            else:
                new_seq = 1
            return f"HSP-FR-{today}-{new_seq:04d}"

    def __str__(self):
        return f"{self.driver.email} for {self.request_litres}"
    

class FuelCoupon(BaseModel):
    coupon_code = models.CharField(
        _("coupon code"),
        max_length=50,
        unique=True,
        editable=False
    )
    fuel_request = models.OneToOneField(
        FuelRequest,
        on_delete=models.CASCADE,
        related_name="coupon_fuel_request"
    )
    litres = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    expiry_date = models.DateField()
    status = models.CharField(
        _("status of coupon"),
        max_length=50,
        choices=COUPON_STATUS,
        default="Active"
    )
    issued_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When coupon was generated"
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'expiry_date']),
            models.Index(fields=['coupon_code']),
        ]
    
    def save(self, *args, **kwargs):
        expiry_days = Setting.objects.get(property="couponExpiryDays").value
        if not self.coupon_code:
            self.coupon_code = self.generate_coupon_code()
        if not self.expiry_date:
            self.expiry_date = timezone.now().date() + timedelta(days=int(expiry_days))
        self.litres = self.fuel_request.request_litres
        super().save(*args, **kwargs)
    
    def generate_coupon_code(self):
        return f"HSP-FC-{uuid.uuid4().hex[:6].upper()}"

    def is_valid(self):
        if self.status != "Active":
            return False
        if self.expiry_date < timezone.now().date():
            self.status = "Expired"
            self.save()
            return False
        return True

    def __str__(self):
        return f"{self.coupon_code} - {self.litres}L"
    

class FuelRequestApproval(BaseModel):
    """Model for tracking approvals at different levels L1 & L2"""
    fuel_request = models.OneToOneField(
        FuelRequest,
        on_delete=models.CASCADE,
        related_name="request_approval"
    )
    level = models.CharField(
        _("approval level eg: L1, L2"),
        max_length=50,
        choices=APPROVAL_LEVELS,
        default="L1"
    )
    approver = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fuel_approver"
    )
    action = models.CharField(
        _("approval level eg: approved or rejected"),
        choices=APPROVAL_ACTION,
        default="Pending"
    )
    exceptional = models.IntegerField(
        default=0, 
        choices=[(0, 'No'), (1, 'Yes')], 
        help_text="1 = Yes, 0 = No",
        null=True
    )
    comments = models.TextField(null=True, blank=True)
    approved_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when action was taken"
    )

    class Meta:
        ordering = ['-created_at']
        unique_together = ['fuel_request']
        indexes = [
            models.Index(fields=['fuel_request', 'level']),
            models.Index(fields=['approver', 'action']),
        ]
    
    def save(self, *args, **kwargs):
        if not self.approved_at and self.action in ["Approved"]:
            self.approved_at = timezone.now()
        self.update_request_status()
        super().save(*args, **kwargs)
        
    def update_request_status(self):
        """Update fuel request status based on approval action"""
        request = self.fuel_request

        if self.action == "Rejected":
            request.status = "Rejected"
            request.save()
            return
        
        elif self.action == "Revision Required":
            request.status = "Revision Required"
            request.save()
            return
        
        elif self.action == "Approved":
            if self.level == "L1":
                request.status = "Pending Level 2"
                request.save()
                self.level = "L2"
                return
                # check for budget over ceiling -> set it in the settings table
                
            elif self.level == "L2":
                request.status = "Coupon Generated"
                request.save()
                FuelCoupon.objects.create(fuel_request=request)
                return

    def __str__(self):
        return f"{self.approver.email} approved {self.fuel_request.request_litres}"


class FuelStation(BaseModel):
    name = models.CharField(
        _("name of fuel station"),
        max_length=150
    )
    location = models.CharField(
        _("location of fuel station"),
        max_length=255
    )
    contact_person = models.CharField(
        _("contact person name at fuel station"),
        max_length=150
    )
    phone = models.CharField(
        _("phone of contact person at fuel station"),
        max_length=150
    )

    def __str__(self):
        return f"{self.name} - {self.contact_person}"


class FuelIssue(BaseModel):
    coupon = models.ForeignKey(
        FuelCoupon,
        on_delete=models.CASCADE,
        related_name="fuelissue_coupon"
    )
    station = models.ForeignKey(
        FuelStation,
        on_delete=models.CASCADE,
        related_name="fuelissue_station"
    )
    litres = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    # issued_by = models.ForeignKey(
    #     DriverInfo,
    #     on_delete=models.CASCADE,
    #     related_name="fuelissue_driver"
    # )
    class Meta:
        indexes = [
            models.Index(fields=['coupon']),
        ]
    
    def __str__(self):
        return f"{self.station.name} issued {self.litres}"
    

class FuelReconciliation(BaseModel):
    issue = models.ForeignKey(
        FuelIssue,
        on_delete=models.CASCADE,
        related_name="reconciliation"
    )
    reconciled_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="fuel_reconciliation"
    )
    remarks = models.TextField(null=True, blank=True)
    
    class Meta:
        indexes = [
            models.Index(fields=["issue"]),
            models.Index(fields=["reconciled_by"]),
        ]

    def __str__(self):
        return f"Reconciliation for {self.issue.coupon.coupon_code}"





""""
============================================================
                REPAIRS AND MAINTENANCE SCHEMA
============================================================
"""

REPAIR_REQUEST_STATUS = [
    ("Pending Approval", "Pending Approval"),
    ("Rejected", "Rejected"),
    ("Revision Required", "Revision Required"),
    ("Approved", "Approved"),
    ("Verification Pending", "Verification Pending"),
    ("Payment On Hold", "Payment On Hold"),
    ("Completed", "Completed"),
]

MAINTENANCE_TYPE = [
    ("Scheduled", "Scheduled"),
    ("Unscheduled", "Unscheduled"),
    ("Emergency", "Emergency"),
    ("Preventive", "Preventive"),
]

MJC_STATUS = [
    ("Active", "Active"),
    ("Completed", "Completed"),
    ("Cancelled", "Cancelled"),
]

VERIFICATION_STATUS = [
    ("Pending", "Pending"),
    ("Verified", "Verified"),
    ("Rejected", "Rejected"),
]


class MaintenanceRequest(BaseModel):
    """Model for maintenance requests (MR-01)"""
    request_number = models.CharField(
        max_length=50,
        unique=True,
        editable=False,
        null=True,
        blank=True
    )
    driver = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reported_maintenance_user",
        help_text="Driver who reported the issue"
    )
    bus = models.ForeignKey(
        Bus,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    maintenance_type = models.CharField(
        max_length=20,
        choices=MAINTENANCE_TYPE,
        default="Unscheduled"
    )
    issue = models.CharField(
        _("issue to fix"),
        max_length=255,
        null=True,
        blank=True
    )
    description = models.TextField(
        help_text="Detailed description of the maintenance issue"
    )
    date = models.DateField(null=True, blank=True)
    status = models.CharField(
        _("status of maintenance request"),
        max_length=100,
        choices=REPAIR_REQUEST_STATUS,
        default="Pending Approval"
    )
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['id']),
            models.Index(fields=['status', 'created_at']),
        ]
    
    @staticmethod
    def generate_request_number():
        """Generate unique request number: HSP-MRC-YYYY-XXXX"""
        year = datetime.now().year
        last_request = MaintenanceRequest.objects.filter(
            request_number__startswith=f'HSP-MRC-{year}'
        ).order_by('-request_number').first()
        
        if last_request:
            last_seq = int(last_request.request_number.split('-')[-1])
            new_seq = last_seq + 1
        else:
            new_seq = 1
        
        return f"HSP-MRC-{year}-{new_seq:04d}"
    
    def __str__(self):
        return f"{self.bus.plate_number} - {self.maintenance_type} by {self.driver.email}"


class MaintenanceApproval(BaseModel):
    """Model for maintenance request approvals (MR-02)"""
    maintenance_request = models.ForeignKey(
        MaintenanceRequest,
        on_delete=models.CASCADE,
        related_name="approvals"
    )
    approver = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="maintenance_approvals"
    )
    action = models.CharField(
        _("approval action"),
        max_length=20,
        choices=APPROVAL_ACTION,
        default="Approved"
    )
    remarks = models.TextField(null=True, blank=True)
    approved_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when action was taken"
    )
    
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['maintenance_request', 'action']),
            models.Index(fields=['approver', 'approved_at']),
        ]
    
    def save(self, *args, **kwargs):
        if not self.approved_at and self.action in ["Approved", "Rejected"]:
            self.approved_at = timezone.now()
        # Update maintenance request status based on approval
        self.update_request_status()
        super().save(*args, **kwargs)
        
    
    def update_request_status(self):
        """Update maintenance request status based on approval action (MR-02)"""
        request = self.maintenance_request
        
        if self.action == "Rejected":
            request.status = "Rejected"
            request.save()
            return
        
        elif self.action == "Revision Required":
            request.status = "Revision Required"
            request.save()
            return
        
        elif self.action == "Approved":
            request.status = "Approved"
            if request.request_number is None:
                request.request_number = request.generate_request_number()
            print(f"Number save: {request.request_number}")
            request.save() 
            return       
    
    def __str__(self):
        if self.maintenance_request.request_number:
            return f"{self.maintenance_request.request_number} - {self.action}"
        return f"{self.maintenance_request.bus.plate_number} - {self.maintenance_request.issue}"
    

class MaintenanceJobCard(BaseModel):
    """Model for Maintenance Job Cards - MJC (MR-03)"""
    mjc_code = models.CharField(
        max_length=50,
        unique=True,
        editable=False
    )
    maintenance_request = models.OneToOneField(
        MaintenanceRequest,
        on_delete=models.CASCADE,
        related_name="job_card"
    )
    description = models.TextField(
        help_text="Detailed work to be performed"
    )
    parts_required = models.JSONField(
        default=list,
        help_text="List of parts required for repair"
    )
    authorized_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Authorized cost from approval"
    )
    completion_date = models.DateField(
        null=True,
        blank=True
    )
    status = models.CharField(
        max_length=20,
        choices=MJC_STATUS,
        default="Active"
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['status'])
        ]
    
    def save(self, *args, **kwargs):
        if not self.mjc_code:
            self.mjc_code = self.generate_mjc_code()
            self.maintenance_request.status = "MJC Generated"
        super().save(*args, **kwargs)
    
    def generate_mjc_code(self):
        """Generate unique MJC code: HSP-MJC-XXXX"""
        return f"HSP-MJC-{uuid.uuid4().hex[:6].upper()}"
    
    def complete_work(self):
        """Mark work as completed"""
        self.status = "Completed"
        self.completion_date = timezone.now().date()
        self.maintenance_request.status = "Completed"
        self.save()
    
    # def __str__(self):
    #     return f"{self.mjc_code} - {self.maintenance_request.id}"
    

class MaintenanceInvoice(BaseModel):
    maintenance_request = models.ForeignKey(
        MaintenanceRequest,
        on_delete=models.SET_NULL,
        null=True,
        related_name="invoice"
    )
    total_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Total invoice cost"
    )
    invoice_file = models.FileField(
        upload_to="maintenance/invoices/",
        validators=[validate_file_extension]
    )
    invoice_file_name = models.CharField(max_length=255, editable=False)

    def save(self, *args, **kwargs):
        if self.invoice_file and not self.invoice_file_name:
            base_name = os.path.basename(self.invoice_file.name)
            self.invoice_file_name, _ = os.path.splitext(base_name)
        
        request = self.maintenance_request
        request.status = "Verification Pending"
        request.save()
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.id} - {self.maintenance_request.request_number} - {self.total_cost} by {self.maintenance_request.driver.email}"
    

class MaintenanceVerification(BaseModel):
    """Model for maintenance work verification (MR-05)"""
    invoice = models.ForeignKey(
        MaintenanceInvoice,
        on_delete=models.CASCADE,
        related_name="verification_invoice"
    )
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="maintenance_verifier"
    )
    work_completed = models.BooleanField(
        default=True,
        help_text="Whether all work was completed as specified"
    )
    status = models.CharField(
        max_length=20,
        choices=VERIFICATION_STATUS,
        default="Pending"
    )
    verified_at = models.DateTimeField(
        null=True,
        blank=True
    )
    
    class Meta:
        ordering = ['-created_at']
    
    def save(self, *args, **kwargs):
        if self.status == "Verified" and not self.verified_at:
            self.verified_at = timezone.now()
        self.update_request_status()
        super().save(*args, **kwargs)
        
    # Update maintenance request status
    def update_request_status(self):
        if self.status == "Rejected":
            self.invoice.maintenance_request.status = "Payment On Hold"
            self.invoice.maintenance_request.save()
            return
        
        elif self.status == "Verified":
            self.invoice.maintenance_request.status = "Completed"
            self.invoice.maintenance_request.save()
            self.work_completed = True
            return

    def __str__(self):
        return f"Verification for {self.invoice.maintenance_request.request_number}"

    
