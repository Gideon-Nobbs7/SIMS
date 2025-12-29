from rest_framework import viewsets

from enrollment.models import Term
from enrollment.serializers import TermSerializer


class TermViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing Terms

    list: Get all terms
    retrieve: Get a specific term by ID
    """
    queryset = Term.objects.all().order_by('id')
    serializer_class = TermSerializer
