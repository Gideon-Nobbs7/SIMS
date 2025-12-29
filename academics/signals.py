from decimal import Decimal

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import CapacityDashboard, StudentClassAssignment, SubjectTeacher

# @receiver(post_save, sender=StudentClassAssignment)
# @receiver(post_delete, sender=StudentClassAssignment)
# def update_capacity(sender, instance, **kwargs):
#     class_list = instance.class_list
#     total_students = StudentClassAssignment.objects.filter(class_list=class_list).count()
#     total_teachers = SubjectTeacher.objects.filter(class_list=class_list).count()

#     percentage = (
#         (Decimal(total_students) / Decimal(class_list.capacity)) * Decimal('100')
#         if class_list.capacity > 0 else Decimal('0')
#     )

#     CapacityDashboard.objects.update_or_create(
#         class_list=class_list,
#         defaults={
#             'total_students': total_students,
#             'total_teachers': total_teachers,
#             'student_capacity_percentage': percentage
#         },
#     )
