from django.urls import include, path
from rest_framework.routers import DefaultRouter

from transportation.views import (booktransport, bus, busstop, driver, fuel,
                                  gps, onboarding, repairs, route,
                                  transport_tariff, transport_type,
                                  websocket_swagger)

router = DefaultRouter(trailing_slash=False)

router.register("bus", bus.BusViewSet, basename="bus")
# router.register("busstop", busstop.BusStopViewSet, basename="bus_stop")
router.register("drivers", driver.DriverInfoViewSet, basename="driver_info")
router.register("drivertrip", driver.DriverTripViewSet, basename="driver_trip")
router.register("driverbusroute", driver.DriverBusRouteViewSet, basename="driver_trip")
router.register("gps", gps.GPSTrackingViewSet, basename="gps")
router.register("onboard", onboarding.OnboardingViewSet, basename="onboarding")
router.register("route", route.RouteViewSet, basename="route")
router.register("tariff", transport_tariff.TransportTariffViewSet, basename="transport_tariff")
router.register("transporttype", transport_type.TransportTypeViewSet, basename="transport_type")


"""FUEL MANAGEMENT URL"""
router.register("fuel-requests", fuel.FuelRequestViewSet, basename="fuel_request")
router.register("process-fuel-requests", fuel.FuelRequestApprovalViewSet, basename="fuel_approval")
router.register("fuel-coupons", fuel.FuelCouponViewSet, basename="fuel_coupons")


"""REPAIRS MANAGEMENT URL"""
router.register("repair-requests", repairs.MaintenanceRequestViewSet, basename="repair_request")
router.register("process-repair-requests", repairs.MaintenanceApprovalViewSet, basename="repair_approval")
router.register("repair-verify", repairs.MaintenanceVerificationViewSet, basename="repair_verification")


urlpatterns = [
    path("book", booktransport.BookTransport.as_view(), name="book"),
    path("book/me", booktransport.MyBookTransport.as_view(), name="my_book_transports"),
    path("book/routes", booktransport.StudentTransportRouteView.as_view(), name="book_routes"),
    path("book/routes/trip/<int:trip_id>", booktransport.StudentTransportTripView.as_view(), name="book_trips"),
    path("fuel-coupons/redeem", fuel.FuelCouponRedeemView.as_view(), name="redeem_fuel_coupon"),
    path("repair-invoice", repairs.MaintenanceInvoiceView.as_view(), name="repair_invoice"),
    path("repair-invoice/<int:maintenanceRequestID>", repairs.MaintenanceInvoiceView.as_view(), name="repair_invoice_request_id"),
    path("repair-invoice-delete/<int:id>", repairs.DeleteMaintenanceInvoice.as_view(), name="repair_invoice_delete"),
    path("ws/trip/<int:trip_id>/", 
         websocket_swagger.WebSocketDocumentationView.trip_tracking_docs, 
         name="websocket_driver_trip_docs"),

    path("", include(router.urls)),
    
]