from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from rbac.decorators import require_role
from transportation.models import TransportTariff
from transportation.serializers import TransportTariffSerializer


# @method_decorator(require_role("Admin"), name="dispatch")
class TransportTariffViewSet(viewsets.ModelViewSet):
    queryset = TransportTariff.objects.all()
    serializer_class = TransportTariffSerializer
    # permission_classes = [IsAuthenticatedOrReadOnly]

    # def initial(self, request, *args, **kwargs):
    #     check = require_role("Admin")(lambda req, *a, **kw: None)
    #     resp = check(request)

    #     if resp is not None:
    #         # If decorator returned a response, block access
    #         if isinstance(resp, JsonResponse):
    #             raise PermissionDenied(resp.content)
        
    #     return super().initial(request, *args, **kwargs)