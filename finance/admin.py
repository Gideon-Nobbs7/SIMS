from django.contrib import admin

from .models import (CustomFeeRequest, DailyReconciliation, FeeStructure,
                     FeeType, Payment, PaymentAllocation, StudentFeeAssignment,
                     SuspenseAccount, TransportFeeAssignment)


@admin.register(FeeType)
class FeeTypeAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'code', 'is_tuition', 'is_active', 'created_at']
    list_filter = ['is_tuition', 'is_active']
    search_fields = ['name', 'code']


@admin.register(FeeStructure)
class FeeStructureAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'fee_type', 'school_class', 'term', 'acadyr', 'amount', 'is_active', 'created_at']
    list_filter = ['is_active', 'acadyr', 'fee_type', 'school_class']
    search_fields = ['name']


@admin.register(StudentFeeAssignment)
class StudentFeeAssignmentAdmin(admin.ModelAdmin):
    list_display = ['id', 'student', 'fee_structure', 'term', 'acadyr', 'amount_due', 'amount_paid', 'balance', 'status', 'auto_assigned']
    list_filter = ['status', 'auto_assigned', 'acadyr']
    search_fields = ['student__spc', 'student__first_name', 'student__last_name']


@admin.register(TransportFeeAssignment)
class TransportFeeAssignmentAdmin(admin.ModelAdmin):
    list_display = ['id', 'student', 'route', 'transport_type', 'student_transport_booking', 'term', 'acadyr', 'amount_due', 'amount_paid', 'balance', 'status']
    list_filter = ['status', 'acadyr', 'route']
    search_fields = ['student_transport_booking__tpc', 'student__first_name', 'student__last_name', 'route__name', 'transport_type__name', 'status']

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['id', 'payment_reference', 'student', 'spc', 'amount', 'payment_date', 'status', 'validation_status', 'created_at']
    list_filter = ['status', 'validation_status', 'payment_method', 'payment_date']
    search_fields = ['payment_reference', 'spc', 'student__spc', 'student__first_name', 'student__last_name']
    readonly_fields = ['webhook_data', 'created_at', 'updated_at']


@admin.register(PaymentAllocation)
class PaymentAllocationAdmin(admin.ModelAdmin):
    list_display = ['id', 'payment', 'student_fee_assignment', 'amount_allocated', 'allocation_date', 'allocated_by']
    list_filter = ['allocation_date', 'allocated_by']
    search_fields = ['payment__payment_reference']


@admin.register(SuspenseAccount)
class SuspenseAccountAdmin(admin.ModelAdmin):
    list_display = ['id', 'payment', 'reason', 'resolved', 'resolved_by', 'created_at']
    list_filter = ['resolved', 'reason', 'created_at']
    search_fields = ['payment__payment_reference', 'description']


@admin.register(DailyReconciliation)
class DailyReconciliationAdmin(admin.ModelAdmin):
    list_display = ['id', 'reconciliation_date', 'total_payments', 'payment_count', 'suspense_count', 'status', 'reconciled_by']
    list_filter = ['status', 'reconciliation_date']
    search_fields = ['reconciliation_date']
    readonly_fields = ['total_payments', 'total_valid_payments', 'total_suspense_payments', 'payment_count', 'suspense_count']


@admin.register(CustomFeeRequest)
class CustomFeeRequestAdmin(admin.ModelAdmin):
    list_display = ['id', 'student', 'fee_type', 'amount', 'status', 'requested_by', 'approved_by', 'created_at']
    list_filter = ['status', 'approved', 'fee_type', 'term', 'acadyr', 'created_at']
    search_fields = ['student__spc', 'student__first_name', 'student__last_name', 'description']
    readonly_fields = ['created_at', 'updated_at', 'approved_at']
    
    fieldsets = (
        ('Student & Request Information', {
            'fields': ('student', 'requested_by', 'fee_type', 'description', 'amount')
        }),
        ('Term & Academic Year', {
            'fields': ('term', 'acadyr', 'due_date')
        }),
        ('Approval Information', {
            'fields': ('status', 'approved', 'approved_by', 'approved_at', 'rejection_reason')
        }),
        ('Fee Assignment', {
            'fields': ('student_fee_assignment',)
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at')
        }),
    )

