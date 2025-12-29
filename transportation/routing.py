from django.urls import path, re_path

from . import consumers, monitor_consumer

websocket_urlpatterns = [
    # re_path(r'ws/trip/(?P<trip_id>[^/]+)/$', consumers.GPSTrackingConsumer.as_asgi()),
    # re_path(r'ws/trip-status/(?P<trip_id>[^/]+)/$', consumers.TripStatusConsumer.as_asgi()),
    path('ws/trip/<int:trip_id>/', consumers.GPSTrackingConsumer.as_asgi()),
    path('ws/trips/monitor/', monitor_consumer.TripMonitorConsumer.as_asgi()),
]