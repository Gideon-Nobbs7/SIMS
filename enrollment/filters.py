import django_filters

from .models import (ACADEMIC_YEAR_CHOICES, ADMISSION_STATUS, DAY_BOARDING,
                     Admission, Student)


class StudentApplicationFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(
        field_name="admission_id__status",
        choices=ADMISSION_STATUS.choices,
        label="Application Status"
    )
    className = django_filters.CharFilter(
        field_name="class_applied__name",
        label="Class Name"
    )
    day_boarding = django_filters.ChoiceFilter(
        field_name="day_boarding",
        choices=DAY_BOARDING.choices,
        label="Day/Boarding"
    )
    acadyr = django_filters.ChoiceFilter(
        field_name="current_acadyr",
        choices=ACADEMIC_YEAR_CHOICES,
        label="Day/Boarding"
    )

    class Meta:
        model = Student
        fields = {
            "gender": ["exact"],
            "nationality": ["exact"],
        }


class AdmissionFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(
        field_name="status",
        choices=ADMISSION_STATUS.choices,
        label="Admission Status"
    )

    class Meta:
        model = Admission
        fields = {} # Added to prevent any errors