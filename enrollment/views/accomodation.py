from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from enrollment.models import Accomodation, StudentAccomodation
from enrollment.serializers import (AccomodationSerializer,
                                    StudentAccomodationSerializer)


class AccomodationViewSet(viewsets.ModelViewSet):
    queryset = Accomodation.objects.all()
    serializer_class = AccomodationSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]



class StudentAccomodationViewSet(viewsets.ModelViewSet):
    queryset = StudentAccomodation.objects.all()
    serializer_class = StudentAccomodationSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]