from django.urls import include, path
from rest_framework.routers import DefaultRouter

from finance.views import (
    # Fee Management
    CustomFeeRequestViewSet, DailyReconciliationViewSet,
    FeeStructureViewSet, FeeTypeViewSet,
    ManualPaymentAllocationView,
    OutstandingTransportFeesView, PaymentValidationView,
    PaymentViewSet, PaymentWebhookView,
    StudentFeeSummaryView, StudentFeesView,
    StudentPaymentsView, StudentTransportFeesView,
    SuspenseAccountViewSet,
    TransportFeeAssignmentViewSet, TransportFeeSyncView,
    TransportReconciliationView,
    # Budget & Procurement
    DepartmentViewSet, DepartmentalBudgetViewSet, RequisitionViewSet,
    # Payroll
    PayrollDeductionTypeViewSet, StaffPayrollViewSet,
    # Reports
    FinancialDashboardView, BudgetVsActualReportView,
    RevenueReportView, PayrollReportView, ExpenditureReportView
)
# Import PesaPal views
from finance.views.pesapal_views import (PesapalInitiatePaymentView,
                                         PesapalQueryTransactionView,
                                         PesapalRegisterIPNView,
                                         pesapal_callback_view)
# Import SchoolPay views
from finance.views.schoolpay_views import (SchoolPayBulkRegisterStudentsView,
                                           SchoolPayInitiatePaymentView,
                                           SchoolPayRegisterStudentView,
                                           SchoolPayRegistrationStatusView,
                                           SchoolPaySyncTransactionsView)

router = DefaultRouter(trailing_slash=False)

# Fee Management
router.register(r'fee-types', FeeTypeViewSet, basename='fee_type')
router.register(r'fee-structures', FeeStructureViewSet, basename='fee_structure')

# Payments & Reconciliation
router.register(r'payments', PaymentViewSet, basename='payment')
router.register(r'payments/suspense', SuspenseAccountViewSet, basename='suspense_account')
router.register(r'reconciliation/daily', DailyReconciliationViewSet, basename='daily_reconciliation')

# Custom Fees
router.register(r'custom-fees', CustomFeeRequestViewSet, basename='custom_fee_request')

# Transport Fees
router.register(r'transport-fees', TransportFeeAssignmentViewSet, basename='transport_fee_assignment')

# Budget & Procurement
router.register(r'departments', DepartmentViewSet, basename='department')
router.register(r'budgets', DepartmentalBudgetViewSet, basename='departmental_budget')
router.register(r'requisitions', RequisitionViewSet, basename='requisition')

# Payroll
router.register(r'payroll/deduction-types', PayrollDeductionTypeViewSet, basename='payroll_deduction_type')
router.register(r'payroll', StaffPayrollViewSet, basename='staff_payroll')

urlpatterns = [
    # Student fee endpoints
    path('student-fees/<str:spc>', StudentFeesView.as_view(), name='student_fees'),
    path('student-fees/summary/<str:spc>', StudentFeeSummaryView.as_view(), name='student_fee_summary'),
    
    # Payment endpoints
    path('payments/webhook', PaymentWebhookView.as_view(), name='payment_webhook'),
    path('payments/<int:pk>/validate', PaymentValidationView.as_view(), name='payment_validate'),
    path('payments/<int:pk>/allocate', ManualPaymentAllocationView.as_view(), name='payment_allocate'),
    path('payments/student/<str:spc>', StudentPaymentsView.as_view(), name='student_payments'),
    
    # PesaPal payment endpoints
    path('payments/pesapal/initiate', PesapalInitiatePaymentView.as_view(), name='pesapal_initiate'),
    path('payments/pesapal/callback', pesapal_callback_view, name='pesapal_callback'),
    path('payments/pesapal/register-ipn', PesapalRegisterIPNView.as_view(), name='pesapal_register_ipn'),
    path('payments/pesapal/query-transaction', PesapalQueryTransactionView.as_view(), name='pesapal_query_transaction'),

    # SchoolPay payment endpoints
    path('schoolpay/register-student/<int:student_id>', SchoolPayRegisterStudentView.as_view(), name='schoolpay_register_student'),
    path('schoolpay/bulk-register-students', SchoolPayBulkRegisterStudentsView.as_view(), name='schoolpay_bulk_register'),
    path('schoolpay/registration-status', SchoolPayRegistrationStatusView.as_view(), name='schoolpay_registration_status'),
    path('schoolpay/sync-transactions', SchoolPaySyncTransactionsView.as_view(), name='schoolpay_sync_transactions'),
    path('schoolpay/initiate-payment', SchoolPayInitiatePaymentView.as_view(), name='schoolpay_initiate_payment'),

    # Transport finance endpoints
    path('transport-fees/sync', TransportFeeSyncView.as_view(), name='transport_fees_sync'),
    path('transport-fees/student/<str:spc>', StudentTransportFeesView.as_view(), name='student_transport_fees'),
    path('transport-fees/outstanding', OutstandingTransportFeesView.as_view(), name='outstanding_transport_fees'),
    path('transport-reconciliation', TransportReconciliationView.as_view(), name='transport_reconciliation'),

    # Financial Reports
    path('reports/dashboard', FinancialDashboardView.as_view(), name='financial_dashboard'),
    path('reports/budget-vs-actual', BudgetVsActualReportView.as_view(), name='budget_vs_actual'),
    path('reports/revenue', RevenueReportView.as_view(), name='revenue_report'),
    path('reports/payroll', PayrollReportView.as_view(), name='payroll_report'),
    path('reports/expenditure', ExpenditureReportView.as_view(), name='expenditure_report'),

    path('', include(router.urls)),
]
