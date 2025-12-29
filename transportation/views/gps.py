from django.utils.decorators import method_decorator
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from rbac.decorators import require_role
from transportation.models import GPSTracking
from transportation.serializers import GPSTrackingSerializer


# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class GPSTrackingViewSet(viewsets.ModelViewSet):
    queryset = GPSTracking.objects.all()
    serializer_class = GPSTrackingSerializer
    # permission_classes = [IsAuthenticatedOrReadOnly]