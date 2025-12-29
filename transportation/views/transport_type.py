from django.utils.decorators import method_decorator
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from rbac.decorators import require_role
from transportation.models import TransportType
from transportation.serializers import TransportTypeSerializer


# @method_decorator(require_role("Admin"), name="dispatch")
class TransportTypeViewSet(viewsets.ModelViewSet):
    queryset = TransportType.objects.all()
    serializer_class = TransportTypeSerializer
    # permission_classes = [IsAuthenticatedOrReadOnly]