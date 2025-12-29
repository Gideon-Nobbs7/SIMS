"""
Django Management Command to Fix Invalid Tariff Values
File: management/commands/fix_invalid_tariffs.py

Usage: python manage.py fix_invalid_tariffs
"""

from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand
from django.db import connection, transaction

from transportation.models import TransportTariff


class Command(BaseCommand):
    help = 'Fix invalid tariff decimal values in the database'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be fixed without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(self.style.WARNING('🔍 DRY RUN MODE - No changes will be made'))
        
        self.stdout.write(self.style.SUCCESS('Checking for invalid tariff values...'))
        
        fixed_count = 0
        error_count = 0
        total_count = 0
        
        try:
            # Get all tariffs
            all_tariffs = TransportTariff.objects.all()
            total_count = all_tariffs.count()
            
            self.stdout.write(f'Found {total_count} tariff records to check...\n')
            
            with transaction.atomic():
                for tariff_obj in all_tariffs:
                    try:
                        # Try to access the tariff value directly from database
                        tariff_value = tariff_obj.tariff
                        
                        # Check if it's None
                        if tariff_value is None:
                            self.stdout.write(
                                self.style.WARNING(
                                    f'  Record ID {tariff_obj.id}: tariff is NULL'
                                )
                            )
                            if not dry_run:
                                tariff_obj.tariff = Decimal('0.00')
                                tariff_obj.save(update_fields=['tariff'])
                            fixed_count += 1
                            continue
                        
                        # Try to convert to Decimal
                        try:
                            decimal_value = Decimal(str(tariff_value))
                            
                            # Check if value is too large for the field
                            if decimal_value > Decimal('9999999999.99'):
                                self.stdout.write(
                                    self.style.WARNING(
                                        f'  Record ID {tariff_obj.id}: value too large ({decimal_value})'
                                    )
                                )
                                if not dry_run:
                                    tariff_obj.tariff = Decimal('999999.99')
                                    tariff_obj.save(update_fields=['tariff'])
                                fixed_count += 1
                            elif decimal_value < 0:
                                self.stdout.write(
                                    self.style.WARNING(
                                        f'  Record ID {tariff_obj.id}: negative value ({decimal_value})'
                                    )
                                )
                                if not dry_run:
                                    tariff_obj.tariff = Decimal('0.00')
                                    tariff_obj.save(update_fields=['tariff'])
                                fixed_count += 1
                            
                        except (InvalidOperation, ValueError) as e:
                            self.stdout.write(
                                self.style.ERROR(
                                    f'  Record ID {tariff_obj.id}: Invalid decimal value - {e}'
                                )
                            )
                            if not dry_run:
                                tariff_obj.tariff = Decimal('0.00')
                                tariff_obj.save(update_fields=['tariff'])
                            fixed_count += 1
                            
                    except Exception as e:
                        self.stdout.write(
                            self.style.ERROR(
                                f'  Record ID {tariff_obj.id}: Unexpected error - {str(e)}'
                            )
                        )
                        error_count += 1
                
                if dry_run:
                    self.stdout.write(
                        self.style.WARNING('\n⚠️  DRY RUN - No changes were saved')
                    )
                    # Rollback transaction in dry run
                    transaction.set_rollback(True)
            
            # Print summary
            self.stdout.write('\n' + '='*60)
            self.stdout.write(self.style.SUCCESS('SUMMARY'))
            self.stdout.write('='*60)
            self.stdout.write(f'Total records checked: {total_count}')
            self.stdout.write(f'Records that needed fixing: {fixed_count}')
            self.stdout.write(f'Records with errors: {error_count}')
            self.stdout.write(f'Clean records: {total_count - fixed_count - error_count}')
            
            if not dry_run and fixed_count > 0:
                self.stdout.write(
                    self.style.SUCCESS(f'\n✅ Successfully fixed {fixed_count} tariff records!')
                )
            elif dry_run and fixed_count > 0:
                self.stdout.write(
                    self.style.WARNING(
                        f'\n💡 Run without --dry-run to fix {fixed_count} records'
                    )
                )
            else:
                self.stdout.write(
                    self.style.SUCCESS('\n✅ All tariff records are valid!')
                )
            
            self.stdout.write('='*60)
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'\n❌ Fatal error: {str(e)}')
            )
            raise


class Command2(BaseCommand):
    """Alternative approach: Direct SQL fix"""
    help = 'Fix invalid tariffs using direct SQL'
    
    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Running SQL fix for invalid tariffs...'))
        
        with connection.cursor() as cursor:
            # Update NULL values to 0
            cursor.execute("""
                UPDATE transportation_transporttariff 
                SET tariff = 0.00 
                WHERE tariff IS NULL
            """)
            null_count = cursor.rowcount
            
            self.stdout.write(f'Fixed {null_count} NULL tariff values')
            
            # Check for any other invalid formats
            cursor.execute("""
                SELECT id, tariff 
                FROM transportation_transporttariff 
                WHERE tariff < 0 OR tariff > 9999999999.99
            """)
            
            invalid_rows = cursor.fetchall()
            if invalid_rows:
                self.stdout.write(
                    self.style.WARNING(
                        f'Found {len(invalid_rows)} records with out-of-range values:'
                    )
                )
                for row_id, tariff_val in invalid_rows:
                    self.stdout.write(f'  ID {row_id}: {tariff_val}')
                
                # Fix out of range values
                cursor.execute("""
                    UPDATE transportation_transporttariff 
                    SET tariff = 999999.99 
                    WHERE tariff > 9999999999.99
                """)
                
                cursor.execute("""
                    UPDATE transportation_transporttariff 
                    SET tariff = 0.00 
                    WHERE tariff < 0
                """)
                
                self.stdout.write(
                    self.style.SUCCESS(f'✅ Fixed {len(invalid_rows)} out-of-range values')
                )
            else:
                self.stdout.write(
                    self.style.SUCCESS('✅ No out-of-range values found')
                )