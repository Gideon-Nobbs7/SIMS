from django.core.management.base import BaseCommand
from bootstrap.models import Stream



class Command(BaseCommand):
    help = "Load and normalize school class streams"

    def handle(self, *args, **options):

        STREAMS = [
            "Red",
            "Blue",
            "Green",
            "Yellow",
            "Orange",
            "Pink",
            "Cinnamon",
            "Emerald",
            "Jasmine",
            "Violet",
            "Marble",
        ]

        created_count = 0

        for stream in STREAMS:
            name = stream.strip()
            obj, created = Stream.objects.get_or_create(name=name)

            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f"Created stream: {name}")
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f"Stream already exists: {name}")
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"\nCompleted. {created_count} new stream(s) added."
            )
        )