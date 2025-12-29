from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User
from bootstrap.models import Department
from finance.models import (
    BudgetLineItem, DepartmentalBudget, PayrollDeductionType,
    PayrollLineItem, Requisition, RequisitionItem, StaffPayroll
)


class DepartmentTests(TestCase):
    """Test suite for Department API"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_superuser(
            username="admin",
            email='admin@test.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)

    def test_create_department(self):
        """Test creating a department"""
        data = {
            'name': 'Science Department',
            'code': 'SCI',
            'description': 'Science subjects department',
            'isActive': True
        }
        response = self.client.post('/finance/departments', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], 'Science Department')
        self.assertEqual(response.data['code'], 'SCI')

    def test_list_departments(self):
        """Test listing departments"""
        Department.objects.create(name='Science', code='SCI', is_active=True)
        Department.objects.create(name='Languages', code='LANG', is_active=True)

        response = self.client.get('/finance/departments')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_filter_departments_by_active(self):
        """Test filtering departments by active status"""
        Department.objects.create(name='Science', code='SCI', is_active=True)
        Department.objects.create(name='Inactive Dept', code='INACT', is_active=False)

        response = self.client.get('/finance/departments?is_active=true')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['code'], 'SCI')

    def test_update_department(self):
        """Test updating a department"""
        dept = Department.objects.create(name='Science', code='SCI', is_active=True)

        data = {
            'name': 'Updated Science Dept',
            'code': 'SCI',
            'isActive': True
        }
        response = self.client.put(f'/finance/departments/{dept.id}', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['name'], 'Updated Science Dept')


class DepartmentalBudgetTests(TestCase):
    """Test suite for Departmental Budget API"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_superuser(
            username="admin",
            email='admin@test.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)

        self.department = Department.objects.create(
            name='Science Department',
            code='SCI',
            is_active=True
        )

    def test_create_budget(self):
        """Test creating a departmental budget"""
        data = {
            'departmentId': self.department.id,
            'fiscalYear': '2025',
            'acadyr': '2025/2026',
            'totalAmount': '10000000.00',
            'status': 'Draft',
            'notes': 'Annual budget for science department'
        }
        response = self.client.post('/finance/budgets', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['departmentName'], 'Science Department')
        self.assertEqual(response.data['fiscalYear'], '2025')
        self.assertEqual(Decimal(response.data['totalAmount']), Decimal('10000000.00'))

    def test_list_budgets(self):
        """Test listing budgets"""
        DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            status='Draft'
        )

        response = self.client.get('/finance/budgets')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_budget_submit(self):
        """Test submitting a budget for approval"""
        budget = DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            status='Draft'
        )

        response = self.client.post(f'/finance/budgets/{budget.id}/submit')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        budget.refresh_from_db()
        self.assertEqual(budget.status, 'Submitted')

    def test_budget_approve(self):
        """Test approving a budget"""
        budget = DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            status='Submitted'
        )

        response = self.client.post(f'/finance/budgets/{budget.id}/approve')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        budget.refresh_from_db()
        self.assertEqual(budget.status, 'Approved')
        self.assertEqual(budget.approved_by, self.user)
        self.assertIsNotNone(budget.approved_at)

    def test_budget_activate(self):
        """Test activating a budget"""
        budget = DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            status='Approved'
        )

        response = self.client.post(f'/finance/budgets/{budget.id}/activate')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        budget.refresh_from_db()
        self.assertEqual(budget.status, 'Active')

    def test_cannot_approve_draft_budget(self):
        """Test that draft budget cannot be approved directly"""
        budget = DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            status='Draft'
        )

        response = self.client.post(f'/finance/budgets/{budget.id}/approve')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_add_line_items(self):
        """Test adding line items to budget"""
        budget = DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            status='Draft'
        )

        data = [
            {'category': 'Supplies', 'description': 'Lab supplies', 'allocatedAmount': '500000.00'},
            {'category': 'Equipment', 'description': 'Lab equipment', 'allocatedAmount': '3000000.00'}
        ]

        response = self.client.post(
            f'/finance/budgets/{budget.id}/add_line_items',
            data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(response.data['lineItems']), 2)

        # Verify line items were created
        self.assertEqual(BudgetLineItem.objects.filter(budget=budget).count(), 2)

    def test_budget_statistics(self):
        """Test getting budget statistics"""
        budget = DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            amount_spent=Decimal('2000000.00'),
            status='Active'
        )

        response = self.client.get('/finance/budgets/statistics?fiscal_year=2025')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['totalBudgets'], 1)
        self.assertEqual(Decimal(response.data['totalAllocated']), Decimal('10000000.00'))
        self.assertEqual(Decimal(response.data['totalSpent']), Decimal('2000000.00'))

    def test_budget_available_balance(self):
        """Test budget available balance calculation"""
        budget = DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            amount_spent=Decimal('2000000.00'),
            amount_committed=Decimal('1000000.00'),
            status='Active'
        )

        self.assertEqual(budget.available_balance, Decimal('7000000.00'))
        self.assertEqual(budget.utilization_percentage, 20.0)


class RequisitionTests(TestCase):
    """Test suite for Requisition API"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_superuser(
            username="admin",
            email='admin@test.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)

        self.department = Department.objects.create(
            name='Science Department',
            code='SCI',
            is_active=True
        )
        self.budget = DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            status='Active'
        )

    def test_create_requisition(self):
        """Test creating a requisition with items"""
        data = {
            'departmentId': self.department.id,
            'budgetId': self.budget.id,
            'title': 'Lab Equipment Purchase',
            'description': 'New microscopes for biology lab',
            'justification': 'Old equipment is outdated and needs replacement',
            'priority': 'High',
            'neededByDate': '2025-06-30',
            'items': [
                {
                    'itemName': 'Microscope',
                    'description': 'Digital microscope with camera',
                    'quantity': 10,
                    'unit': 'pieces',
                    'estimatedUnitPrice': '150000.00'
                },
                {
                    'itemName': 'Slides',
                    'description': 'Glass slides pack of 100',
                    'quantity': 20,
                    'unit': 'packs',
                    'estimatedUnitPrice': '5000.00'
                }
            ]
        }

        response = self.client.post('/finance/requisitions', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('REQ-', response.data['requisitionNumber'])
        self.assertEqual(response.data['departmentName'], 'Science Department')
        self.assertEqual(response.data['status'], 'Draft')
        self.assertEqual(Decimal(response.data['totalAmount']), Decimal('1600000.00'))
        self.assertEqual(len(response.data['items']), 2)

    def test_list_requisitions(self):
        """Test listing requisitions"""
        requisition = Requisition.objects.create(
            department=self.department,
            requested_by=self.user,
            title='Test Requisition',
            justification='Test justification',
            status='Draft'
        )

        response = self.client.get('/finance/requisitions')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)

    def test_requisition_submit(self):
        """Test submitting a requisition"""
        requisition = Requisition.objects.create(
            department=self.department,
            requested_by=self.user,
            title='Test Requisition',
            justification='Test justification',
            total_amount=Decimal('100000.00'),
            status='Draft'
        )

        response = self.client.post(f'/finance/requisitions/{requisition.id}/submit')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        requisition.refresh_from_db()
        self.assertEqual(requisition.status, 'Submitted')

    def test_requisition_hod_approval(self):
        """Test HoD approval of requisition"""
        requisition = Requisition.objects.create(
            department=self.department,
            requested_by=self.user,
            title='Test Requisition',
            justification='Test justification',
            total_amount=Decimal('100000.00'),
            status='Submitted'
        )

        data = {'action': 'approve', 'notes': 'Approved by HoD'}
        response = self.client.post(
            f'/finance/requisitions/{requisition.id}/hod_approval',
            data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        requisition.refresh_from_db()
        self.assertEqual(requisition.status, 'HoD Approved')
        self.assertEqual(requisition.hod_approved_by, self.user)

    def test_requisition_hod_rejection(self):
        """Test HoD rejection of requisition"""
        requisition = Requisition.objects.create(
            department=self.department,
            requested_by=self.user,
            title='Test Requisition',
            justification='Test justification',
            total_amount=Decimal('100000.00'),
            status='Submitted'
        )

        data = {'action': 'reject', 'rejectionReason': 'Budget constraints'}
        response = self.client.post(
            f'/finance/requisitions/{requisition.id}/hod_approval',
            data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        requisition.refresh_from_db()
        self.assertEqual(requisition.status, 'HoD Rejected')
        self.assertEqual(requisition.hod_rejection_reason, 'Budget constraints')

    def test_requisition_finance_approval(self):
        """Test Finance approval of requisition"""
        requisition = Requisition.objects.create(
            department=self.department,
            budget=self.budget,
            requested_by=self.user,
            title='Test Requisition',
            justification='Test justification',
            total_amount=Decimal('100000.00'),
            status='HoD Approved'
        )

        data = {'action': 'approve'}
        response = self.client.post(
            f'/finance/requisitions/{requisition.id}/finance_approval',
            data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        requisition.refresh_from_db()
        self.assertEqual(requisition.status, 'Finance Approved')

        # Check budget committed amount increased
        self.budget.refresh_from_db()
        self.assertEqual(self.budget.amount_committed, Decimal('100000.00'))

    def test_requisition_fulfill(self):
        """Test fulfilling a requisition"""
        requisition = Requisition.objects.create(
            department=self.department,
            budget=self.budget,
            requested_by=self.user,
            title='Test Requisition',
            justification='Test justification',
            total_amount=Decimal('100000.00'),
            status='Finance Approved'
        )
        self.budget.amount_committed = Decimal('100000.00')
        self.budget.save()

        response = self.client.post(f'/finance/requisitions/{requisition.id}/fulfill')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        requisition.refresh_from_db()
        self.assertEqual(requisition.status, 'Fulfilled')
        self.assertIsNotNone(requisition.fulfilled_at)

        # Check budget: committed moved to spent
        self.budget.refresh_from_db()
        self.assertEqual(self.budget.amount_committed, Decimal('0.00'))
        self.assertEqual(self.budget.amount_spent, Decimal('100000.00'))

    def test_requisition_cancel(self):
        """Test cancelling a requisition"""
        requisition = Requisition.objects.create(
            department=self.department,
            budget=self.budget,
            requested_by=self.user,
            title='Test Requisition',
            justification='Test justification',
            total_amount=Decimal('100000.00'),
            status='Finance Approved'
        )
        self.budget.amount_committed = Decimal('100000.00')
        self.budget.save()

        response = self.client.post(f'/finance/requisitions/{requisition.id}/cancel')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        requisition.refresh_from_db()
        self.assertEqual(requisition.status, 'Cancelled')

        # Check budget: committed released
        self.budget.refresh_from_db()
        self.assertEqual(self.budget.amount_committed, Decimal('0.00'))

    def test_requisition_statistics(self):
        """Test getting requisition statistics"""
        Requisition.objects.create(
            department=self.department,
            requested_by=self.user,
            title='Test 1',
            justification='Test',
            total_amount=Decimal('100000.00'),
            status='Submitted'
        )
        Requisition.objects.create(
            department=self.department,
            requested_by=self.user,
            title='Test 2',
            justification='Test',
            total_amount=Decimal('200000.00'),
            status='HoD Approved'
        )

        response = self.client.get('/finance/requisitions/statistics')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['totalRequisitions'], 2)
        self.assertEqual(Decimal(response.data['totalAmount']), Decimal('300000.00'))
        self.assertEqual(Decimal(response.data['pendingApprovalAmount']), Decimal('300000.00'))


class PayrollDeductionTypeTests(TestCase):
    """Test suite for Payroll Deduction Type API"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_superuser(
            username="admin",
            email='admin@test.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)

    def test_create_deduction_type(self):
        """Test creating a deduction type"""
        data = {
            'name': 'NSSF',
            'code': 'NSSF',
            'itemType': 'Deduction',
            'defaultAmount': '100000.00',
            'isPercentage': False,
            'isMandatory': True,
            'isActive': True,
            'description': 'National Social Security Fund'
        }
        response = self.client.post('/finance/payroll/deduction-types', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], 'NSSF')
        self.assertEqual(response.data['itemType'], 'Deduction')

    def test_create_percentage_deduction(self):
        """Test creating a percentage-based deduction"""
        data = {
            'name': 'PAYE',
            'code': 'PAYE',
            'itemType': 'Deduction',
            'isPercentage': True,
            'percentageValue': '30.00',
            'isMandatory': True,
            'isActive': True,
            'description': 'Pay As You Earn tax'
        }
        response = self.client.post('/finance/payroll/deduction-types', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['isPercentage'])
        self.assertEqual(Decimal(response.data['percentageValue']), Decimal('30.00'))

    def test_create_allowance_type(self):
        """Test creating an allowance type"""
        data = {
            'name': 'Housing Allowance',
            'code': 'HOUSING',
            'itemType': 'Allowance',
            'defaultAmount': '500000.00',
            'isPercentage': False,
            'isMandatory': False,
            'isActive': True
        }
        response = self.client.post('/finance/payroll/deduction-types', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['itemType'], 'Allowance')

    def test_list_deduction_types(self):
        """Test listing deduction types"""
        PayrollDeductionType.objects.create(name='NSSF', code='NSSF', item_type='Deduction')
        PayrollDeductionType.objects.create(name='Housing', code='HOUSING', item_type='Allowance')

        response = self.client.get('/finance/payroll/deduction-types')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_get_mandatory_deductions(self):
        """Test getting mandatory deductions"""
        PayrollDeductionType.objects.create(
            name='NSSF', code='NSSF', item_type='Deduction',
            is_mandatory=True, is_active=True
        )
        PayrollDeductionType.objects.create(
            name='Housing', code='HOUSING', item_type='Allowance',
            is_mandatory=False, is_active=True
        )

        response = self.client.get('/finance/payroll/deduction-types/mandatory')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['code'], 'NSSF')


class StaffPayrollTests(TestCase):
    """Test suite for Staff Payroll API"""

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            username="admin",
            email='admin@test.com',
            password='testpass123'
        )
        self.staff = User.objects.create_user(
            username="teacher",
            email='teacher@test.com',
            password='testpass123',
            full_name='John Teacher',
            is_staff=True
        )
        self.client.force_authenticate(user=self.admin)

        self.department = Department.objects.create(
            name='Science Department',
            code='SCI',
            is_active=True
        )

    def test_create_payroll(self):
        """Test creating a payroll record"""
        data = {
            'staffId': self.staff.id,
            'departmentId': self.department.id,
            'payrollMonth': '2025-01-01',
            'basicSalary': '2000000.00',
            'notes': 'January 2025 salary',
            'lineItems': [
                {
                    'itemType': 'Allowance',
                    'name': 'Housing',
                    'amount': '500000.00'
                },
                {
                    'itemType': 'Deduction',
                    'name': 'NSSF',
                    'amount': '100000.00'
                }
            ]
        }

        response = self.client.post('/finance/payroll', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['staffName'], 'John Teacher')
        self.assertEqual(Decimal(response.data['basicSalary']), Decimal('2000000.00'))
        self.assertEqual(Decimal(response.data['totalAllowances']), Decimal('500000.00'))
        self.assertEqual(Decimal(response.data['totalDeductions']), Decimal('100000.00'))
        self.assertEqual(Decimal(response.data['grossSalary']), Decimal('2500000.00'))
        self.assertEqual(Decimal(response.data['netSalary']), Decimal('2400000.00'))
        self.assertEqual(response.data['status'], 'Draft')

    def test_list_payrolls(self):
        """Test listing payrolls"""
        StaffPayroll.objects.create(
            staff=self.staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            status='Draft'
        )

        response = self.client.get('/finance/payroll')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)

    def test_filter_payrolls_by_month(self):
        """Test filtering payrolls by month"""
        StaffPayroll.objects.create(
            staff=self.staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            status='Draft'
        )
        StaffPayroll.objects.create(
            staff=self.admin,
            department=self.department,
            payroll_month='2025-02-01',
            basic_salary=Decimal('2500000.00'),
            status='Draft'
        )

        response = self.client.get('/finance/payroll?payroll_month=2025-01-01')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_payroll_submit(self):
        """Test submitting a payroll"""
        payroll = StaffPayroll.objects.create(
            staff=self.staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            status='Draft'
        )

        response = self.client.post(f'/finance/payroll/{payroll.id}/submit')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        payroll.refresh_from_db()
        self.assertEqual(payroll.status, 'Pending Approval')

    def test_payroll_approve(self):
        """Test approving a payroll"""
        payroll = StaffPayroll.objects.create(
            staff=self.staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            status='Pending Approval'
        )

        data = {'notes': 'Approved for January'}
        response = self.client.post(f'/finance/payroll/{payroll.id}/approve', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        payroll.refresh_from_db()
        self.assertEqual(payroll.status, 'Approved')
        self.assertEqual(payroll.approved_by, self.admin)
        self.assertIsNotNone(payroll.approved_at)

    def test_payroll_mark_paid(self):
        """Test marking payroll as paid"""
        payroll = StaffPayroll.objects.create(
            staff=self.staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            status='Approved'
        )

        data = {
            'paymentReference': 'TRF-2025-001',
            'notes': 'Bank transfer completed'
        }
        response = self.client.post(f'/finance/payroll/{payroll.id}/mark_paid', data, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        payroll.refresh_from_db()
        self.assertEqual(payroll.status, 'Paid')
        self.assertEqual(payroll.payment_reference, 'TRF-2025-001')
        self.assertIsNotNone(payroll.paid_at)

    def test_add_line_item(self):
        """Test adding a line item to payroll"""
        payroll = StaffPayroll.objects.create(
            staff=self.staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            status='Draft'
        )

        data = {
            'itemType': 'Allowance',
            'name': 'Transport',
            'amount': '200000.00'
        }
        response = self.client.post(
            f'/finance/payroll/{payroll.id}/add_line_item',
            data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['name'], 'Transport')

        payroll.refresh_from_db()
        self.assertEqual(payroll.total_allowances, Decimal('200000.00'))

    def test_payroll_statistics(self):
        """Test getting payroll statistics"""
        payroll = StaffPayroll.objects.create(
            staff=self.staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            total_allowances=Decimal('500000.00'),
            total_deductions=Decimal('100000.00'),
            status='Paid'
        )
        payroll.save()  # Trigger gross/net calculation

        response = self.client.get('/finance/payroll/statistics?payroll_month=2025-01-01')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['totalRecords'], 1)
        self.assertEqual(Decimal(response.data['totalBasicSalary']), Decimal('2000000.00'))

    def test_payroll_summary_report(self):
        """Test getting payroll summary report"""
        payroll = StaffPayroll.objects.create(
            staff=self.staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            total_allowances=Decimal('500000.00'),
            total_deductions=Decimal('100000.00'),
            status='Paid'
        )
        payroll.save()

        response = self.client.get('/finance/payroll/summary_report?payroll_month=2025-01-01')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('month', response.data)
        self.assertIn('departmentBreakdown', response.data)
        self.assertEqual(response.data['employeeCount'], 1)

    def test_cannot_modify_paid_payroll(self):
        """Test that paid payroll cannot be modified"""
        payroll = StaffPayroll.objects.create(
            staff=self.staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            status='Paid'
        )

        data = {
            'itemType': 'Allowance',
            'name': 'Bonus',
            'amount': '100000.00'
        }
        response = self.client.post(
            f'/finance/payroll/{payroll.id}/add_line_item',
            data,
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class FinancialReportsTests(TestCase):
    """Test suite for Financial Reports API"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_superuser(
            username="admin",
            email='admin@test.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)

        self.department = Department.objects.create(
            name='Science Department',
            code='SCI',
            is_active=True
        )

    def test_financial_dashboard(self):
        """Test getting financial dashboard data"""
        response = self.client.get('/finance/reports/dashboard')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('revenue', response.data)
        self.assertIn('budget', response.data)
        self.assertIn('payroll', response.data)
        self.assertIn('requisitions', response.data)

    def test_budget_vs_actual_report(self):
        """Test budget vs actual report"""
        DepartmentalBudget.objects.create(
            department=self.department,
            fiscal_year='2025',
            acadyr='2025/2026',
            total_amount=Decimal('10000000.00'),
            amount_spent=Decimal('3000000.00'),
            status='Active'
        )

        response = self.client.get('/finance/reports/budget-vs-actual?fiscal_year=2025')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('departments', response.data)
        self.assertIn('summary', response.data)
        self.assertEqual(len(response.data['departments']), 1)
        self.assertEqual(
            response.data['departments'][0]['departmentName'],
            'Science Department'
        )

    def test_budget_vs_actual_requires_fiscal_year(self):
        """Test that budget vs actual report requires fiscal_year parameter"""
        response = self.client.get('/finance/reports/budget-vs-actual')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_revenue_report(self):
        """Test revenue report"""
        response = self.client.get('/finance/reports/revenue?acadyr=2025/2026')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('totalCollected', response.data)
        self.assertIn('byPaymentMethod', response.data)
        self.assertIn('monthlyTrend', response.data)
        self.assertIn('feeBreakdown', response.data)

    def test_payroll_report(self):
        """Test payroll report"""
        staff = User.objects.create_user(
            username="teacher",
            email='teacher@test.com',
            password='test'
        )
        payroll = StaffPayroll.objects.create(
            staff=staff,
            department=self.department,
            payroll_month='2025-01-01',
            basic_salary=Decimal('2000000.00'),
            status='Paid'
        )
        payroll.save()

        response = self.client.get('/finance/reports/payroll?year=2025')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('summary', response.data)
        self.assertIn('monthly', response.data)
        self.assertIn('byDepartment', response.data)

    def test_expenditure_report(self):
        """Test expenditure report"""
        Requisition.objects.create(
            department=self.department,
            requested_by=self.user,
            title='Test Requisition',
            justification='Test',
            total_amount=Decimal('500000.00'),
            status='Fulfilled',
            fulfilled_at=timezone.now()
        )

        response = self.client.get('/finance/reports/expenditure?fiscal_year=2025')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('summary', response.data)
        self.assertIn('byStatus', response.data)
        self.assertIn('byDepartment', response.data)
        self.assertIn('monthlyFulfilled', response.data)
