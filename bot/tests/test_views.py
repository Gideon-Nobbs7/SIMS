"""
BOT Module Test Suite

Comprehensive tests for BOT (Beginning of Term) Clearance system:
- Category, Item, Brand, Size Variant management
- Requirement Templates and Items
- Clearance Assignments
- Portal selection workflow
- Warehouse operations (pickup lists, distribution)
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from bootstrap.models import SchoolClass
from bot.models import (BotBrand, BotCategory, BotClearanceAssignment,
                        BotClearanceSelection, BotDistribution, BotItem,
                        BotPickupList, BotRequirementItem,
                        BotRequirementTemplate, BotSizeVariant)
from enrollment.models import Admission, Student, Term

User = get_user_model()


class BotCategoryViewSetTests(TestCase):
    """Test BOT Category ViewSet"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='admin',
            email='admin@test.com',
            password='testpass123',
            first_name='Admin',
            last_name='User'
        )
        self.client.force_authenticate(user=self.user)

        self.category = BotCategory.objects.create(
            name='Uniforms',
            code='UNI',
            description='School uniforms',
            display_order=1,
            is_active=1
        )

    def test_list_categories(self):
        """Test listing BOT categories"""
        url = reverse('bot_category-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['name'], 'Uniforms')

    def test_create_category(self):
        """Test creating a new category"""
        url = reverse('bot_category-list')
        data = {
            'name': 'Stationery',
            'code': 'STAT',
            'description': 'School stationery',
            'display_order': 2,
            'is_active': 1
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(BotCategory.objects.count(), 2)
        self.assertEqual(response.data['name'], 'Stationery')

    def test_filter_categories_by_active(self):
        """Test filtering categories by active status"""
        BotCategory.objects.create(name='Inactive', code='INA', is_active=0)
        url = reverse('bot_category-list') + '?is_active=1'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)


class BotItemViewSetTests(TestCase):
    """Test BOT Item ViewSet"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='admin',
            email='admin@test.com',
            password='testpass123',
            first_name='Admin',
            last_name='User'
        )
        self.client.force_authenticate(user=self.user)

        self.category = BotCategory.objects.create(
            name='Uniforms',
            code='UNI',
            is_active=1
        )

        self.item = BotItem.objects.create(
            category=self.category,
            name='School Shirt',
            code='SHIRT-001',
            item_type='Required',
            has_size=True,
            has_brands=True,
            is_active=1
        )

    def test_list_items(self):
        """Test listing BOT items"""
        url = reverse('bot_item-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['name'], 'School Shirt')

    def test_create_item(self):
        """Test creating a new item"""
        url = reverse('bot_item-list')
        data = {
            'category': self.category.id,
            'name': 'School Trousers',
            'code': 'TROU-001',
            'item_type': 'Required',
            'has_size': True,
            'has_brands': True,
            'is_active': 1
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(BotItem.objects.count(), 2)

    def test_retrieve_item_with_brands_and_sizes(self):
        """Test retrieving item details with brands and sizes"""
        # Create brand and size
        BotBrand.objects.create(
            bot_item=self.item,
            name='Premium Brand',
            code='PREM',
            price=Decimal('1500.00'),
            is_active=1
        )
        BotSizeVariant.objects.create(
            bot_item=self.item,
            size_name='Medium',
            size_code='M',
            is_active=1
        )

        url = reverse('bot_item-detail', kwargs={'pk': self.item.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('brands', response.data)
        self.assertIn('size_variants', response.data)
        self.assertEqual(len(response.data['brands']), 1)
        self.assertEqual(len(response.data['size_variants']), 1)


class BotBrandViewSetTests(TestCase):
    """Test BOT Brand ViewSet"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='admin',
            email='admin@test.com',
            password='testpass123',
            first_name='Admin',
            last_name='User'
        )
        self.client.force_authenticate(user=self.user)

        self.category = BotCategory.objects.create(name='Uniforms', code='UNI', is_active=1)
        self.item = BotItem.objects.create(
            category=self.category,
            name='School Shirt',
            code='SHIRT-001',
            has_brands=True,
            is_active=1
        )

        self.brand = BotBrand.objects.create(
            bot_item=self.item,
            name='Standard',
            code='STD',
            price=Decimal('1000.00'),
            stock_quantity=50,
            is_active=1
        )

    def test_update_stock(self):
        """Test updating brand stock quantity"""
        url = reverse('bot_brand-update-stock', kwargs={'pk': self.brand.id})
        data = {'quantity': 75}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.brand.refresh_from_db()
        self.assertEqual(self.brand.stock_quantity, 75)


class BotRequirementTemplateViewSetTests(TestCase):
    """Test BOT Requirement Template ViewSet"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='admin',
            email='admin@test.com',
            password='testpass123',
            first_name='Admin',
            last_name='User'
        )
        self.client.force_authenticate(user=self.user)

        # Create school structure
        self.school_class = SchoolClass.objects.create(name='Form 1')
        self.term = Term.objects.create(name='Term 1 2025')

        self.template = BotRequirementTemplate.objects.create(
            name='Form 1 Term 1 Requirements',
            school_class=self.school_class,
            term=self.term,
            acadyr='2025/2026',
            boarding_type='Both',
            gender='Both',
            is_active=1
        )

    def test_list_templates(self):
        """Test listing requirement templates"""
        url = reverse('bot_requirement_template-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_create_template_with_items(self):
        """Test creating template and adding requirement items"""
        # Create category and item
        category = BotCategory.objects.create(name='Uniforms', code='UNI', is_active=1)
        item = BotItem.objects.create(
            category=category,
            name='School Shirt',
            code='SHIRT-001',
            is_active=1
        )

        # Create template
        url = reverse('bot_requirement_template-list')
        data = {
            'name': 'Form 2 Requirements',
            'school_class': self.school_class.id,
            'term': self.term.id,
            'acadyr': '2025/2026',
            'boarding_type': 'Both',
            'gender': 'Both',
            'is_active': 1
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        # Add requirement item
        template_id = response.data['id']
        item_url = reverse('bot_requirement_item-list')
        item_data = {
            'requirement_template': template_id,
            'bot_item': item.id,
            'quantity': 2,
            'is_mandatory': True
        }
        item_response = self.client.post(item_url, item_data)
        self.assertEqual(item_response.status_code, status.HTTP_201_CREATED)


class BotClearanceAssignmentViewSetTests(TestCase):
    """Test BOT Clearance Assignment ViewSet"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='admin',
            email='admin@test.com',
            password='testpass123',
            first_name='Admin',
            last_name='User'
        )
        self.client.force_authenticate(user=self.user)

        # Create school structure
        self.school_class = SchoolClass.objects.create(name='Form 1')
        self.term = Term.objects.create(name='Term 1 2025')

        # Create student
        self.admission = Admission.objects.create(user=self.user)
        self.student = Student.objects.create(
            admission_id=self.admission,
            first_name='John',
            last_name='Doe',
            dob='2010-01-01',
            gender='Male',
            spc='HS-SPC-2025-0001',
            class_applied=self.school_class,
            current_term=self.term
        )

        # Create template
        self.template = BotRequirementTemplate.objects.create(
            name='Form 1 Requirements',
            school_class=self.school_class,
            term=self.term,
            acadyr='2025/2026',
            is_active=1
        )

    def test_create_clearance_assignment(self):
        """Test creating a clearance assignment"""
        url = reverse('bot_clearance_assignment-list')
        data = {
            'student': self.student.spc,
            'requirement_template': self.template.id,
            'term': self.term.id,
            'acadyr': '2025/2026',
            'assigned_by': self.user.id,
            'payment_deadline': '2025-01-15',
            'pickup_deadline': '2025-01-20'
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('botpc', response.data)
        self.assertTrue(response.data['botpc'].startswith('HS-BOTPC-'))

    def test_bulk_create_assignments(self):
        """Test bulk creating assignments for multiple students"""
        # Create another student
        admission2 = Admission.objects.create(user=self.user)
        student2 = Student.objects.create(
            admission_id=admission2,
            first_name='Jane',
            last_name='Smith',
            dob='2010-02-01',
            gender='Female',
            spc='HS-SPC-2025-0002',
            class_applied=self.school_class,
            current_term=self.term
        )

        url = reverse('bot_clearance_assignment-bulk-create')
        data = {
            'student_spcs': [self.student.spc, student2.spc],
            'requirement_template': self.template.id,
            'term': self.term.id,
            'acadyr': '2025/2026',
            'payment_deadline': '2025-01-15',
            'pickup_deadline': '2025-01-20'
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['created_count'], 2)


class BotPortalViewsTests(TestCase):
    """Test BOT Portal Views (parent/student interface)"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='parent',
            email='parent@test.com',
            password='testpass123',
            first_name='Parent',
            last_name='User'
        )
        self.client.force_authenticate(user=self.user)

        # Create school structure
        self.school_class = SchoolClass.objects.create(name='Form 1')
        self.term = Term.objects.create(name='Term 1 2025')

        # Create student
        self.admission = Admission.objects.create(user=self.user)
        self.student = Student.objects.create(
            admission_id=self.admission,
            first_name='John',
            last_name='Doe',
            dob='2010-01-01',
            gender='Male',
            spc='HS-SPC-2025-0001',
            class_applied=self.school_class,
            current_term=self.term
        )

        # Create template
        self.template = BotRequirementTemplate.objects.create(
            name='Form 1 Requirements',
            school_class=self.school_class,
            term=self.term,
            acadyr='2025/2026',
            is_active=1
        )

        # Create clearance assignment
        self.assignment = BotClearanceAssignment.objects.create(
            student_id=self.student.spc,
            requirement_template=self.template,
            term=self.term,
            acadyr='2025/2026',
            assigned_by=self.user,
            status='Pending Selection'
        )

        # Create item, brand for selection
        self.category = BotCategory.objects.create(name='Uniforms', code='UNI', is_active=1)
        self.item = BotItem.objects.create(
            category=self.category,
            name='School Shirt',
            code='SHIRT-001',
            has_size=True,
            has_brands=True,
            is_active=1
        )
        self.brand = BotBrand.objects.create(
            bot_item=self.item,
            name='Standard',
            code='STD',
            price=Decimal('1000.00'),
            is_available=True,
            is_active=1
        )
        self.size = BotSizeVariant.objects.create(
            bot_item=self.item,
            size_name='Medium',
            size_code='M',
            is_active=1
        )

    def test_get_clearance_by_spc(self):
        """Test getting clearance assignment by SPC"""
        url = reverse('bot_portal_clearance') + f'?spc={self.student.spc}'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['botpc'], self.assignment.botpc)

    def test_get_clearance_by_botpc(self):
        """Test getting clearance assignment by BOTPC"""
        url = reverse('bot_portal_clearance') + f'?botpc={self.assignment.botpc}'
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['student_spc'], self.student.spc)

    def test_submit_selections(self):
        """Test submitting item selections"""
        url = reverse('bot_portal_selection')
        data = {
            'botpc': self.assignment.botpc,
            'selections': [
                {
                    'bot_item': self.item.id,
                    'bot_brand': self.brand.id,
                    'size_variant': self.size.id,
                    'quantity': 2
                }
            ]
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], 'Selections saved successfully')

        # Verify assignment updated
        self.assignment.refresh_from_db()
        self.assertEqual(self.assignment.status, 'Items Selected')
        self.assertEqual(self.assignment.total_amount, Decimal('2000.00'))

    def test_update_selections(self):
        """Test updating existing selections"""
        # Create initial selection
        BotClearanceSelection.objects.create(
            clearance_assignment=self.assignment,
            bot_item=self.item,
            bot_brand=self.brand,
            size_variant=self.size,
            quantity=1,
            unit_price=self.brand.price,
            status='Selected'
        )

        # Update with new selection
        url = reverse('bot_portal_selection')
        data = {
            'botpc': self.assignment.botpc,
            'selections': [
                {
                    'bot_item': self.item.id,
                    'bot_brand': self.brand.id,
                    'size_variant': self.size.id,
                    'quantity': 3
                }
            ]
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify old selection deleted and new created
        selections = BotClearanceSelection.objects.filter(clearance_assignment=self.assignment)
        self.assertEqual(selections.count(), 1)
        self.assertEqual(selections.first().quantity, 3)


class BotWarehouseViewsTests(TestCase):
    """Test BOT Warehouse Views"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='warehouse',
            email='warehouse@test.com',
            password='testpass123',
            first_name='Warehouse',
            last_name='Staff'
        )
        self.client.force_authenticate(user=self.user)

        # Create school structure
        self.school_class = SchoolClass.objects.create(name='Form 1')
        self.term = Term.objects.create(name='Term 1 2025')

        # Create student
        self.admission = Admission.objects.create(user=self.user)
        self.student = Student.objects.create(
            admission_id=self.admission,
            first_name='John',
            last_name='Doe',
            dob='2010-01-01',
            gender='Male',
            spc='HS-SPC-2025-0001',
            class_applied=self.school_class,
            current_term=self.term
        )

        # Create template and assignment
        self.template = BotRequirementTemplate.objects.create(
            name='Form 1 Requirements',
            school_class=self.school_class,
            term=self.term,
            acadyr='2025/2026',
            is_active=1
        )

        self.assignment = BotClearanceAssignment.objects.create(
            student_id=self.student.spc,
            requirement_template=self.template,
            term=self.term,
            acadyr='2025/2026',
            status='Paid',
            total_amount=Decimal('1000.00'),
            amount_paid=Decimal('1000.00')
        )

        # Create item and selection
        self.category = BotCategory.objects.create(name='Uniforms', code='UNI', is_active=1)
        self.item = BotItem.objects.create(
            category=self.category,
            name='School Shirt',
            code='SHIRT-001',
            is_active=1
        )
        self.brand = BotBrand.objects.create(
            bot_item=self.item,
            name='Standard',
            code='STD',
            price=Decimal('1000.00'),
            is_active=1
        )
        self.selection = BotClearanceSelection.objects.create(
            clearance_assignment=self.assignment,
            bot_item=self.item,
            bot_brand=self.brand,
            quantity=1,
            unit_price=self.brand.price,
            status='Paid'
        )

    def test_create_pickup_list(self):
        """Test creating a pickup list"""
        url = reverse('bot_pickup_list-list')
        data = {
            'clearance_assignment': self.assignment.id,
            'generated_by': self.user.id,
            'pickup_date': '2025-01-25'
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('list_number', response.data)
        self.assertTrue(response.data['list_number'].startswith('PKL-'))

        # Verify distribution items auto-created
        pickup_list = BotPickupList.objects.get(id=response.data['id'])
        self.assertEqual(pickup_list.distributions.count(), 1)

        # Verify assignment status updated
        self.assignment.refresh_from_db()
        self.assertEqual(self.assignment.status, 'Ready for Pickup')

    def test_mark_pickup_list_prepared(self):
        """Test marking pickup list as prepared"""
        # Create pickup list
        pickup_list = BotPickupList.objects.create(
            clearance_assignment=self.assignment,
            generated_by=self.user,
            status='Pending'
        )
        BotDistribution.objects.create(
            pickup_list=pickup_list,
            clearance_selection=self.selection,
            quantity_prepared=1,
            status='Pending'
        )

        url = reverse('bot_pickup_list-mark-prepared', kwargs={'pk': pickup_list.id})
        data = {'notes': 'All items packed'}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        pickup_list.refresh_from_db()
        self.assertEqual(pickup_list.status, 'Ready')
        self.assertIsNotNone(pickup_list.prepared_at)

    def test_mark_distribution_collected(self):
        """Test marking distribution item as collected"""
        # Create pickup list and distribution
        pickup_list = BotPickupList.objects.create(
            clearance_assignment=self.assignment,
            generated_by=self.user,
            status='Ready'
        )
        distribution = BotDistribution.objects.create(
            pickup_list=pickup_list,
            clearance_selection=self.selection,
            quantity_prepared=1,
            status='Prepared'
        )

        url = reverse('bot_distribution-mark-collected', kwargs={'pk': distribution.id})
        data = {
            'quantity_collected': 1,
            'collected_by': 'John Doe Parent',
            'notes': 'Collected successfully'
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        distribution.refresh_from_db()
        self.assertEqual(distribution.status, 'Collected')
        self.assertEqual(distribution.quantity_collected, 1)
        self.assertIsNotNone(distribution.collection_date)

        # Verify pickup list and assignment status updated
        pickup_list.refresh_from_db()
        self.assertEqual(pickup_list.status, 'Completed')

        self.assignment.refresh_from_db()
        # After all items collected, status should be "Fully Collected" not "Cleared"
        self.assertEqual(self.assignment.status, 'Fully Collected')
        
        # Now verify the item to reach "Cleared" status
        url_verify = reverse('bot_distribution-verify', kwargs={'pk': distribution.id})
        verify_data = {'discrepancy': False}
        verify_response = self.client.post(url_verify, verify_data, format='json')
        self.assertEqual(verify_response.status_code, status.HTTP_200_OK)
        
        # After verification, status should be "Cleared"
        self.assignment.refresh_from_db()
        self.assertEqual(self.assignment.status, 'Cleared')

    def test_verify_distribution(self):
        """Test verifying collected distribution"""
        pickup_list = BotPickupList.objects.create(
            clearance_assignment=self.assignment,
            generated_by=self.user,
            status='Ready'
        )
        distribution = BotDistribution.objects.create(
            pickup_list=pickup_list,
            clearance_selection=self.selection,
            quantity_prepared=1,
            quantity_collected=1,
            status='Collected'
        )

        url = reverse('bot_distribution-verify', kwargs={'pk': distribution.id})
        data = {
            'discrepancy': False
        }
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        distribution.refresh_from_db()
        self.assertTrue(distribution.verified)
        self.assertEqual(distribution.status, 'Verified')
