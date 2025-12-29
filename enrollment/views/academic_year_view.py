from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from enrollment.models import ACADEMIC_YEAR_CHOICES, AcademicYear
from enrollment.serializers import AcademicYearSerializer


class AcademicYearViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for managing academic years

    list: Get all academic years from database
    choices: Get all available academic year choices (from ACADEMIC_YEAR_CHOICES)
    current: Get the current academic year (is_current=1)
    """
    queryset = AcademicYear.objects.all().order_by('-acadyr')
    serializer_class = AcademicYearSerializer

    @action(detail=False, methods=['get'])
    def choices(self, request):
        """
        Return all available academic year choices from ACADEMIC_YEAR_CHOICES
        This is useful for dropdowns where we want to show all possible years
        """
        choices = [{'value': choice[0], 'label': choice[1]} for choice in ACADEMIC_YEAR_CHOICES]
        return Response(choices)

    @action(detail=False, methods=['get'])
    def current(self, request):
        """
        Get the current academic year (is_current=1)
        """
        try:
            current_year = AcademicYear.objects.get(is_current=1)
            serializer = self.get_serializer(current_year)
            return Response(serializer.data)
        except AcademicYear.DoesNotExist:
            return Response({'detail': 'No current academic year set'}, status=404)
