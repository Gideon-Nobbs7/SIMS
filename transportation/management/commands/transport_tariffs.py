"""
Django Management Command to Import Transport Routes and Tariffs
File: management/commands/import_transport_tariffs.py

Usage: python manage.py import_transport_tariffs
"""

import random
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count

from transportation.models import Route, TransportTariff, TransportType


class Command(BaseCommand):
    help = 'Import transport routes and tariffs from predefined data'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting transport tariff import...'))
        
        # Data structure based on Excel file
        # Each entry is now a route with its one-way and two-way fares
        # Format: (route_name, one_way_fare, two_way_fare)
        routes_data = [
            ('Agenda', 350000, 400000),
            ('Banda', 350000, 400000),
            ('Bbutto', 370000, 440000),
            ('Bukasa', 360000, 460000),
            ('Bulindo', 380000, 450000),
            ('Buwaate', 370000, 450000),
            ('Bweyogerere', 370000, 440000),
            ('E-Club', 300000, 300000),
            ('Jinja Misindye', 340000, 440000),
            ('Kamuli & Beyond', 310000, 330000),
            ('Kamuli Trading Centre', 300000, 300000),
            ('Kigoowa', 350000, 400000),
            ('Kimbejja', 350000, 400000),
            ('Kimwanyi', 410000, 500000),
            ('Kinawataka', 360000, 430000),
            ('Kira', 360000, 420000),
            ('Kireka', 350000, 400000),
            ('Kirinya-Kito', 370000, 440000),
            ('Kirunda-Mbaata', 350000, 400000),
            ('Kisaasi', 350000, 400000),
            ('Kiti-Kifumba', 390000, 450000),
            ('Kitukutwe', 410000, 500000),
            ('Kitukutwe-St. Mary’s', 420000, 520000),
            ('Kiwanga', 380000, 480000),
            ('Kiwatule', 330000, 370000),
            ('Kiwologoma', 410000, 500000),
            ('Kkungu', 370000, 450000),
            ('Kulambiro', 380000, 450000),
            ('Kulambiro-Jomayi', 380000, 480000),
            ('Kyaliwajjala', 350000, 400000),
            ('Kyambogo', 350000, 400000),
            ('Kyanja', 360000, 430000),
            ('Mbalwa', 360000, 430000),
            ('Nabusugwe', 420000, 500000),
            ('Nabwojjo', 350000, 400000),
            ('Najjera', 350000, 400000),
            ('Nakagere-Bukerere', 420000, 520000),
            ('Nakwero - Canaan Estates 2', 500000, 600000),
            ('Nakwero Police-Canaan Estate 1', 500000, 570000),
            ('Namataba', 370000, 440000),
            ('Namilyango', 410000, 500000),
            ('Namugongo', 340000, 410000),
            ('Namwezi', 410000, 500000),
            ('Nsasa', 380000, 450000),
            ('Ntinda', 350000, 400000),
            ('Seeta', 410000, 500000),
            ('Shimon T.T.C', 420000, 500000),
            ('Sonde', 390000, 450000),
            ('Tuba', 380000, 450000),
        ]


        try:
            with transaction.atomic():
                # Get or create transport types

                duplicates = (
                    TransportTariff.objects
                    .values('route', 'transport_type')
                    .annotate(c=Count('id'))
                    .filter(c__gt=1)
                )

                for dup in duplicates:
                    tariffs = TransportTariff.objects.filter(
                        route=dup['route'],
                        transport_type=dup['transport_type']
                    ).order_by('id')

                    # keep the first, delete the rest
                    tariffs.exclude(id=tariffs.first().id).delete()

                    
                one_way_type, _ = TransportType.objects.get_or_create(
                    name='One Way',
                )
                two_way_type, _ = TransportType.objects.get_or_create(
                    name='Both Ways',
                )

                self.stdout.write(self.style.SUCCESS('Transport types created/retrieved\n'))

                routes_created = 0
                routes_updated = 0
                tariffs_created = 0
                tariffs_updated = 0

                tariffs = TransportTariff.objects.filter(route__isnull=True)
                for tariff in tariffs:
                    tariff.delete()
                    self.stdout.write(f'Null route deleted successfully')
                    

                # Process each route
                for index, (route_name, one_way_fare, two_way_fare) in enumerate(routes_data, start=1):
                    # Create or update Route
                    route, created = Route.objects.update_or_create(
                        name=route_name,
                        defaults={
                            'description': f'Transport route to {route_name}',
                            'latitude': self._generate_latitude(),
                            'longitude': self._generate_longitude(),
                            'distance_km': Decimal(index * 8.5)  # Incremental distance
                        }
                    )
                    
                    if created:
                        routes_created += 1
                        action = 'Created'
                        style = self.style.SUCCESS
                    else:
                        routes_updated += 1
                        action = 'Updated'
                        style = self.style.WARNING
                    
                    self.stdout.write(
                        style(f'{action} route: {route_name}')
                    )

                    # Create or update One Way Tariff
                    one_way_tariff, created = TransportTariff.objects.update_or_create(
                        transport_type=one_way_type,
                        route=route,
                        defaults={'tariff': Decimal(one_way_fare)}
                    )
                    
                    if created:
                        tariffs_created += 1
                    else:
                        tariffs_updated += 1
                    
                    self.stdout.write(f'  One Way Tariff: UGX {one_way_fare:,}')

                    # Create or update Two Way Tariff
                    two_way_tariff, created = TransportTariff.objects.update_or_create(
                        transport_type=two_way_type,
                        route=route,
                        defaults={'tariff': Decimal(two_way_fare)}
                    )
                    
                    if created:
                        tariffs_created += 1
                    else:
                        tariffs_updated += 1
                    
                    self.stdout.write(f'  Two Way Tariff: UGX {two_way_fare:,}\n')

                self.stdout.write(
                    self.style.SUCCESS('✅ Successfully imported all transport data!')
                )
                
                # Print summary
                self.stdout.write('\n' + '='*60)
                self.stdout.write(self.style.SUCCESS('IMPORT SUMMARY'))
                self.stdout.write('='*60)
                self.stdout.write(f'Routes created: {routes_created}')
                self.stdout.write(f'Routes updated: {routes_updated}')
                self.stdout.write(f'Total routes: {Route.objects.count()}')
                self.stdout.write('-'*60)
                self.stdout.write(f'Tariffs created: {tariffs_created}')
                self.stdout.write(f'Tariffs updated: {tariffs_updated}')
                self.stdout.write(f'Total tariffs: {TransportTariff.objects.count()}')
                self.stdout.write('='*60)

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ Error importing data: {str(e)}')
            )
            import traceback
            self.stdout.write(traceback.format_exc())
            raise

    def _generate_latitude(self):
        """Generate random latitude within Uganda's approximate bounds"""
        # Uganda latitude range: approximately -1.5 to 4.2
        return Decimal(str(round(random.uniform(0.0, 2.5), 5)))

    def _generate_longitude(self):
        """Generate random longitude within Uganda's approximate bounds"""
        # Uganda longitude range: approximately 29.5 to 35.0
        return Decimal(str(round(random.uniform(30.0, 33.5), 5)))