from django.core.management.base import BaseCommand

from bootstrap.models import (ADMISSION_STATUS, KlassStatusTransition,
                              NormalStatusTransition, SchoolClass)


class Command(BaseCommand):
    help = "Import class admission status transitions from predefined data"

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS("Starting class status transition import...")
        )

        # Predefined transition data
        # Class Status Transition for exceptional classes like Baby, Middle, Top Class
        klass_transitions_data = [
            # Baby Class
            ("Baby Class", ADMISSION_STATUS.DRAFT, ADMISSION_STATUS.SUBMITTED),
            ("Baby Class", ADMISSION_STATUS.SUBMITTED, ADMISSION_STATUS.DRAFT),
            ("Baby Class", ADMISSION_STATUS.SUBMITTED, ADMISSION_STATUS.VERIFIED),
            ("Baby Class", ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.SUBMITTED),
            ("Baby Class", ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.ADMITTED),
            ("Baby Class", ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.REJECTED),

            # Middle Class
            ("Middle Class", ADMISSION_STATUS.DRAFT, ADMISSION_STATUS.SUBMITTED),
            ("Middle Class", ADMISSION_STATUS.SUBMITTED, ADMISSION_STATUS.DRAFT),
            ("Middle Class", ADMISSION_STATUS.SUBMITTED, ADMISSION_STATUS.VERIFIED),
            ("Middle Class", ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.SUBMITTED),
            ("Middle Class", ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.ADMITTED),
            ("Middle Class", ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.REJECTED),

            # Top Class
            ("Top Class", ADMISSION_STATUS.DRAFT, ADMISSION_STATUS.SUBMITTED),
            ("Top Class", ADMISSION_STATUS.SUBMITTED, ADMISSION_STATUS.DRAFT),
            ("Top Class", ADMISSION_STATUS.SUBMITTED, ADMISSION_STATUS.VERIFIED),
            ("Top Class", ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.SUBMITTED),
            ("Top Class", ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.ADMITTED),
            ("Top Class", ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.REJECTED),
        ]
        
        normal_status_transition = [
            # Status Transition for the rest of the classes except Baby, Middle, Top Class
            (ADMISSION_STATUS.DRAFT, ADMISSION_STATUS.SUBMITTED),
            (ADMISSION_STATUS.SUBMITTED, ADMISSION_STATUS.DRAFT),
            (ADMISSION_STATUS.SUBMITTED, ADMISSION_STATUS.VERIFIED),
            (ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.SUBMITTED),
            (ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.INTERVIEW),
            (ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.REJECTED),
            (ADMISSION_STATUS.INTERVIEW, ADMISSION_STATUS.ADMITTED),
            (ADMISSION_STATUS.INTERVIEW, ADMISSION_STATUS.REJECTED),
            (ADMISSION_STATUS.INTERVIEW, ADMISSION_STATUS.VERIFIED),
        ]

        created_count = 0

        for klass_name, current_status, can_change_to in klass_transitions_data:
            klass = SchoolClass.objects.get(name=klass_name)

            if not klass:
                self.stdout.write(
                    self.style.WARNING(
                        f"Skipping '{klass_name}' — class not found."
                    )
                )
                continue

            transition, created = KlassStatusTransition.objects.get_or_create(
                klass=klass,
                current_status=current_status,
                can_change_to=can_change_to,
            )

            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created: {klass_name} | {current_status} → {can_change_to}"
                    )
                )
            else:
                self.stdout.write(
                    self.style.NOTICE(
                        f"Exists: {klass_name} | {current_status} → {can_change_to}"
                    )
                )
        self.stdout.write(
            self.style.SUCCESS(
                f"Import completed. {created_count} klass status transition(s) created."
            )
        )

        for current_status, can_change_to in normal_status_transition:

            status, created = NormalStatusTransition.objects.get_or_create(
                current_status=current_status,
                can_change_to=can_change_to,
            )

            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created:{current_status} → {can_change_to}"
                    )
                )
            else:
                self.stdout.write(
                    self.style.NOTICE(
                        f"Exists:{current_status} → {can_change_to}"
                    )
                )
        self.stdout.write(
            self.style.SUCCESS(
                f"Import completed. {created_count} normal status transition(s) created."
            )
        )
