from decimal import Decimal
from datetime import date

from django.db.models import Sum, Count
from django.db.models.functions import TruncMonth
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from bot.models import BotClearanceAssignment
from enrollment.models import Admission
from finance.models import (
    DepartmentalBudget, Payment, Requisition, StaffPayroll,
    StudentFeeAssignment, TransportFeeAssignment
)


class FinancialDashboardView(APIView):
    """Dashboard view with key financial metrics"""

    @swagger_auto_schema(
        operation_description="Get financial dashboard data",
        manual_parameters=[
            openapi.Parameter(
                'fiscal_year', openapi.IN_QUERY,
                description="Fiscal year filter (e.g., 2025)",
                type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                'acadyr', openapi.IN_QUERY,
                description="Academic year filter (e.g., 2025/2026)",
                type=openapi.TYPE_STRING
            ),
        ],
        responses={
            200: openapi.Response(
                description="Dashboard data",
                schema=openapi.Schema(type=openapi.TYPE_OBJECT)
            )
        }
    )
    def get(self, request):
        fiscal_year = request.query_params.get('fiscal_year', str(date.today().year))
        acadyr = request.query_params.get('acadyr', '2025/2026')

        # Revenue summary
        total_fees_collected = Payment.objects.filter(
            status='Valid',
            payment_date__year=int(fiscal_year)
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')

        tuition_collected = StudentFeeAssignment.objects.filter(
            acadyr=acadyr
        ).aggregate(total=Sum('amount_paid'))['total'] or Decimal('0')

        transport_collected = TransportFeeAssignment.objects.filter(
            acadyr=acadyr
        ).aggregate(total=Sum('amount_paid'))['total'] or Decimal('0')

        # Outstanding fees from all sources
        tuition_outstanding = StudentFeeAssignment.objects.filter(
            acadyr=acadyr,
            status__in=['Pending', 'Partially Paid', 'Overdue']
        ).aggregate(total=Sum('balance'))['total'] or Decimal('0')

        transport_outstanding = TransportFeeAssignment.objects.filter(
            acadyr=acadyr,
            status__in=['Pending', 'Partially Paid', 'Overdue']
        ).aggregate(total=Sum('balance'))['total'] or Decimal('0')

        bot_outstanding = BotClearanceAssignment.objects.filter(
            acadyr=acadyr,
            status__in=['Pending Payment', 'Partially Paid']
        ).aggregate(total=Sum('balance'))['total'] or Decimal('0')

        admission_outstanding = Admission.objects.filter(
            acadyr=acadyr,
            has_paid=0
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')

        outstanding_fees = tuition_outstanding + transport_outstanding + bot_outstanding + admission_outstanding

        # Budget summary
        total_budget = DepartmentalBudget.objects.filter(
            fiscal_year=fiscal_year,
            status__in=['Active', 'Approved']
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0')

        budget_spent = DepartmentalBudget.objects.filter(
            fiscal_year=fiscal_year,
            status='Active'
        ).aggregate(total=Sum('amount_spent'))['total'] or Decimal('0')

        budget_committed = DepartmentalBudget.objects.filter(
            fiscal_year=fiscal_year,
            status='Active'
        ).aggregate(total=Sum('amount_committed'))['total'] or Decimal('0')

        # Payroll summary (current month)
        current_month = date.today().replace(day=1)
        payroll_pending = StaffPayroll.objects.filter(
            payroll_month=current_month,
            status__in=['Draft', 'Pending Approval', 'Approved']
        ).aggregate(total=Sum('net_salary'))['total'] or Decimal('0')

        payroll_paid = StaffPayroll.objects.filter(
            payroll_month=current_month,
            status='Paid'
        ).aggregate(total=Sum('net_salary'))['total'] or Decimal('0')

        # Requisition summary
        pending_requisitions = Requisition.objects.filter(
            status__in=['Submitted', 'HoD Approved']
        ).count()

        requisition_value = Requisition.objects.filter(
            status__in=['Submitted', 'HoD Approved']
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0')

        return Response({
            'fiscalYear': fiscal_year,
            'academicYear': acadyr,
            'revenue': {
                'totalCollected': str(total_fees_collected),
                'tuitionCollected': str(tuition_collected),
                'transportCollected': str(transport_collected),
                'outstandingFees': str(outstanding_fees)
            },
            'budget': {
                'totalAllocated': str(total_budget),
                'totalSpent': str(budget_spent),
                'totalCommitted': str(budget_committed),
                'available': str(total_budget - budget_spent - budget_committed)
            },
            'payroll': {
                'currentMonth': str(current_month),
                'pendingPayment': str(payroll_pending),
                'paid': str(payroll_paid)
            },
            'requisitions': {
                'pendingApproval': pending_requisitions,
                'pendingValue': str(requisition_value)
            }
        })


class BudgetVsActualReportView(APIView):
    """Budget vs Actual spending report by department"""

    @swagger_auto_schema(
        operation_description="Get budget vs actual report",
        manual_parameters=[
            openapi.Parameter(
                'fiscal_year', openapi.IN_QUERY,
                description="Fiscal year filter",
                type=openapi.TYPE_STRING,
                required=True
            ),
        ],
        responses={
            200: openapi.Response(
                description="Budget vs actual data",
                schema=openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT))
            )
        }
    )
    def get(self, request):
        fiscal_year = request.query_params.get('fiscal_year')
        if not fiscal_year:
            return Response(
                {"error": "fiscal_year is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        budgets = DepartmentalBudget.objects.filter(
            fiscal_year=fiscal_year
        ).select_related('department')

        report_data = []
        total_budgeted = Decimal('0')
        total_spent = Decimal('0')

        for budget in budgets:
            budgeted = budget.total_amount
            spent = budget.amount_spent
            variance = budgeted - spent
            variance_pct = (variance / budgeted * 100) if budgeted > 0 else 0

            # Determine status
            if spent > budgeted:
                status_text = 'Over Budget'
            elif spent >= budgeted * Decimal('0.9'):
                status_text = 'Near Limit'
            elif spent >= budgeted * Decimal('0.5'):
                status_text = 'On Track'
            else:
                status_text = 'Under Utilized'

            report_data.append({
                'departmentId': budget.department.id,
                'departmentName': budget.department.name,
                'departmentCode': budget.department.code,
                'budgetedAmount': str(budgeted),
                'actualSpent': str(spent),
                'committed': str(budget.amount_committed),
                'variance': str(variance),
                'variancePercentage': round(float(variance_pct), 2),
                'utilizationPercentage': budget.utilization_percentage,
                'status': status_text
            })

            total_budgeted += budgeted
            total_spent += spent

        return Response({
            'fiscalYear': fiscal_year,
            'departments': report_data,
            'summary': {
                'totalBudgeted': str(total_budgeted),
                'totalSpent': str(total_spent),
                'totalVariance': str(total_budgeted - total_spent),
                'overallUtilization': round(
                    float((total_spent / total_budgeted * 100) if total_budgeted > 0 else 0), 2
                )
            }
        })


class RevenueReportView(APIView):
    """Revenue collection report"""

    @swagger_auto_schema(
        operation_description="Get revenue report",
        manual_parameters=[
            openapi.Parameter(
                'acadyr', openapi.IN_QUERY,
                description="Academic year filter",
                type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                'date_from', openapi.IN_QUERY,
                description="Start date (YYYY-MM-DD)",
                type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                'date_to', openapi.IN_QUERY,
                description="End date (YYYY-MM-DD)",
                type=openapi.TYPE_STRING
            ),
        ],
        responses={
            200: openapi.Response(
                description="Revenue data",
                schema=openapi.Schema(type=openapi.TYPE_OBJECT)
            )
        }
    )
    def get(self, request):
        acadyr = request.query_params.get('acadyr')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        # Base payment queryset
        payments = Payment.objects.filter(status='Valid')

        # If date range is provided, filter by date range
        if date_from or date_to:
            if date_from:
                payments = payments.filter(payment_date__gte=date_from)
            if date_to:
                payments = payments.filter(payment_date__lte=date_to)

        # Revenue by payment method
        by_method = payments.values('payment_method').annotate(
            total=Sum('amount'),
            count=Count('id')
        )

        # Revenue by channel (bank/gateway)
        by_channel = payments.values('payment_channel').annotate(
            total=Sum('amount'),
            count=Count('id')
        )

        # Monthly trend
        monthly_trend = payments.annotate(
            month=TruncMonth('payment_date')
        ).values('month').annotate(
            total=Sum('amount'),
            count=Count('id')
        ).order_by('month')

        total_collected = payments.aggregate(total=Sum('amount'))['total'] or Decimal('0')

        # Fee breakdown - use current academic year if not provided
        fee_acadyr = acadyr or f'{date.today().year}/{date.today().year + 1}'

        # Fee collection by type - Tuition
        tuition_stats = StudentFeeAssignment.objects.filter(acadyr=fee_acadyr).aggregate(
            total_due=Sum('amount_due'),
            total_paid=Sum('amount_paid'),
            total_balance=Sum('balance')
        )

        # Transport
        transport_stats = TransportFeeAssignment.objects.filter(acadyr=fee_acadyr).aggregate(
            total_due=Sum('amount_due'),
            total_paid=Sum('amount_paid'),
            total_balance=Sum('balance')
        )

        # BOT
        bot_stats = BotClearanceAssignment.objects.filter(acadyr=fee_acadyr).aggregate(
            total_due=Sum('total_amount'),
            total_paid=Sum('amount_paid'),
            total_balance=Sum('balance')
        )

        # Admission
        admission_stats = Admission.objects.filter(acadyr=fee_acadyr, has_paid=1).aggregate(
            total_paid=Sum('amount')
        )
        admission_pending = Admission.objects.filter(acadyr=fee_acadyr, has_paid=0).aggregate(
            total_pending=Sum('amount')
        )

        return Response({
            'dateFrom': date_from,
            'dateTo': date_to,
            'feeBreakdownAcademicYear': fee_acadyr,
            'totalCollected': str(total_collected),
            'byPaymentMethod': [
                {
                    'method': item['payment_method'],
                    'amount': str(item['total'] or Decimal('0')),
                    'count': item['count']
                }
                for item in by_method
            ],
            'byChannel': [
                {
                    'channel': item['payment_channel'],
                    'amount': str(item['total'] or Decimal('0')),
                    'count': item['count']
                }
                for item in by_channel
            ],
            'monthlyTrend': [
                {
                    'month': item['month'].strftime('%Y-%m') if item['month'] else None,
                    'amount': str(item['total'] or Decimal('0')),
                    'count': item['count']
                }
                for item in monthly_trend
            ],
            'feeBreakdown': {
                'tuition': {
                    'totalDue': str(tuition_stats['total_due'] or Decimal('0')),
                    'totalPaid': str(tuition_stats['total_paid'] or Decimal('0')),
                    'outstanding': str(tuition_stats['total_balance'] or Decimal('0'))
                },
                'transport': {
                    'totalDue': str(transport_stats['total_due'] or Decimal('0')),
                    'totalPaid': str(transport_stats['total_paid'] or Decimal('0')),
                    'outstanding': str(transport_stats['total_balance'] or Decimal('0'))
                },
                'bot': {
                    'totalDue': str(bot_stats['total_due'] or Decimal('0')),
                    'totalPaid': str(bot_stats['total_paid'] or Decimal('0')),
                    'outstanding': str(bot_stats['total_balance'] or Decimal('0'))
                },
                'admission': {
                    'totalPaid': str(admission_stats['total_paid'] or Decimal('0')),
                    'outstanding': str(admission_pending['total_pending'] or Decimal('0'))
                }
            }
        })


class PayrollReportView(APIView):
    """Payroll summary report"""

    @swagger_auto_schema(
        operation_description="Get payroll report",
        manual_parameters=[
            openapi.Parameter(
                'year', openapi.IN_QUERY,
                description="Year filter",
                type=openapi.TYPE_INTEGER
            ),
            openapi.Parameter(
                'department_id', openapi.IN_QUERY,
                description="Department filter",
                type=openapi.TYPE_INTEGER
            ),
        ],
        responses={
            200: openapi.Response(
                description="Payroll report data",
                schema=openapi.Schema(type=openapi.TYPE_OBJECT)
            )
        }
    )
    def get(self, request):
        year = request.query_params.get('year', date.today().year)
        department_id = request.query_params.get('department_id')

        payrolls = StaffPayroll.objects.filter(
            payroll_month__year=int(year)
        )
        if department_id:
            payrolls = payrolls.filter(department_id=department_id)

        # Monthly breakdown with aggregated stats
        monthly_stats = payrolls.annotate(
            month=TruncMonth('payroll_month')
        ).values('month').annotate(
            total_basic=Sum('basic_salary'),
            total_allowances=Sum('total_allowances'),
            total_deductions=Sum('total_deductions'),
            total_gross=Sum('gross_salary'),
            total_net=Sum('net_salary'),
            employee_count=Count('id')
        ).order_by('month')

        # Get employee names for each month
        monthly_employees = {}
        for payroll in payrolls.select_related('staff').annotate(month=TruncMonth('payroll_month')):
            month_key = payroll.month.strftime('%Y-%m') if payroll.month else None
            if month_key not in monthly_employees:
                monthly_employees[month_key] = []
            staff_name = payroll.staff.full_name or payroll.staff.get_full_name() or payroll.staff.email
            if staff_name and staff_name not in monthly_employees[month_key]:
                monthly_employees[month_key].append(staff_name)

        # Combine stats with employee names
        monthly_data = []
        for item in monthly_stats:
            month_key = item['month'].strftime('%Y-%m') if item['month'] else None
            monthly_data.append({
                'month': month_key,
                'total_basic': item['total_basic'],
                'total_allowances': item['total_allowances'],
                'total_deductions': item['total_deductions'],
                'total_gross': item['total_gross'],
                'total_net': item['total_net'],
                'employee_count': item['employee_count'],
                'employee_names': monthly_employees.get(month_key, [])
            })

        # Overall stats
        overall = payrolls.aggregate(
            total_basic=Sum('basic_salary'),
            total_allowances=Sum('total_allowances'),
            total_deductions=Sum('total_deductions'),
            total_gross=Sum('gross_salary'),
            total_net=Sum('net_salary')
        )

        # Status breakdown
        status_breakdown = payrolls.values('status').annotate(
            count=Count('id'),
            total=Sum('net_salary')
        )

        # Department breakdown
        dept_breakdown = payrolls.values(
            'department__id', 'department__name'
        ).annotate(
            employee_count=Count('id'),
            total_net=Sum('net_salary')
        ).order_by('-total_net')

        return Response({
            'year': year,
            'summary': {
                'totalBasicSalary': str(overall['total_basic'] or Decimal('0')),
                'totalAllowances': str(overall['total_allowances'] or Decimal('0')),
                'totalDeductions': str(overall['total_deductions'] or Decimal('0')),
                'totalGrossSalary': str(overall['total_gross'] or Decimal('0')),
                'totalNetSalary': str(overall['total_net'] or Decimal('0')),
                'totalRecords': payrolls.count()
            },
            'monthly': [
                {
                    'month': item['month'],
                    'basicSalary': str(item['total_basic'] or Decimal('0')),
                    'allowances': str(item['total_allowances'] or Decimal('0')),
                    'deductions': str(item['total_deductions'] or Decimal('0')),
                    'grossSalary': str(item['total_gross'] or Decimal('0')),
                    'netSalary': str(item['total_net'] or Decimal('0')),
                    'employeeCount': item['employee_count'],
                    'employeeNames': item['employee_names']
                }
                for item in monthly_data
            ],
            'byStatus': [
                {
                    'status': item['status'],
                    'count': item['count'],
                    'total': str(item['total'] or Decimal('0'))
                }
                for item in status_breakdown
            ],
            'byDepartment': [
                {
                    'departmentId': item['department__id'],
                    'departmentName': item['department__name'] or 'Unassigned',
                    'employeeCount': item['employee_count'],
                    'totalNetSalary': str(item['total_net'] or Decimal('0'))
                }
                for item in dept_breakdown
            ]
        })


class ExpenditureReportView(APIView):
    """Expenditure report from requisitions"""

    @swagger_auto_schema(
        operation_description="Get expenditure report",
        manual_parameters=[
            openapi.Parameter(
                'fiscal_year', openapi.IN_QUERY,
                description="Fiscal year filter",
                type=openapi.TYPE_STRING
            ),
            openapi.Parameter(
                'department_id', openapi.IN_QUERY,
                description="Department filter",
                type=openapi.TYPE_INTEGER
            ),
        ],
        responses={
            200: openapi.Response(
                description="Expenditure data",
                schema=openapi.Schema(type=openapi.TYPE_OBJECT)
            )
        }
    )
    def get(self, request):
        fiscal_year = request.query_params.get('fiscal_year', str(date.today().year))
        department_id = request.query_params.get('department_id')

        requisitions = Requisition.objects.filter(
            created_at__year=int(fiscal_year)
        )
        if department_id:
            requisitions = requisitions.filter(department_id=department_id)

        # By status
        by_status = requisitions.values('status').annotate(
            count=Count('id'),
            total=Sum('total_amount')
        )

        # By department
        by_department = requisitions.values(
            'department__id', 'department__name'
        ).annotate(
            count=Count('id'),
            total=Sum('total_amount')
        ).order_by('-total')

        # By priority
        by_priority = requisitions.values('priority').annotate(
            count=Count('id'),
            total=Sum('total_amount')
        )

        # Monthly trend
        monthly = requisitions.filter(
            status='Fulfilled'
        ).annotate(
            month=TruncMonth('fulfilled_at')
        ).values('month').annotate(
            count=Count('id'),
            total=Sum('total_amount')
        ).order_by('month')

        # Overall stats
        total_requested = requisitions.aggregate(total=Sum('total_amount'))['total'] or Decimal('0')
        total_approved = requisitions.filter(
            status__in=['Finance Approved', 'Procurement', 'Fulfilled']
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0')
        total_fulfilled = requisitions.filter(
            status='Fulfilled'
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0')

        return Response({
            'fiscalYear': fiscal_year,
            'summary': {
                'totalRequested': str(total_requested),
                'totalApproved': str(total_approved),
                'totalFulfilled': str(total_fulfilled),
                'totalRequisitions': requisitions.count()
            },
            'byStatus': [
                {
                    'status': item['status'],
                    'count': item['count'],
                    'amount': str(item['total'] or Decimal('0'))
                }
                for item in by_status
            ],
            'byDepartment': [
                {
                    'departmentId': item['department__id'],
                    'departmentName': item['department__name'],
                    'count': item['count'],
                    'amount': str(item['total'] or Decimal('0'))
                }
                for item in by_department
            ],
            'byPriority': [
                {
                    'priority': item['priority'],
                    'count': item['count'],
                    'amount': str(item['total'] or Decimal('0'))
                }
                for item in by_priority
            ],
            'monthlyFulfilled': [
                {
                    'month': item['month'].strftime('%Y-%m') if item['month'] else None,
                    'count': item['count'],
                    'amount': str(item['total'] or Decimal('0'))
                }
                for item in monthly
            ]
        })
