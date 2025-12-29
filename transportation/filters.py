import django_filters

from .models import *


class DriverInfoFilter(django_filters.FilterSet):
    status = django_filters.CharFilter(lookup_expr="iexact")

    class Meta:
        model = DriverInfo
        fields = ["status"]


class DriverBusRouteFilter(django_filters.FilterSet):
    driver_id = django_filters.NumberFilter(field_name="driver__id")
    route_id = django_filters.NumberFilter(field_name="route__id")

    class Meta:
        model = DriverBusRoute
        fields = ["route_id"]


class RouteFilter(django_filters.FilterSet):
    name = django_filters.CharFilter(lookup_expr="iexact")

    class Meta:
        model = Route
        fields = ["name"]

# class BusStopFilter(django_filters.FilterSet):
#     name = django_filters.CharFilter(lookup_expr="iexact")
#     route_id = django_filters.NumberFilter(field_name="route__id")

#     class Meta:
#         model = BusStop
#         fields = ["route_id", "name"]


class TripFilter(django_filters.FilterSet):
    date = django_filters.DateFilter()
    trip_type = django_filters.CharFilter(lookup_expr="iexact")
    status = django_filters.CharFilter(lookup_expr="iexact")

    class Meta:
        model = Trip
        fields = ["date", "trip_type", "status"]


class OnboardingFilter(django_filters.FilterSet):
    action = django_filters.CharFilter(lookup_expr="iexact")
    trip_id = django_filters.NumberFilter()
    student_id = django_filters.NumberFilter()

    class Meta:
        model = Onboarding
        fields = ["action", "trip_id", "student_id"]


class GPSFilter(django_filters.FilterSet):
    trip_id = django_filters.NumberFilter(field_name="trip__id")
    class Meta:
        model = GPSTracking
        fields = ["trip_id"]
