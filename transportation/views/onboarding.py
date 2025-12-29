from django.utils.decorators import method_decorator
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from rbac.decorators import require_role
from transportation.models import Onboarding
from transportation.serializers import OnboardingSerializer


# @method_decorator(require_role("Admin", "Driver"), name="dispatch")
class OnboardingViewSet(viewsets.ModelViewSet):
    queryset = Onboarding.objects.all()
    serializer_class = OnboardingSerializer
    # permission_classes = [IsAuthenticatedOrReadOnly]