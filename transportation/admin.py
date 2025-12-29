from django.contrib import admin

from .models import *

# Register models
admin.site.register(Bus)
# admin.site.register(BusStop)
admin.site.register(DriverInfo)
admin.site.register(DriverBusRoute)
admin.site.register(FuelCoupon)
admin.site.register(FuelIssue)
admin.site.register(FuelRequest)
admin.site.register(FuelRequestApproval)
admin.site.register(FuelReconciliation)
admin.site.register(GPSTracking)
admin.site.register(MaintenanceApproval)
admin.site.register(MaintenanceInvoice)
admin.site.register(MaintenanceJobCard)
admin.site.register(MaintenanceRequest)
admin.site.register(MaintenanceVerification)
admin.site.register(Onboarding)
admin.site.register(Route)
admin.site.register(StudentTransportBooking)
admin.site.register(TransportTariff)
admin.site.register(TransportType)
admin.site.register(Trip)
