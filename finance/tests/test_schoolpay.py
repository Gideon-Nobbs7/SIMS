"""
SchoolPay Payment Gateway Tests

Tests for SchoolPay payment integration including student registration,
transaction sync, and payment initiation.
"""

from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User
from bootstrap.models import SchoolClass
from enrollment.models import Admission, Student, Term
from finance.models import (FeeStructure, FeeType, Payment, PaymentAllocation,
                            PaymentGatewayTransaction, StudentFeeAssignment)


class SchoolPayStudentRegistrationTests(TestCase):
    """Test suite for SchoolPay student registration"""

    def setUp(self):
        self.client = APIClient()

        # Create test data
        self.school_class = SchoolClass.objects.create(name='Primary 1')
        self.term = Term.objects.create(name='Term 1')

        self.parent_user = User.objects.create_user(
            username="parent",
            email='parent@test.com',
            password='testpass123'
        )

        # Authenticate client
        self.client.force_authenticate(user=self.parent_user)

        self.admission = Admission.objects.create(
            user=self.parent_user,
            status='ADMITTED',
            acadyr='2025/2026',
            application_code='APP-2025-001'
        )
        self.student = Student.objects.create(
            admission_id=self.admission,
            first_name='John',
            last_name='Doe',
            dob='2015-01-01',
            gender='Male',
            class_applied=self.school_class,
            current_acadyr='2025/2026',
            current_term=self.term,
            schoolpay_registered=False
        )

    @patch('finance.utils.schoolpay.schoolpay_api.register_student')
    def test_register_student_success(self, mock_register):
        """Test registering student to SchoolPay successfully"""
        # Mock SchoolPay response
        mock_register.return_value = {
            'paymentCode': '1006300189',
            'studentName': 'John Doe',
            'returnCode': 0,
            'returnMessage': 'Success'
        }

        response = self.client.post(
            f'/finance/schoolpay/register-student/{self.student.id}',
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['spc'], '1006300189')
        self.assertEqual(response.data['studentName'], 'John Doe')
        self.assertFalse(response.data['alreadyRegistered'])

        # Verify student updated
        self.student.refresh_from_db()
        self.assertEqual(self.student.spc, '1006300189')
        self.assertTrue(self.student.schoolpay_registered)
        self.assertIsNotNone(self.student.schoolpay_registered_at)
        self.assertEqual(self.student.schoolpay_external_code, 'APP-2025-001')

    def test_register_already_registered_student(self):
        """Test registering student that's already registered"""
        # Pre-register student
        self.student.spc = '1006300189'
        self.student.schoolpay_registered = True
        self.student.schoolpay_registered_at = timezone.now()
        self.student.save()

        response = self.client.post(
            f'/finance/schoolpay/register-student/{self.student.id}',
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['alreadyRegistered'])
        self.assertEqual(response.data['spc'], '1006300189')

    @patch('finance.utils.schoolpay.schoolpay_api.register_student')
    def test_register_student_api_error(self, mock_register):
        """Test handling SchoolPay API error"""
        from finance.utils.schoolpay import SchoolPayError
        mock_register.side_effect = SchoolPayError('API connection failed')

        response = self.client.post(
            f'/finance/schoolpay/register-student/{self.student.id}',
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('SchoolPay registration failed', response.data['error'])

        # Verify error saved to student record
        self.student.refresh_from_db()
        self.assertFalse(self.student.schoolpay_registered)
        self.assertIsNotNone(self.student.schoolpay_registration_error)

    def test_register_nonexistent_student(self):
        """Test registering student that doesn't exist"""
        response = self.client.post(
            '/finance/schoolpay/register-student/99999',
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn('error', response.data)


class SchoolPayBulkRegistrationTests(TestCase):
    """Test suite for SchoolPay bulk registration"""

    def setUp(self):
        self.client = APIClient()

        self.school_class = SchoolClass.objects.create(name='Primary 1')
        self.term = Term.objects.create(name='Term 1')

        # Create test user for authentication
        test_user = User.objects.create_user(
            username="testuser",
            email='testuser@test.com',
            password='testpass123'
        )
        # Authenticate client
        self.client.force_authenticate(user=test_user)

        # Create multiple students
        self.students = []
        for i in range(3):
            user = User.objects.create_user(
                username=f"parent{i}",
                email=f'parent{i}@test.com',
                password='testpass123'
            )
            admission = Admission.objects.create(
                user=user,
                status='ADMITTED',
                acadyr='2025/2026',
                application_code=f'APP-2025-{i:03d}'
            )
            student = Student.objects.create(
                admission_id=admission,
                first_name=f'Student{i}',
                last_name='Test',
                dob='2015-01-01',
                gender='Male',
                class_applied=self.school_class,
                current_acadyr='2025/2026',
                current_term=self.term,
                schoolpay_registered=False
            )
            self.students.append(student)

    @patch('finance.utils.schoolpay.schoolpay_api.register_student')
    def test_bulk_register_success(self, mock_register):
        """Test bulk registration of students"""
        # Mock SchoolPay response
        def register_side_effect(student):
            return {
                'paymentCode': f'100630{student.id:04d}',
                'studentName': student.get_full_name(),
                'returnCode': 0,
                'returnMessage': 'Success'
            }

        mock_register.side_effect = register_side_effect

        response = self.client.post(
            '/finance/schoolpay/bulk-register-students',
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['totalStudents'], 3)
        self.assertEqual(response.data['successful'], 3)
        self.assertEqual(response.data['failed'], 0)

        # Verify all students registered
        for student in self.students:
            student.refresh_from_db()
            self.assertTrue(student.schoolpay_registered)
            self.assertIsNotNone(student.spc)

    @patch('finance.utils.schoolpay.schoolpay_api.register_student')
    def test_bulk_register_with_class_filter(self, mock_register):
        """Test bulk registration with class filter"""
        # Mock to return unique payment codes for each student
        def register_side_effect(student):
            return {
                'paymentCode': f'200630{student.id:04d}',
                'studentName': student.get_full_name(),
                'returnCode': 0,
                'returnMessage': 'Success'
            }

        mock_register.side_effect = register_side_effect

        response = self.client.post(
            f'/finance/schoolpay/bulk-register-students?class_id={self.school_class.id}',
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreater(response.data['totalStudents'], 0)


class SchoolPayTransactionSyncTests(TestCase):
    """Test suite for SchoolPay transaction sync"""

    def setUp(self):
        self.client = APIClient()

        self.fee_type = FeeType.objects.create(name='Tuition', code='TUITION', is_tuition=True)
        self.school_class = SchoolClass.objects.create(name='Primary 1')
        self.term = Term.objects.create(name='Term 1')

        self.parent_user = User.objects.create_user(
            username="parent",
            email='parent@test.com',
            password='testpass123'
        )

        # Authenticate client
        self.client.force_authenticate(user=self.parent_user)

        self.admission = Admission.objects.create(
            user=self.parent_user,
            status='ADMITTED',
            acadyr='2025/2026',
            application_code='APP-2025-001'
        )
        self.student = Student.objects.create(
            admission_id=self.admission,
            first_name='John',
            last_name='Doe',
            dob='2015-01-01',
            gender='Male',
            class_applied=self.school_class,
            spc='1006300189',
            current_acadyr='2025/2026',
            current_term=self.term
        )

        # Create fee assignment
        self.fee_structure = FeeStructure.objects.create(
            name='Primary 1 Tuition',
            fee_type=self.fee_type,
            school_class=self.school_class,
            term=self.term,
            acadyr='2025/2026',
            amount=Decimal('50000.00'),
            is_active=1
        )

        self.fee_assignment = StudentFeeAssignment.objects.create(
            student=self.student,
            fee_structure=self.fee_structure,
            term=self.term,
            acadyr='2025/2026',
            amount_due=Decimal('50000.00'),
            auto_assigned=True
        )

    @patch('finance.services.schoolpay_sync.schoolpay_api.sync_transactions_by_date')
    def test_sync_transactions_single_date(self, mock_sync):
        """Test syncing transactions for a single date"""
        # Mock SchoolPay response
        mock_sync.return_value = {
            'returnCode': 0,
            'returnMessage': 'Success',
            'transactions': [
                {
                    'schoolpayReceiptNumber': '50535697',
                    'studentPaymentCode': '1006300189',
                    'amount': '30000',
                    'paymentDateAndTime': '2025-12-18 09:38:02',
                    'sourcePaymentChannel': 'MTN MobileMoney',
                    'transactionCompletionStatus': 'Completed'
                }
            ]
        }

        data = {
            'date': '2025-12-18'
        }

        response = self.client.post(
            '/finance/schoolpay/sync-transactions',
            data,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['totalTransactions'], 1)
        self.assertEqual(response.data['processed'], 1)
        self.assertEqual(response.data['duplicates'], 0)

        # Verify Payment created
        payment = Payment.objects.get(payment_reference='50535697')
        self.assertEqual(payment.student, self.student)
        self.assertEqual(payment.amount, Decimal('30000.00'))
        self.assertEqual(payment.payment_channel, 'SCHOOLPAY')
        self.assertEqual(payment.status, 'Valid')

        # Verify PaymentGatewayTransaction created
        gateway_txn = PaymentGatewayTransaction.objects.get(payment=payment)
        self.assertEqual(gateway_txn.gateway_name, 'SCHOOLPAY')
        self.assertEqual(gateway_txn.gateway_reference, '50535697')

        # Verify payment allocated
        allocation = PaymentAllocation.objects.filter(payment=payment).first()
        self.assertIsNotNone(allocation)

        # Verify fee assignment updated
        self.fee_assignment.refresh_from_db()
        self.assertEqual(self.fee_assignment.amount_paid, Decimal('30000.00'))

    @patch('finance.services.schoolpay_sync.schoolpay_api.sync_transactions_by_date_range')
    def test_sync_transactions_date_range(self, mock_sync):
        """Test syncing transactions for a date range"""
        mock_sync.return_value = {
            'returnCode': 0,
            'transactions': []
        }

        data = {
            'from_date': '2025-12-01',
            'to_date': '2025-12-18'
        }

        response = self.client.post(
            '/finance/schoolpay/sync-transactions',
            data,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('totalTransactions', response.data)

    @patch('finance.services.schoolpay_sync.schoolpay_api.sync_transactions_by_date')
    def test_sync_duplicate_transaction(self, mock_sync):
        """Test syncing duplicate transaction"""
        # Create existing payment
        Payment.objects.create(
            payment_reference='50535697',
            spc='1006300189',
            student=self.student,
            amount=Decimal('30000.00'),
            payment_date=timezone.now(),
            payment_method='Mobile Money',
            payment_channel='SCHOOLPAY',
            status='Valid'
        )

        # Mock same transaction
        mock_sync.return_value = {
            'returnCode': 0,
            'transactions': [
                {
                    'schoolpayReceiptNumber': '50535697',
                    'studentPaymentCode': '1006300189',
                    'amount': '30000',
                    'paymentDateAndTime': '2025-12-18 09:38:02',
                    'sourcePaymentChannel': 'MTN MobileMoney',
                    'transactionCompletionStatus': 'Completed'
                }
            ]
        }

        response = self.client.post(
            '/finance/schoolpay/sync-transactions',
            {'date': '2025-12-18'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['duplicates'], 1)
        self.assertEqual(response.data['processed'], 0)

    @patch('finance.services.schoolpay_sync.schoolpay_api.sync_transactions_by_date')
    def test_sync_transaction_student_not_found(self, mock_sync):
        """Test syncing transaction for non-existent student"""
        mock_sync.return_value = {
            'returnCode': 0,
            'transactions': [
                {
                    'schoolpayReceiptNumber': '50535698',
                    'studentPaymentCode': 'INVALID-SPC',
                    'amount': '30000',
                    'paymentDateAndTime': '2025-12-18 09:38:02',
                    'sourcePaymentChannel': 'MTN MobileMoney',
                    'transactionCompletionStatus': 'Completed'
                }
            ]
        }

        response = self.client.post(
            '/finance/schoolpay/sync-transactions',
            {'date': '2025-12-18'},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify payment created as Suspense
        payment = Payment.objects.get(payment_reference='50535698')
        self.assertEqual(payment.status, 'Suspense')
        self.assertIsNone(payment.student)


class SchoolPayPaymentInitiationTests(TestCase):
    """Test suite for SchoolPay payment initiation"""

    def setUp(self):
        self.client = APIClient()

        self.school_class = SchoolClass.objects.create(name='Primary 1')
        self.term = Term.objects.create(name='Term 1')

        self.parent_user = User.objects.create_user(
            username="parent",
            email='parent@test.com',
            password='testpass123'
        )

        # Authenticate client
        self.client.force_authenticate(user=self.parent_user)

        self.admission = Admission.objects.create(
            user=self.parent_user,
            status='ADMITTED',
            acadyr='2025/2026',
            application_code='APP-2025-001'
        )
        self.student = Student.objects.create(
            admission_id=self.admission,
            first_name='John',
            last_name='Doe',
            dob='2015-01-01',
            gender='Male',
            class_applied=self.school_class,
            spc='1006300189',
            current_acadyr='2025/2026',
            current_term=self.term
        )

    @patch('finance.utils.schoolpay.schoolpay_api.initiate_mobile_payment')
    def test_initiate_payment_success(self, mock_initiate):
        """Test initiating mobile money payment successfully"""
        mock_initiate.return_value = {
            'returnCode': 0,
            'returnMessage': 'Payment request sent',
            'returnObject': {
                'accountReference': '1006300189',
                'amount': '50000',
                'approved': False,
                'mtnProcessingNumber': 10100406499,
                'status': 'Pending'
            }
        }

        data = {
            'student_id': self.student.id,
            'amount': 50000,
            'phone_number': '0774008833',
            'channel_code': 'MTN_UG'
        }

        response = self.client.post(
            '/finance/schoolpay/initiate-payment',
            data,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['accountReference'], '1006300189')
        self.assertEqual(response.data['status'], 'Pending')
        self.assertIsNotNone(response.data['transactionId'])

    def test_initiate_payment_missing_parameters(self):
        """Test initiating payment with missing parameters"""
        data = {
            'student_id': self.student.id,
            # Missing amount and phone_number
        }

        response = self.client.post(
            '/finance/schoolpay/initiate-payment',
            data,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_initiate_payment_unregistered_student(self):
        """Test initiating payment for student without SPC"""
        # Create new admission for second student
        user2 = User.objects.create_user(
            username="parent2",
            email='parent2@test.com',
            password='testpass123'
        )
        admission2 = Admission.objects.create(
            user=user2,
            status='ADMITTED',
            acadyr='2025/2026',
            application_code='APP-2025-002'
        )

        # Create student without SPC
        student_no_spc = Student.objects.create(
            admission_id=admission2,
            first_name='Jane',
            last_name='Doe',
            dob='2015-01-01',
            gender='Female',
            class_applied=self.school_class,
            current_acadyr='2025/2026',
            current_term=self.term
        )

        data = {
            'student_id': student_no_spc.id,
            'amount': 50000,
            'phone_number': '0774008833'
        }

        response = self.client.post(
            '/finance/schoolpay/initiate-payment',
            data,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('not registered', response.data['error'])

    @patch('finance.utils.schoolpay.schoolpay_api.initiate_mobile_payment')
    def test_initiate_payment_api_error(self, mock_initiate):
        """Test handling SchoolPay API error"""
        from finance.utils.schoolpay import SchoolPayError
        mock_initiate.side_effect = SchoolPayError('Invalid phone number')

        data = {
            'student_id': self.student.id,
            'amount': 50000,
            'phone_number': '0753898989'
        }

        response = self.client.post(
            '/finance/schoolpay/initiate-payment',
            data,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Payment initiation failed', response.data['error'])


class SchoolPayRegistrationStatusTests(TestCase):
    """Test suite for SchoolPay registration status"""

    def setUp(self):
        self.client = APIClient()

        self.school_class = SchoolClass.objects.create(name='Primary 1')
        self.term = Term.objects.create(name='Term 1')

        # Create test user for authentication
        test_user = User.objects.create_user(
            username="testuser",
            email='testuser@test.com',
            password='testpass123'
        )
        # Authenticate client
        self.client.force_authenticate(user=test_user)

        # Create mix of registered and unregistered students
        for i in range(5):
            user = User.objects.create_user(
                username=f"parent{i}",
                email=f'parent{i}@test.com',
                password='testpass123'
            )
            admission = Admission.objects.create(
                user=user,
                status='ADMITTED',
                acadyr='2025/2026',
                application_code=f'APP-2025-{i:03d}'
            )
            Student.objects.create(
                admission_id=admission,
                first_name=f'Student{i}',
                last_name='Test',
                dob='2015-01-01',
                gender='Male',
                class_applied=self.school_class,
                current_acadyr='2025/2026',
                current_term=self.term,
                spc=f'100630{i:04d}' if i < 3 else None,  # First 3 registered
                schoolpay_registered=i < 3
            )

    def test_get_registration_status_all(self):
        """Test getting all students registration status"""
        response = self.client.get('/finance/schoolpay/registration-status')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['totalStudents'], 5)
        self.assertEqual(response.data['registered'], 3)
        self.assertEqual(response.data['notRegistered'], 2)

    def test_get_registration_status_filtered_registered(self):
        """Test filtering by registered status"""
        response = self.client.get(
            '/finance/schoolpay/registration-status?registered=true'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['students']), 3)

    def test_get_registration_status_filtered_unregistered(self):
        """Test filtering by unregistered status"""
        response = self.client.get(
            '/finance/schoolpay/registration-status?registered=false'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['students']), 2)
