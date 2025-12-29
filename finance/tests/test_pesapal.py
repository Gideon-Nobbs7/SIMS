"""
PesaPal Payment Gateway Tests

Tests for PesaPal payment integration including payment initiation,
webhook processing, and transaction queries.
"""

from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User
from bootstrap.models import SchoolClass
from enrollment.models import Admission, Student, Term
from finance.models import (FeeStructure, FeeType, Payment, PaymentAllocation,
                            PaymentGatewayTransaction, StudentFeeAssignment,
                            SuspenseAccount)


class PesapalPaymentInitiationTests(TestCase):
    """Test suite for PesaPal payment initiation"""

    def setUp(self):
        self.client = APIClient()
        
        # Create test data
        self.fee_type = FeeType.objects.create(name='Tuition', code='TUITION', is_tuition=True)
        self.school_class = SchoolClass.objects.create(name='Grade 1')
        self.term = Term.objects.create(name='Term 1')

        self.parent_user = User.objects.create_user(
            username="parent",
            email='parent@test.com',
            password='testpass123'
        )
        self.admission = Admission.objects.create(
            user=self.parent_user,
            status='ADMITTED',
            acadyr='2025/2026'
        )
        self.student = Student.objects.create(
            admission_id=self.admission,
            first_name='John',
            last_name='Doe',
            dob='2015-01-01',
            gender='Male',
            class_applied=self.school_class,
            spc='HS-SPC-2025-0001',
            current_acadyr='2025/2026',
            current_term=self.term
        )

        # Create fee structure and assign to student
        self.fee_structure = FeeStructure.objects.create(
            name='Grade 1 Tuition',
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

    @patch('finance.utils.pesapal.pesapal_api.submit_order')
    def test_initiate_spc_payment_success(self, mock_submit_order):
        """Test initiating SPC payment successfully"""
        # Mock PesaPal response
        mock_submit_order.return_value = {
            'order_tracking_id': 'test-order-123',
            'merchant_reference': 'HS-SPC-2025-0001-1234567890',
            'redirect_url': 'https://cybqa.pesapal.com/iframe/test',
            'status': '200'
        }

        data = {
            'paymentCode': 'HS-SPC-2025-0001',
            'codeType': 'SPC',
            'amount': 30000,
            'description': 'Term 1 School Fees'
        }

        response = self.client.post('/finance/payments/pesapal/initiate', data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertEqual(response.data['paymentCodeType'], 'SPC')
        self.assertIn('redirectUrl', response.data)
        self.assertIn('merchantReference', response.data)

        # Verify Payment record created
        payment = Payment.objects.get(payment_reference='HS-SPC-2025-0001-1234567890')
        self.assertEqual(payment.student, self.student)
        self.assertEqual(payment.amount, Decimal('30000.00'))
        self.assertEqual(payment.payment_channel, 'PESAPAL')
        self.assertEqual(payment.status, 'Pending Validation')

        # Verify PaymentGatewayTransaction created
        gateway_txn = PaymentGatewayTransaction.objects.get(payment=payment)
        self.assertEqual(gateway_txn.gateway_name, 'PESAPAL')
        self.assertEqual(gateway_txn.gateway_order_id, 'test-order-123')
        self.assertEqual(gateway_txn.gateway_status, 'PENDING')

    @patch('finance.utils.pesapal.pesapal_api.submit_order')
    def test_initiate_payment_auto_calculates_amount(self, mock_submit_order):
        """Test payment amount auto-calculation from outstanding balance"""
        mock_submit_order.return_value = {
            'order_tracking_id': 'test-order-456',
            'merchant_reference': 'HS-SPC-2025-0001-1234567891',
            'redirect_url': 'https://cybqa.pesapal.com/iframe/test2',
            'status': '200'
        }

        data = {
            'paymentCode': 'HS-SPC-2025-0001',
            'codeType': 'SPC',
            # No amount specified - should auto-calculate
        }

        response = self.client.post('/finance/payments/pesapal/initiate', data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should use full outstanding balance
        self.assertEqual(response.data['amount'], 50000.0)

    def test_initiate_payment_invalid_spc(self):
        """Test initiating payment with invalid SPC"""
        data = {
            'paymentCode': 'INVALID-SPC',
            'codeType': 'SPC',
            'amount': 30000
        }

        response = self.client.post('/finance/payments/pesapal/initiate', data, format='json')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn('error', response.data)

    def test_initiate_payment_missing_payment_code(self):
        """Test initiating payment without payment code"""
        data = {
            'amount': 30000
        }

        response = self.client.post('/finance/payments/pesapal/initiate', data, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    @patch('finance.utils.pesapal.pesapal_api.submit_order')
    def test_initiate_payment_pesapal_error(self, mock_submit_order):
        """Test handling PesaPal API error"""
        from finance.utils import PesapalError
        mock_submit_order.side_effect = PesapalError('API connection failed')

        data = {
            'paymentCode': 'HS-SPC-2025-0001',
            'codeType': 'SPC',
            'amount': 30000
        }

        response = self.client.post('/finance/payments/pesapal/initiate', data, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('PesaPal error', response.data['error'])


class PesapalIPNWebhookTests(TestCase):
    """Test suite for PesaPal IPN webhook processing"""

    def setUp(self):
        self.client = APIClient()
        
        # Create test data
        self.fee_type = FeeType.objects.create(name='Tuition', code='TUITION', is_tuition=True)
        self.school_class = SchoolClass.objects.create(name='Grade 1')
        self.term = Term.objects.create(name='Term 1')

        self.parent_user = User.objects.create_user(
            username="parent",
            email='parent@test.com',
            password='testpass123'
        )
        self.admission = Admission.objects.create(
            user=self.parent_user,
            status='ADMITTED',
            acadyr='2025/2026'
        )
        self.student = Student.objects.create(
            admission_id=self.admission,
            first_name='John',
            last_name='Doe',
            dob='2015-01-01',
            gender='Male',
            class_applied=self.school_class,
            spc='HS-SPC-2025-WEBHOOK',
            current_acadyr='2025/2026',
            current_term=self.term
        )

        # Create fee assignment
        self.fee_structure = FeeStructure.objects.create(
            name='Grade 1 Tuition',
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

    @patch('finance.utils.pesapal.pesapal_api.get_transaction_status')
    def test_pesapal_ipn_successful_payment(self, mock_get_status):
        """Test PesaPal IPN with successful payment"""
        # Use the actual auto-generated SPC from the student
        merchant_reference = f'{self.student.spc}-1234567890'

        # Mock PesaPal transaction status response
        mock_get_status.return_value = {
            'payment_method': 'Mpesa',
            'amount': 30000.0,
            'payment_status_description': 'Completed',
            'payment_status_code': 1,  # 1 = COMPLETED
            'merchant_reference': merchant_reference,
            'confirmation_code': 'CONF123',
            'payment_account': '254700000000',
            'error': None
        }

        # PesaPal IPN data
        ipn_data = {
            'OrderTrackingId': 'pesapal-order-123',
            'OrderMerchantReference': merchant_reference
        }

        response = self.client.post('/finance/payments/webhook', ipn_data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'processed')

        # Verify Payment record created/updated
        payment = Payment.objects.get(payment_reference=merchant_reference)
        self.assertEqual(payment.status, 'Valid')
        self.assertEqual(payment.payment_channel, 'PESAPAL')
        self.assertEqual(payment.amount, Decimal('30000.00'))

        # Verify gateway transaction
        gateway_txn = PaymentGatewayTransaction.objects.get(payment=payment)
        self.assertEqual(gateway_txn.gateway_status, 'Completed')
        self.assertEqual(gateway_txn.gateway_status_code, 1)
        self.assertIsNotNone(gateway_txn.ipn_received_at)

        # Verify payment allocated
        allocation = PaymentAllocation.objects.filter(payment=payment).first()
        self.assertIsNotNone(allocation)
        
        # Verify fee assignment updated
        self.fee_assignment.refresh_from_db()
        self.assertEqual(self.fee_assignment.amount_paid, Decimal('30000.00'))

    @patch('finance.utils.pesapal.pesapal_api.get_transaction_status')
    def test_pesapal_ipn_failed_payment(self, mock_get_status):
        """Test PesaPal IPN with failed payment"""
        mock_get_status.return_value = {
            'payment_method': 'Mpesa',
            'amount': 30000.0,
            'payment_status_description': 'Failed',
            'payment_status_code': 2,  # 2 = FAILED
            'merchant_reference': 'HS-SPC-2025-WEBHOOK-1234567891',
            'error': None
        }

        ipn_data = {
            'OrderTrackingId': 'pesapal-order-456',
            'OrderMerchantReference': 'HS-SPC-2025-WEBHOOK-1234567891'
        }

        response = self.client.post('/finance/payments/webhook', ipn_data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify payment marked as Suspense
        payment = Payment.objects.get(payment_reference='HS-SPC-2025-WEBHOOK-1234567891')
        self.assertEqual(payment.status, 'Suspense')

        # Verify suspense account created
        suspense = SuspenseAccount.objects.filter(payment=payment).first()
        self.assertIsNotNone(suspense)

    @patch('finance.utils.pesapal.pesapal_api.get_transaction_status')
    def test_pesapal_ipn_invalid_spc(self, mock_get_status):
        """Test PesaPal IPN with invalid SPC"""
        mock_get_status.return_value = {
            'payment_method': 'Mpesa',
            'amount': 30000.0,
            'payment_status_description': 'Completed',
            'payment_status_code': 1,
            'merchant_reference': 'INVALID-SPC-1234567892',
            'confirmation_code': 'CONF123',
            'error': None
        }

        ipn_data = {
            'OrderTrackingId': 'pesapal-order-789',
            'OrderMerchantReference': 'INVALID-SPC-1234567892'
        }

        response = self.client.post('/finance/payments/webhook', ipn_data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify payment created with Suspense status
        payment = Payment.objects.get(payment_reference='INVALID-SPC-1234567892')
        self.assertEqual(payment.status, 'Suspense')
        self.assertIsNone(payment.student)

    def test_webhook_unknown_format(self):
        """Test webhook with unknown format returns error"""
        data = {
            'unknown_field': 'unknown_value'
        }

        response = self.client.post('/finance/payments/webhook', data, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Unknown webhook format', response.data['message'])


class PesapalCallbackTests(TestCase):
    """Test suite for PesaPal callback handling"""

    def setUp(self):
        self.client = APIClient()

    @patch('finance.utils.pesapal.pesapal_api.get_transaction_status')
    def test_callback_success(self, mock_get_status):
        """Test successful callback handling"""
        mock_get_status.return_value = {
            'payment_method': 'Mpesa',
            'amount': 30000.0,
            'payment_status_description': 'Completed',
            'payment_status_code': 1,
            'error': None
        }

        response = self.client.get(
            '/finance/payments/pesapal/callback',
            {
                'OrderTrackingId': 'test-order-123',
                'OrderMerchantReference': 'TEST-REF-123'
            }
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Callback now returns HTML, not JSON
        self.assertContains(response, 'Payment Successful')

    def test_callback_missing_parameters(self):
        """Test callback with missing parameters"""
        response = self.client.get('/finance/payments/pesapal/callback')

        # Callback now returns HTML error page with 200 status, not 400
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, 'Payment Error')


class PesapalQueryTransactionTests(TestCase):
    """Test suite for PesaPal transaction query"""

    def setUp(self):
        self.client = APIClient()

    @patch('finance.utils.pesapal.pesapal_api.get_transaction_status')
    def test_query_transaction_success(self, mock_get_status):
        """Test querying transaction status"""
        mock_get_status.return_value = {
            'payment_method': 'Mpesa',
            'amount': 30000.0,
            'payment_status_description': 'Completed',
            'payment_status_code': 1,
            'merchant_reference': 'TEST-REF-123',
            'error': None
        }

        response = self.client.get(
            '/finance/payments/pesapal/query-transaction',
            {'orderTrackingId': 'test-order-123'}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('payment_method', response.data)
        self.assertEqual(response.data['amount'], 30000.0)

    def test_query_transaction_missing_id(self):
        """Test query without tracking ID"""
        response = self.client.get('/finance/payments/pesapal/query-transaction')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)


class PesapalIPNRegistrationTests(TestCase):
    """Test suite for PesaPal IPN registration"""

    def setUp(self):
        self.client = APIClient()

    @patch('finance.utils.pesapal.pesapal_api.register_ipn')
    def test_register_ipn_success(self, mock_register):
        """Test successful IPN registration"""
        mock_register.return_value = {
            'ipn_id': 'test-ipn-id-123',
            'url': 'https://test.com/webhook',
            'ipn_status': 'Active'
        }

        data = {
            'ipnUrl': 'https://test.com/webhook'
        }

        response = self.client.post('/finance/payments/pesapal/register-ipn', data, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('ipnId', response.data)
        self.assertEqual(response.data['ipnId'], 'test-ipn-id-123')

    @patch('finance.utils.pesapal.pesapal_api.register_ipn')
    def test_register_ipn_error(self, mock_register):
        """Test IPN registration error handling"""
        from finance.utils import PesapalError
        mock_register.side_effect = PesapalError('Registration failed')

        data = {
            'ipnUrl': 'https://test.com/webhook'
        }

        response = self.client.post('/finance/payments/pesapal/register-ipn', data, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)
