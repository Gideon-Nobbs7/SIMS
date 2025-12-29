from django.utils.decorators import method_decorator
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from rbac.decorators import require_role
from transportation.models import Bus
from transportation.serializers import BusSerializer


# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class BusViewSet(viewsets.ModelViewSet):
    queryset = Bus.objects.all()
    serializer_class = BusSerializer
    # permission_classes = [IsAuthenticatedOrReadOnly]