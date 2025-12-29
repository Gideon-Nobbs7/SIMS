import django_filters

from .models import TeacherContentMaterial


class StudentApplicationFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(
        field_name="admission_id__status",
        choices=TeacherContentMaterial.STATUS_CHOICES,
        label="Teaching material Status"
    )

    class_name = django_filters.ChoiceFilter(
        field_name="teacher_class.class_list.school_class",
        label="Teacher assigned class"
    )

    class Meta:
        model = TeacherContentMaterial
        fields = {}