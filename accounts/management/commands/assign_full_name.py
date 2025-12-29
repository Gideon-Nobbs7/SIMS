from django.core.management.base import BaseCommand

from accounts.models import User
from bootstrap.models import SchoolClass
from enrollment.models import Student


class Command(BaseCommand):
    def handle(self, *args, **options):
        self.stdout.write("Updating full names to users with no full names...")
        
        users = User.objects.all()
        students = Student.objects.all()
        p7 = SchoolClass.objects.get(name="Primary Seven (P.7)")
        updated = 0
        # for user in users:
        #     if user.full_name is None:
        #         user.full_name = user.email.split("@")[0]
        #         user.save()
        #         updated += 1
        
        for student in students:
            student.class_applied = p7
            student.save()
            updated += 1
        self.stdout.write(self.style.SUCCESS(f"Updated {updated} students"))

    