from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from bootstrap.models import SchoolClass
from enrollment.models import ACADEMIC_YEAR_CHOICES, Student, Term
from transportation.models import Route, StudentTransportBooking, TransportType

from bootstrap.models import Department
from .models import (
    CustomFeeRequest, DailyReconciliation, FeeStructure,
    FeeType, Payment, PaymentAllocation, StudentFeeAssignment,
    SuspenseAccount, TransportFeeAssignment,
    # Budget & Procurement
    DepartmentalBudget, BudgetLineItem, Requisition, RequisitionItem,
    # Payroll
    StaffPayroll, PayrollLineItem, PayrollDeductionType
)


class FeeTypeSerializer(serializers.ModelSerializer):
    feeTypeId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    name = serializers.CharField(max_length=200)
    code = serializers.CharField(max_length=50)
    isTuition = serializers.BooleanField(source='is_tuition', default=False)
    description = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    isActive = serializers.IntegerField(source='is_active', default=1)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = FeeType
        fields = [
            'feeTypeId', 'name', 'code', 'isTuition',
            'description', 'isActive', 'createdAt', 'updatedAt'
        ]
        read_only_fields = ['feeTypeId', 'createdAt', 'updatedAt']

    def validate_code(self, value):
        """Ensure code is uppercase and unique"""
        value = value.upper()
        if self.instance:
            # Update case - exclude current instance from uniqueness check
            if FeeType.objects.exclude(id=self.instance.id).filter(code=value).exists():
                raise serializers.ValidationError("A fee type with this code already exists.")
        else:
            # Create case
            if FeeType.objects.filter(code=value).exists():
                raise serializers.ValidationError("A fee type with this code already exists.")
        return value


class FeeStructureSerializer(serializers.ModelSerializer):
    feeStructureId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    name = serializers.CharField(max_length=255)
    feeTypeId = serializers.PrimaryKeyRelatedField(
        source='fee_type',
        queryset=FeeType.objects.all(),
        write_only=True
    )
    feeTypeName = serializers.CharField(source='fee_type.name', read_only=True)
    feeTypeCode = serializers.CharField(source='fee_type.code', read_only=True)
    schoolClassId = serializers.PrimaryKeyRelatedField(
        source='school_class',
        queryset=SchoolClass.objects.all(),
        required=False,
        allow_null=True
    )
    schoolClassName = serializers.CharField(source='school_class.name', read_only=True)
    termId = serializers.PrimaryKeyRelatedField(
        source='term',
        queryset=Term.objects.all(),
        required=False,
        allow_null=True
    )
    termName = serializers.CharField(source='term.name', read_only=True)
    acadyr = serializers.ChoiceField(choices=[(y, y) for y, _ in [(a[0], a[1]) for a in [
        ('2025/2026', '2025/2026'), ('2026/2027', '2026/2027'), ('2027/2028', '2027/2028'),
        ('2028/2029', '2028/2029'), ('2029/2030', '2029/2030'), ('2030/2031', '2030/2031'),
        ('2031/2032', '2031/2032'), ('2032/2033', '2032/2033'), ('2033/2034', '2033/2034'),
        ('2034/2035', '2034/2035')
    ]]], default='2025/2026')
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    isMandatory = serializers.BooleanField(source='is_mandatory', default=True)
    description = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    isActive = serializers.IntegerField(source='is_active', default=0)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = FeeStructure
        fields = [
            'feeStructureId', 'name', 'feeTypeId', 'feeTypeName', 'feeTypeCode',
            'schoolClassId', 'schoolClassName', 'termId', 'termName',
            'acadyr', 'amount', 'isMandatory', 'description',
            'isActive', 'createdAt', 'updatedAt'
        ]
        read_only_fields = ['feeStructureId', 'feeTypeName', 'feeTypeCode', 
                            'schoolClassName', 'termName', 'createdAt', 'updatedAt']

    def validate_amount(self, value):
        """Ensure amount is positive"""
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0")
        return value


class StudentFeeAssignmentSerializer(serializers.ModelSerializer):
    assignmentId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    studentSpc = serializers.CharField(source='student.spc', read_only=True)
    studentName = serializers.SerializerMethodField()
    feeStructureId = serializers.PrimaryKeyRelatedField(source='fee_structure.id', read_only=True)
    feeStructureName = serializers.CharField(source='fee_structure.name', read_only=True)
    feeTypeName = serializers.CharField(source='fee_structure.fee_type.name', read_only=True)
    termId = serializers.PrimaryKeyRelatedField(source='term.id', read_only=True)
    termName = serializers.CharField(source='term.name', read_only=True)
    acadyr = serializers.CharField()
    amountDue = serializers.DecimalField(source='amount_due', max_digits=10, decimal_places=2)
    amountPaid = serializers.DecimalField(source='amount_paid', max_digits=10, decimal_places=2)
    balance = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    dueDate = serializers.DateField(source='due_date', required=False, allow_null=True)
    status = serializers.CharField(read_only=True)
    autoAssigned = serializers.BooleanField(source='auto_assigned', read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = StudentFeeAssignment
        fields = [
            'assignmentId', 'studentSpc', 'studentName', 'feeStructureId',
            'feeStructureName', 'feeTypeName', 'termId', 'termName',
            'acadyr', 'amountDue', 'amountPaid', 'balance', 'dueDate',
            'status', 'autoAssigned', 'createdAt', 'updatedAt'
        ]
        read_only_fields = [
            'assignmentId', 'studentSpc', 'studentName', 'feeStructureId',
            'feeStructureName', 'feeTypeName', 'termId', 'termName',
            'balance', 'status', 'autoAssigned', 'createdAt', 'updatedAt'
        ]

    def get_studentName(self, obj):
        return obj.student.get_full_name()


class StudentFeeSummarySerializer(serializers.Serializer):
    """Serializer for student fee summary"""
    studentSpc = serializers.CharField()
    studentName = serializers.CharField()
    totalDue = serializers.DecimalField(max_digits=12, decimal_places=2)
    totalPaid = serializers.DecimalField(max_digits=12, decimal_places=2)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2)
    assignments = StudentFeeAssignmentSerializer(many=True)


class PaymentSerializer(serializers.ModelSerializer):
    paymentId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    paymentReference = serializers.CharField(source='payment_reference', max_length=255)
    studentSpc = serializers.CharField(source='spc', required=False, allow_null=True, allow_blank=True)
    studentName = serializers.SerializerMethodField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    paymentDate = serializers.DateTimeField(source='payment_date')
    paymentMethod = serializers.ChoiceField(
        source='payment_method',
        choices=['Bank Transfer', 'Mobile Money', 'Card', 'Cash']
    )
    paymentChannel = serializers.CharField(source='payment_channel', max_length=100)
    status = serializers.CharField(read_only=True)
    validationStatus = serializers.CharField(source='validation_status', read_only=True)
    validatedBy = serializers.PrimaryKeyRelatedField(source='validated_by', read_only=True)
    validatedAt = serializers.DateTimeField(source='validated_at', read_only=True)
    webhookData = serializers.JSONField(source='webhook_data', required=False, default=dict)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = Payment
        fields = [
            'paymentId', 'paymentReference', 'studentSpc', 'studentName',
            'amount', 'paymentDate', 'paymentMethod', 'paymentChannel',
            'status', 'validationStatus', 'validatedBy', 'validatedAt',
            'webhookData', 'createdAt', 'updatedAt'
        ]
        read_only_fields = [
            'paymentId', 'studentName', 'status', 'validationStatus',
            'validatedBy', 'validatedAt', 'createdAt', 'updatedAt'
        ]

    def get_studentName(self, obj):
        if obj.student:
            return obj.student.get_full_name()
        return None
    
    def create(self, validated_data):
        student = validated_data["student"]
        student.spc = Student.generate_spc()
        return super().create(validated_data)


class PaymentAllocationSerializer(serializers.ModelSerializer):
    allocationId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    paymentId = serializers.PrimaryKeyRelatedField(source='payment.id', read_only=True)
    paymentReference = serializers.CharField(source='payment.payment_reference', read_only=True)
    studentFeeAssignmentId = serializers.PrimaryKeyRelatedField(
        source='student_fee_assignment',
        queryset=StudentFeeAssignment.objects.all(),
        write_only=True
    )
    feeStructureName = serializers.CharField(source='student_fee_assignment.fee_structure.name', read_only=True)
    amountAllocated = serializers.DecimalField(source='amount_allocated', max_digits=10, decimal_places=2)
    allocationDate = serializers.DateTimeField(source='allocation_date', read_only=True)
    allocatedBy = serializers.PrimaryKeyRelatedField(source='allocated_by', read_only=True)
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = PaymentAllocation
        fields = [
            'allocationId', 'paymentId', 'paymentReference',
            'studentFeeAssignmentId', 'feeStructureName',
            'amountAllocated', 'allocationDate', 'allocatedBy',
            'notes', 'createdAt'
        ]
        read_only_fields = [
            'allocationId', 'paymentId', 'paymentReference',
            'feeStructureName', 'allocationDate', 'allocatedBy', 'createdAt'
        ]


class SuspenseAccountSerializer(serializers.ModelSerializer):
    suspenseId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    paymentId = serializers.PrimaryKeyRelatedField(source='payment.id', read_only=True)
    paymentReference = serializers.CharField(source='payment.payment_reference', read_only=True)
    paymentAmount = serializers.DecimalField(source='payment.amount', max_digits=10, decimal_places=2, read_only=True)
    paymentDate = serializers.DateTimeField(source='payment.payment_date', read_only=True)
    spc = serializers.CharField(source='payment.spc', read_only=True)
    reason = serializers.ChoiceField(
        choices=['Invalid SPC', 'No Matching Student', 'Duplicate Payment', 'Other']
    )
    description = serializers.CharField()
    resolved = serializers.BooleanField(read_only=True)
    resolvedBy = serializers.PrimaryKeyRelatedField(source='resolved_by', read_only=True)
    resolvedAt = serializers.DateTimeField(source='resolved_at', read_only=True)
    resolutionNotes = serializers.CharField(source='resolution_notes', read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = SuspenseAccount
        fields = [
            'suspenseId', 'paymentId', 'paymentReference', 'paymentAmount',
            'paymentDate', 'spc', 'reason', 'description', 'resolved',
            'resolvedBy', 'resolvedAt', 'resolutionNotes', 'createdAt', 'updatedAt'
        ]
        read_only_fields = [
            'suspenseId', 'paymentId', 'paymentReference', 'paymentAmount',
            'paymentDate', 'spc', 'resolved', 'resolvedBy', 'resolvedAt',
            'resolutionNotes', 'createdAt', 'updatedAt'
        ]


class DailyReconciliationSerializer(serializers.ModelSerializer):
    reconciliationId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    reconciliationDate = serializers.DateField(source='reconciliation_date')
    totalPayments = serializers.DecimalField(source='total_payments', max_digits=12, decimal_places=2, read_only=True)
    totalValidPayments = serializers.DecimalField(source='total_valid_payments', max_digits=12, decimal_places=2, read_only=True)
    totalSuspensePayments = serializers.DecimalField(source='total_suspense_payments', max_digits=12, decimal_places=2, read_only=True)
    paymentCount = serializers.IntegerField(source='payment_count', read_only=True)
    suspenseCount = serializers.IntegerField(source='suspense_count', read_only=True)
    reconciledBy = serializers.PrimaryKeyRelatedField(source='reconciled_by', read_only=True)
    reconciledByName = serializers.SerializerMethodField()
    status = serializers.ChoiceField(
        choices=['In Progress', 'Completed', 'Requires Review'],
        required=False
    )
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    bankStatementFile = serializers.FileField(source='bank_statement_file', required=False, allow_null=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = DailyReconciliation
        fields = [
            'reconciliationId', 'reconciliationDate', 'totalPayments',
            'totalValidPayments', 'totalSuspensePayments', 'paymentCount',
            'suspenseCount', 'reconciledBy', 'reconciledByName', 'status', 'notes',
            'bankStatementFile', 'createdAt', 'updatedAt'
        ]
        read_only_fields = [
            'reconciliationId', 'totalPayments', 'totalValidPayments',
            'totalSuspensePayments', 'paymentCount', 'suspenseCount',
            'reconciledBy', 'reconciledByName', 'createdAt', 'updatedAt'
        ]

    def get_reconciledByName(self, obj):
        if obj.reconciled_by:
            return obj.reconciled_by.full_name or obj.reconciled_by.get_full_name()
        return None


class PaymentWebhookSerializer(serializers.Serializer):
    """Serializer for incoming payment webhook"""
    paymentReference = serializers.CharField(max_length=255)
    spc = serializers.CharField(max_length=150, required=False, allow_null=True, allow_blank=True)
    tpc = serializers.CharField(max_length=150, required=False, allow_null=True, allow_blank=True)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    paymentDate = serializers.DateTimeField()
    paymentMethod = serializers.ChoiceField(
        choices=['Bank Transfer', 'Mobile Money', 'Card'],
        default='Bank Transfer'
    )
    paymentChannel = serializers.CharField(max_length=100, help_text="Payment gateway name")

    def validate(self, data):
        """Validate that exactly one of spc or tpc is provided"""
        spc = data.get('spc')
        tpc = data.get('tpc')
        
        if not spc and not tpc:
            raise serializers.ValidationError("Payment must include either SPC or TPC")
        
        if spc and tpc:
            raise serializers.ValidationError("Payment must use either SPC or TPC, not both")
        
        return data

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0")
        return value


class PaymentValidationSerializer(serializers.Serializer):
    """Serializer for universal payment validation - works for all payment types"""
    correctCode = serializers.CharField(
        max_length=150,
        required=False,
        allow_null=True,
        allow_blank=True,
        help_text="Correct payment code if the original was wrong"
    )
    codeType = serializers.ChoiceField(
        choices=['SPC', 'TPC', 'BOTPC', 'APC'],
        required=False,
        allow_null=True,
        help_text="Type of payment code - required if correctCode is provided"
    )
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    def validate(self, data):
        """Validate that if correctCode is provided, codeType must also be provided"""
        correct_code = data.get('correctCode')
        code_type = data.get('codeType')
        
        if correct_code and not code_type:
            raise serializers.ValidationError({
                'codeType': 'codeType is required when correctCode is provided'
            })
        
        # Validate that the correct code exists based on type
        if correct_code and code_type:
            self._validate_code_exists(correct_code, code_type)
        
        return data
    
    def _validate_code_exists(self, code, code_type):
        """Validate that the payment code exists based on its type"""
        from transportation.models import StudentTransportBooking
        
        try:
            if code_type == 'SPC':
                if not Student.objects.filter(spc=code).exists():
                    raise serializers.ValidationError({
                        'correctCode': f'Invalid SPC - no student found with code: {code}'
                    })
            elif code_type == 'TPC':
                if not StudentTransportBooking.objects.filter(tpc=code).exists():
                    raise serializers.ValidationError({
                        'correctCode': f'Invalid TPC - no transport booking found with code: {code}'
                    })
            elif code_type == 'BOTPC':
                from bot.models import BotClearanceAssignment
                if not BotClearanceAssignment.objects.filter(botpc=code).exists():
                    raise serializers.ValidationError({
                        'correctCode': f'Invalid BOTPC - no BOT clearance assignment found with code: {code}'
                    })
            elif code_type == 'APC':
                from enrollment.models import Admission
                if not Admission.objects.filter(application_code=code).exists():
                    raise serializers.ValidationError({
                        'correctCode': f'Invalid APC - no admission found with application code: {code}'
                    })
        except serializers.ValidationError:
            raise
        except Exception as e:
            raise serializers.ValidationError({
                'correctCode': f'Error validating code: {str(e)}'
            })


class ManualAllocationSerializer(serializers.Serializer):
    """Serializer for manual payment allocation"""
    allocations = serializers.ListField(
        child=serializers.DictField(
            child=serializers.DecimalField(max_digits=10, decimal_places=2)
        )
    )

    def validate_allocations(self, value):
        """Validate allocation data structure"""
        for allocation in value:
            if 'student_fee_assignment_id' not in allocation:
                raise serializers.ValidationError("Each allocation must have student_fee_assignment_id")
            if 'amount' not in allocation:
                raise serializers.ValidationError("Each allocation must have amount")
            if allocation['amount'] <= 0:
                raise serializers.ValidationError("Allocation amount must be greater than 0")
        return value


class CustomFeeRequestSerializer(serializers.ModelSerializer):
    """Serializer for Custom Fee Request"""
    customFeeRequestId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    studentSpc = serializers.CharField(source='student.spc', read_only=True)
    studentName = serializers.SerializerMethodField()
    requestedById = serializers.PrimaryKeyRelatedField(source='requested_by', read_only=True)
    requestedByName = serializers.CharField(source='requested_by.full_name', read_only=True)
    feeTypeId = serializers.PrimaryKeyRelatedField(
        source='fee_type',
        queryset=FeeType.objects.filter(is_tuition=False, is_active=1),
        write_only=True
    )
    feeTypeName = serializers.CharField(source='fee_type.name', read_only=True)
    feeTypeCode = serializers.CharField(source='fee_type.code', read_only=True)
    description = serializers.CharField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    dueDate = serializers.DateField(source='due_date', required=False, allow_null=True)
    termId = serializers.PrimaryKeyRelatedField(
        source='term',
        queryset=Term.objects.all(),
        required=False,
        allow_null=True
    )
    termName = serializers.CharField(source='term.name', read_only=True)
    acadyr = serializers.ChoiceField(choices=[(y, y) for y, _ in ACADEMIC_YEAR_CHOICES], default='2025/2026')
    approved = serializers.BooleanField(read_only=True)
    approvedById = serializers.PrimaryKeyRelatedField(source='approved_by', read_only=True)
    approvedByName = serializers.CharField(source='approved_by.full_name', read_only=True, allow_null=True)
    approvedAt = serializers.DateTimeField(source='approved_at', read_only=True)
    rejectionReason = serializers.CharField(source='rejection_reason', read_only=True, allow_null=True)
    status = serializers.CharField(read_only=True)
    studentFeeAssignmentId = serializers.PrimaryKeyRelatedField(
        source='student_fee_assignment',
        read_only=True
    )
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = CustomFeeRequest
        fields = [
            'customFeeRequestId', 'studentSpc', 'studentName', 'requestedById',
            'requestedByName', 'feeTypeId', 'feeTypeName', 'feeTypeCode',
            'description', 'amount', 'dueDate', 'termId', 'termName', 'acadyr',
            'approved', 'approvedById', 'approvedByName', 'approvedAt',
            'rejectionReason', 'status', 'studentFeeAssignmentId', 'notes',
            'createdAt', 'updatedAt'
        ]
        read_only_fields = [
            'customFeeRequestId', 'studentSpc', 'studentName', 'requestedById',
            'requestedByName', 'feeTypeName', 'feeTypeCode', 'termName',
            'approved', 'approvedById', 'approvedByName', 'approvedAt',
            'rejectionReason', 'status', 'studentFeeAssignmentId',
            'createdAt', 'updatedAt'
        ]

    def get_studentName(self, obj):
        return obj.student.get_full_name()

    def validate_amount(self, value):
        """Ensure amount is positive"""
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0")
        return value

    def validate_fee_type(self, value):
        """Ensure fee type is not tuition"""
        if value.is_tuition:
            raise serializers.ValidationError("Custom fees cannot use tuition fee types")
        return value


class CustomFeeRequestCreateSerializer(serializers.Serializer):
    """Serializer for creating custom fee requests"""
    studentSpc = serializers.CharField(max_length=20)
    feeTypeId = serializers.IntegerField()
    description = serializers.CharField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    dueDate = serializers.DateField(required=False, allow_null=True)
    termId = serializers.IntegerField(required=False, allow_null=True)
    acadyr = serializers.ChoiceField(choices=[(y, y) for y, _ in ACADEMIC_YEAR_CHOICES], default='2025/2026')
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    def validate_studentSpc(self, value):
        """Validate that the SPC exists"""
        if not Student.objects.filter(spc=value).exists():
            raise serializers.ValidationError("Invalid SPC - no student found with this code")
        return value

    def validate_feeTypeId(self, value):
        """Validate that fee type exists and is not tuition"""
        try:
            fee_type = FeeType.objects.get(id=value)
            if fee_type.is_tuition:
                raise serializers.ValidationError("Custom fees cannot use tuition fee types")
            if fee_type.is_active != 1:
                raise serializers.ValidationError("Fee type is not active")
        except FeeType.DoesNotExist:
            raise serializers.ValidationError("Fee type not found")
        return value

    def validate_termId(self, value):
        """Validate that term exists"""
        if value is not None:
            if not Term.objects.filter(id=value).exists():
                raise serializers.ValidationError("Term not found")
        return value

    def validate_amount(self, value):
        """Ensure amount is positive"""
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0")
        return value


class BulkCustomFeeRequestSerializer(serializers.Serializer):
    """Serializer for bulk creating custom fee requests"""
    studentSpcs = serializers.ListField(
        child=serializers.CharField(max_length=20),
        min_length=1
    )
    feeTypeId = serializers.IntegerField()
    description = serializers.CharField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    dueDate = serializers.DateField(required=False, allow_null=True)
    termId = serializers.IntegerField(required=False, allow_null=True)
    acadyr = serializers.ChoiceField(choices=[(y, y) for y, _ in ACADEMIC_YEAR_CHOICES], default='2025/2026')
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    def validate_studentSpcs(self, value):
        """Validate that all SPCs exist"""
        invalid_spcs = []
        for spc in value:
            if not Student.objects.filter(spc=spc).exists():
                invalid_spcs.append(spc)
        
        if invalid_spcs:
            raise serializers.ValidationError(
                f"Invalid SPCs found: {', '.join(invalid_spcs)}"
            )
        return value

    def validate_feeTypeId(self, value):
        """Validate that fee type exists and is not tuition"""
        try:
            fee_type = FeeType.objects.get(id=value)
            if fee_type.is_tuition:
                raise serializers.ValidationError("Custom fees cannot use tuition fee types")
            if fee_type.is_active != 1:
                raise serializers.ValidationError("Fee type is not active")
        except FeeType.DoesNotExist:
            raise serializers.ValidationError("Fee type not found")
        return value

    def validate_termId(self, value):
        """Validate that term exists"""
        if value is not None:
            if not Term.objects.filter(id=value).exists():
                raise serializers.ValidationError("Term not found")
        return value

    def validate_amount(self, value):
        """Ensure amount is positive"""
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0")
        return value


class CustomFeeApprovalSerializer(serializers.Serializer):
    """Serializer for approving custom fee requests"""
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)


class CustomFeeRejectionSerializer(serializers.Serializer):
    """Serializer for rejecting custom fee requests"""
    rejectionReason = serializers.CharField(required=True)


class TransportFeeAssignmentSerializer(serializers.ModelSerializer):
    """Serializer for Transport Fee Assignment"""
    transportFeeAssignmentId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    studentTransportBookingId = serializers.PrimaryKeyRelatedField(
        source='student_transport_booking.id',
        read_only=True
    )
    studentSpc = serializers.CharField(source='student.spc', read_only=True)
    studentName = serializers.SerializerMethodField()
    tpc = serializers.CharField(source='student_transport_booking.tpc', read_only=True)
    termId = serializers.PrimaryKeyRelatedField(source='term.id', read_only=True)
    termName = serializers.CharField(source='term.name', read_only=True)
    acadyr = serializers.CharField(read_only=True)
    routeId = serializers.PrimaryKeyRelatedField(source='route.id', read_only=True)
    routeName = serializers.CharField(source='route.name', read_only=True)
    transportTypeId = serializers.PrimaryKeyRelatedField(source='transport_type.id', read_only=True)
    transportTypeName = serializers.CharField(source='transport_type.name', read_only=True)
    amountDue = serializers.DecimalField(source='amount_due', max_digits=10, decimal_places=2, read_only=True)
    amountPaid = serializers.DecimalField(source='amount_paid', max_digits=10, decimal_places=2, read_only=True)
    balance = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    dueDate = serializers.DateField(source='due_date', read_only=True)
    status = serializers.CharField(read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = TransportFeeAssignment
        fields = [
            'transportFeeAssignmentId', 'studentTransportBookingId', 'studentSpc',
            'studentName', 'tpc', 'termId', 'termName', 'acadyr', 'routeId',
            'routeName', 'transportTypeId', 'transportTypeName',
            'amountDue', 'amountPaid', 'balance', 'dueDate',
            'status', 'createdAt', 'updatedAt'
        ]

    def get_studentName(self, obj):
        return obj.student.get_full_name()


class TransportFeeSummarySerializer(serializers.Serializer):
    """Serializer for transport fee summary"""
    studentSpc = serializers.CharField()
    studentName = serializers.CharField()
    tpc = serializers.CharField()
    totalDue = serializers.DecimalField(max_digits=12, decimal_places=2)
    totalPaid = serializers.DecimalField(max_digits=12, decimal_places=2)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2)
    assignments = TransportFeeAssignmentSerializer(many=True)


class TransportReconciliationSerializer(serializers.Serializer):
    """Serializer for transport reconciliation report"""
    totalRevenue = serializers.DecimalField(max_digits=12, decimal_places=2)
    totalExpenditure = serializers.DecimalField(max_digits=12, decimal_places=2)
    netBalance = serializers.DecimalField(max_digits=12, decimal_places=2)
    revenueBreakdown = serializers.DictField()
    expenditureBreakdown = serializers.DictField()
    routeBreakdown = serializers.ListField()
    paymentStats = serializers.DictField()


# ============================================================================
# BUDGET & PROCUREMENT SERIALIZERS
# ============================================================================

class DepartmentSerializer(serializers.ModelSerializer):
    """Serializer for Department (from bootstrap)"""
    departmentId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    headOfDepartmentId = serializers.PrimaryKeyRelatedField(
        source='head_of_department',
        read_only=True
    )
    headOfDepartmentName = serializers.SerializerMethodField()
    isActive = serializers.BooleanField(source='is_active')
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = Department
        fields = [
            'departmentId', 'name', 'code', 'headOfDepartmentId',
            'headOfDepartmentName', 'description', 'isActive',
            'createdAt', 'updatedAt'
        ]
        read_only_fields = ['departmentId', 'headOfDepartmentName', 'createdAt', 'updatedAt']

    def get_headOfDepartmentName(self, obj):
        if obj.head_of_department:
            return obj.head_of_department.get_full_name()
        return None


class BudgetLineItemSerializer(serializers.ModelSerializer):
    """Serializer for Budget Line Item"""
    lineItemId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    budgetId = serializers.PrimaryKeyRelatedField(
        source='budget',
        queryset=DepartmentalBudget.objects.all(),
        write_only=True
    )
    allocatedAmount = serializers.DecimalField(
        source='allocated_amount',
        max_digits=12,
        decimal_places=2
    )
    spentAmount = serializers.DecimalField(
        source='spent_amount',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    committedAmount = serializers.DecimalField(
        source='committed_amount',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    availableBalance = serializers.DecimalField(
        source='available_balance',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = BudgetLineItem
        fields = [
            'lineItemId', 'budgetId', 'category', 'description',
            'allocatedAmount', 'spentAmount', 'committedAmount',
            'availableBalance', 'createdAt', 'updatedAt'
        ]
        read_only_fields = [
            'lineItemId', 'spentAmount', 'committedAmount',
            'availableBalance', 'createdAt', 'updatedAt'
        ]


class DepartmentalBudgetSerializer(serializers.ModelSerializer):
    """Serializer for Departmental Budget"""
    budgetId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    departmentId = serializers.PrimaryKeyRelatedField(
        source='department',
        queryset=Department.objects.all(),
        write_only=True
    )
    departmentName = serializers.CharField(source='department.name', read_only=True)
    departmentCode = serializers.CharField(source='department.code', read_only=True)
    fiscalYear = serializers.CharField(source='fiscal_year')
    totalAmount = serializers.DecimalField(
        source='total_amount',
        max_digits=14,
        decimal_places=2
    )
    amountSpent = serializers.DecimalField(
        source='amount_spent',
        max_digits=14,
        decimal_places=2,
        read_only=True
    )
    amountCommitted = serializers.DecimalField(
        source='amount_committed',
        max_digits=14,
        decimal_places=2,
        read_only=True
    )
    availableBalance = serializers.DecimalField(
        source='available_balance',
        max_digits=14,
        decimal_places=2,
        read_only=True
    )
    utilizationPercentage = serializers.FloatField(
        source='utilization_percentage',
        read_only=True
    )
    approvedById = serializers.PrimaryKeyRelatedField(
        source='approved_by',
        read_only=True
    )
    approvedByName = serializers.SerializerMethodField()
    approvedAt = serializers.DateTimeField(source='approved_at', read_only=True)
    lineItems = BudgetLineItemSerializer(source='line_items', many=True, read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = DepartmentalBudget
        fields = [
            'budgetId', 'departmentId', 'departmentName', 'departmentCode',
            'acadyr', 'fiscalYear', 'totalAmount', 'amountSpent',
            'amountCommitted', 'availableBalance', 'utilizationPercentage',
            'status', 'approvedById', 'approvedByName', 'approvedAt',
            'notes', 'lineItems', 'createdAt', 'updatedAt'
        ]
        read_only_fields = [
            'budgetId', 'departmentName', 'departmentCode', 'amountSpent',
            'amountCommitted', 'availableBalance', 'utilizationPercentage',
            'approvedById', 'approvedByName', 'approvedAt', 'lineItems',
            'createdAt', 'updatedAt'
        ]

    def get_approvedByName(self, obj):
        if obj.approved_by:
            return obj.approved_by.full_name or obj.approved_by.get_full_name()
        return None


class RequisitionItemSerializer(serializers.ModelSerializer):
    """Serializer for Requisition Item"""
    itemId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    requisitionId = serializers.PrimaryKeyRelatedField(
        source='requisition',
        queryset=Requisition.objects.all(),
        write_only=True,
        required=False
    )
    itemName = serializers.CharField(source='item_name', max_length=255)
    estimatedUnitPrice = serializers.DecimalField(
        source='estimated_unit_price',
        max_digits=10,
        decimal_places=2
    )
    actualUnitPrice = serializers.DecimalField(
        source='actual_unit_price',
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True
    )
    estimatedTotal = serializers.DecimalField(
        source='estimated_total',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    actualTotal = serializers.DecimalField(
        source='actual_total',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = RequisitionItem
        fields = [
            'itemId', 'requisitionId', 'itemName', 'description',
            'quantity', 'unit', 'estimatedUnitPrice', 'actualUnitPrice',
            'estimatedTotal', 'actualTotal', 'createdAt', 'updatedAt'
        ]
        read_only_fields = ['itemId', 'estimatedTotal', 'actualTotal', 'createdAt', 'updatedAt']


class RequisitionSerializer(serializers.ModelSerializer):
    """Serializer for Requisition"""
    requisitionId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    requisitionNumber = serializers.CharField(source='requisition_number', read_only=True)
    departmentId = serializers.PrimaryKeyRelatedField(
        source='department',
        queryset=Department.objects.all(),
        write_only=True
    )
    departmentName = serializers.CharField(source='department.name', read_only=True)
    budgetId = serializers.PrimaryKeyRelatedField(
        source='budget',
        queryset=DepartmentalBudget.objects.all(),
        required=False,
        allow_null=True
    )
    budgetFiscalYear = serializers.CharField(source='budget.fiscal_year', read_only=True)
    budgetLineItemId = serializers.PrimaryKeyRelatedField(
        source='budget_line_item',
        queryset=BudgetLineItem.objects.all(),
        required=False,
        allow_null=True
    )
    budgetLineItemCategory = serializers.CharField(
        source='budget_line_item.category',
        read_only=True
    )
    requestedById = serializers.PrimaryKeyRelatedField(
        source='requested_by',
        read_only=True
    )
    requestedByName = serializers.SerializerMethodField()
    totalAmount = serializers.DecimalField(
        source='total_amount',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    neededByDate = serializers.DateField(source='needed_by_date', required=False, allow_null=True)

    # HoD Approval
    hodApprovedById = serializers.PrimaryKeyRelatedField(
        source='hod_approved_by',
        read_only=True
    )
    hodApprovedByName = serializers.SerializerMethodField()
    hodApprovedAt = serializers.DateTimeField(source='hod_approved_at', read_only=True)
    hodRejectionReason = serializers.CharField(source='hod_rejection_reason', read_only=True)

    # Finance Approval
    financeApprovedById = serializers.PrimaryKeyRelatedField(
        source='finance_approved_by',
        read_only=True
    )
    financeApprovedByName = serializers.SerializerMethodField()
    financeApprovedAt = serializers.DateTimeField(source='finance_approved_at', read_only=True)
    financeRejectionReason = serializers.CharField(source='finance_rejection_reason', read_only=True)

    # Fulfillment
    fulfilledById = serializers.PrimaryKeyRelatedField(source='fulfilled_by', read_only=True)
    fulfilledByName = serializers.SerializerMethodField()
    fulfilledAt = serializers.DateTimeField(source='fulfilled_at', read_only=True)

    items = RequisitionItemSerializer(many=True, read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = Requisition
        fields = [
            'requisitionId', 'requisitionNumber', 'departmentId', 'departmentName',
            'budgetId', 'budgetFiscalYear', 'budgetLineItemId', 'budgetLineItemCategory',
            'requestedById', 'requestedByName', 'title', 'description', 'justification',
            'totalAmount', 'priority', 'status', 'neededByDate',
            'hodApprovedById', 'hodApprovedByName', 'hodApprovedAt', 'hodRejectionReason',
            'financeApprovedById', 'financeApprovedByName', 'financeApprovedAt', 'financeRejectionReason',
            'fulfilledById', 'fulfilledByName', 'fulfilledAt',
            'notes', 'items', 'createdAt', 'updatedAt'
        ]
        read_only_fields = [
            'requisitionId', 'requisitionNumber', 'departmentName',
            'budgetFiscalYear', 'budgetLineItemCategory',
            'requestedById', 'requestedByName', 'totalAmount',
            'hodApprovedById', 'hodApprovedByName', 'hodApprovedAt', 'hodRejectionReason',
            'financeApprovedById', 'financeApprovedByName', 'financeApprovedAt', 'financeRejectionReason',
            'fulfilledById', 'fulfilledByName', 'fulfilledAt',
            'items', 'createdAt', 'updatedAt'
        ]

    def get_requestedByName(self, obj):
        if obj.requested_by:
            return obj.requested_by.full_name or obj.requested_by.get_full_name()
        return None

    def get_hodApprovedByName(self, obj):
        if obj.hod_approved_by:
            return obj.hod_approved_by.full_name or obj.hod_approved_by.get_full_name()
        return None

    def get_financeApprovedByName(self, obj):
        if obj.finance_approved_by:
            return obj.finance_approved_by.full_name or obj.finance_approved_by.get_full_name()
        return None

    def get_fulfilledByName(self, obj):
        if obj.fulfilled_by:
            return obj.fulfilled_by.full_name or obj.fulfilled_by.get_full_name()
        return None


class RequisitionCreateSerializer(serializers.Serializer):
    """Serializer for creating requisitions with items"""
    departmentId = serializers.IntegerField()
    budgetId = serializers.IntegerField(required=False, allow_null=True)
    budgetLineItemId = serializers.IntegerField(required=False, allow_null=True)
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    justification = serializers.CharField()
    priority = serializers.ChoiceField(
        choices=['Low', 'Medium', 'High', 'Urgent'],
        default='Medium'
    )
    neededByDate = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    items = serializers.ListField(
        child=serializers.DictField(),
        min_length=1
    )

    def validate_departmentId(self, value):
        if not Department.objects.filter(id=value, is_active=True).exists():
            raise serializers.ValidationError("Department not found or inactive")
        return value

    def validate_budgetId(self, value):
        if value is not None:
            if not DepartmentalBudget.objects.filter(id=value, status='Active').exists():
                raise serializers.ValidationError("Budget not found or not active")
        return value

    def validate_items(self, value):
        for i, item in enumerate(value):
            if 'itemName' not in item:
                raise serializers.ValidationError(f"Item {i+1} must have 'itemName'")
            if 'quantity' not in item:
                raise serializers.ValidationError(f"Item {i+1} must have 'quantity'")
            if 'estimatedUnitPrice' not in item:
                raise serializers.ValidationError(f"Item {i+1} must have 'estimatedUnitPrice'")
            if float(item['quantity']) <= 0:
                raise serializers.ValidationError(f"Item {i+1} quantity must be positive")
            if float(item['estimatedUnitPrice']) <= 0:
                raise serializers.ValidationError(f"Item {i+1} price must be positive")
        return value


class RequisitionApprovalSerializer(serializers.Serializer):
    """Serializer for approving/rejecting requisitions"""
    action = serializers.ChoiceField(choices=['approve', 'reject'])
    rejectionReason = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    def validate(self, data):
        if data['action'] == 'reject' and not data.get('rejectionReason'):
            raise serializers.ValidationError({
                'rejectionReason': 'Rejection reason is required when rejecting'
            })
        return data


# ============================================================================
# PAYROLL SERIALIZERS
# ============================================================================

class PayrollDeductionTypeSerializer(serializers.ModelSerializer):
    """Serializer for Payroll Deduction Type"""
    deductionTypeId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    itemType = serializers.ChoiceField(source='item_type', choices=['Allowance', 'Deduction'])
    defaultAmount = serializers.DecimalField(
        source='default_amount',
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True
    )
    isPercentage = serializers.BooleanField(source='is_percentage', default=False)
    percentageValue = serializers.DecimalField(
        source='percentage_value',
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True
    )
    isMandatory = serializers.BooleanField(source='is_mandatory', default=False)
    isActive = serializers.BooleanField(source='is_active', default=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = PayrollDeductionType
        fields = [
            'deductionTypeId', 'name', 'code', 'itemType',
            'defaultAmount', 'isPercentage', 'percentageValue',
            'isMandatory', 'isActive', 'description',
            'createdAt', 'updatedAt'
        ]
        read_only_fields = ['deductionTypeId', 'createdAt', 'updatedAt']


class PayrollLineItemSerializer(serializers.ModelSerializer):
    """Serializer for Payroll Line Item"""
    lineItemId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    payrollId = serializers.PrimaryKeyRelatedField(
        source='payroll',
        queryset=StaffPayroll.objects.all(),
        write_only=True,
        required=False
    )
    itemType = serializers.ChoiceField(source='item_type', choices=['Allowance', 'Deduction'])
    isPercentage = serializers.BooleanField(source='is_percentage', default=False)
    percentageValue = serializers.DecimalField(
        source='percentage_value',
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True
    )
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = PayrollLineItem
        fields = [
            'lineItemId', 'payrollId', 'itemType', 'name', 'amount',
            'isPercentage', 'percentageValue', 'description',
            'createdAt', 'updatedAt'
        ]
        read_only_fields = ['lineItemId', 'createdAt', 'updatedAt']


class StaffPayrollSerializer(serializers.ModelSerializer):
    """Serializer for Staff Payroll"""
    payrollId = serializers.PrimaryKeyRelatedField(source='id', read_only=True)
    staffId = serializers.PrimaryKeyRelatedField(
        source='staff',
        read_only=True
    )
    staffName = serializers.SerializerMethodField()
    staffEmail = serializers.CharField(source='staff.email', read_only=True)
    departmentId = serializers.PrimaryKeyRelatedField(
        source='department',
        queryset=Department.objects.all(),
        required=False,
        allow_null=True
    )
    departmentName = serializers.CharField(source='department.name', read_only=True)
    payrollMonth = serializers.DateField(source='payroll_month')
    basicSalary = serializers.DecimalField(
        source='basic_salary',
        max_digits=12,
        decimal_places=2
    )
    totalAllowances = serializers.DecimalField(
        source='total_allowances',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    totalDeductions = serializers.DecimalField(
        source='total_deductions',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    grossSalary = serializers.DecimalField(
        source='gross_salary',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    netSalary = serializers.DecimalField(
        source='net_salary',
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    approvedById = serializers.PrimaryKeyRelatedField(source='approved_by', read_only=True)
    approvedByName = serializers.SerializerMethodField()
    approvedAt = serializers.DateTimeField(source='approved_at', read_only=True)
    paidAt = serializers.DateTimeField(source='paid_at', read_only=True)
    paymentReference = serializers.CharField(
        source='payment_reference',
        required=False,
        allow_null=True,
        allow_blank=True
    )
    lineItems = PayrollLineItemSerializer(source='line_items', many=True, read_only=True)
    createdAt = serializers.DateTimeField(source='created_at', read_only=True)
    updatedAt = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = StaffPayroll
        fields = [
            'payrollId', 'staffId', 'staffName', 'staffEmail',
            'departmentId', 'departmentName', 'payrollMonth',
            'basicSalary', 'totalAllowances', 'totalDeductions',
            'grossSalary', 'netSalary', 'status',
            'approvedById', 'approvedByName', 'approvedAt',
            'paidAt', 'paymentReference', 'notes',
            'lineItems', 'createdAt', 'updatedAt'
        ]
        read_only_fields = [
            'payrollId', 'staffId', 'staffName', 'staffEmail',
            'departmentName', 'totalAllowances', 'totalDeductions',
            'grossSalary', 'netSalary', 'approvedById', 'approvedByName',
            'approvedAt', 'paidAt', 'lineItems', 'createdAt', 'updatedAt'
        ]

    def get_staffName(self, obj):
        return obj.staff.full_name or obj.staff.get_full_name()

    def get_approvedByName(self, obj):
        if obj.approved_by:
            return obj.approved_by.full_name or obj.approved_by.get_full_name()
        return None


class PayrollCreateSerializer(serializers.Serializer):
    """Serializer for creating payroll with line items"""
    staffId = serializers.IntegerField()
    departmentId = serializers.IntegerField(required=False, allow_null=True)
    payrollMonth = serializers.DateField()
    basicSalary = serializers.DecimalField(max_digits=12, decimal_places=2)
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    lineItems = serializers.ListField(
        child=serializers.DictField(),
        required=False,
        default=list
    )

    def validate_lineItems(self, value):
        for i, item in enumerate(value):
            if 'itemType' not in item:
                raise serializers.ValidationError(f"Line item {i+1} must have 'itemType'")
            if item['itemType'] not in ['Allowance', 'Deduction']:
                raise serializers.ValidationError(f"Line item {i+1} itemType must be 'Allowance' or 'Deduction'")
            if 'name' not in item:
                raise serializers.ValidationError(f"Line item {i+1} must have 'name'")
            if 'amount' not in item:
                raise serializers.ValidationError(f"Line item {i+1} must have 'amount'")
            if float(item['amount']) <= 0:
                raise serializers.ValidationError(f"Line item {i+1} amount must be positive")
        return value


class PayrollApprovalSerializer(serializers.Serializer):
    """Serializer for approving payroll"""
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)


class PayrollPaymentSerializer(serializers.Serializer):
    """Serializer for marking payroll as paid"""
    paymentReference = serializers.CharField(max_length=255)
    notes = serializers.CharField(required=False, allow_null=True, allow_blank=True)


class BulkPayrollGenerateSerializer(serializers.Serializer):
    """Serializer for bulk payroll generation"""
    departmentId = serializers.IntegerField(required=False, allow_null=True)
    payrollMonth = serializers.DateField()
    applyMandatoryDeductions = serializers.BooleanField(default=True)


# ============================================================================
# FINANCIAL REPORTS SERIALIZERS
# ============================================================================

class FinancialSummarySerializer(serializers.Serializer):
    """Serializer for financial summary report"""
    totalRevenue = serializers.DecimalField(max_digits=14, decimal_places=2)
    totalExpenditure = serializers.DecimalField(max_digits=14, decimal_places=2)
    netIncome = serializers.DecimalField(max_digits=14, decimal_places=2)
    revenueByCategory = serializers.DictField()
    expenditureByCategory = serializers.DictField()
    monthlyTrend = serializers.ListField()


class BudgetVsActualSerializer(serializers.Serializer):
    """Serializer for budget vs actual report"""
    departmentName = serializers.CharField()
    budgetedAmount = serializers.DecimalField(max_digits=14, decimal_places=2)
    actualSpent = serializers.DecimalField(max_digits=14, decimal_places=2)
    variance = serializers.DecimalField(max_digits=14, decimal_places=2)
    variancePercentage = serializers.FloatField()
    status = serializers.CharField()


class PayrollSummarySerializer(serializers.Serializer):
    """Serializer for payroll summary report"""
    month = serializers.DateField()
    totalBasicSalary = serializers.DecimalField(max_digits=14, decimal_places=2)
    totalAllowances = serializers.DecimalField(max_digits=14, decimal_places=2)
    totalDeductions = serializers.DecimalField(max_digits=14, decimal_places=2)
    totalGrossSalary = serializers.DecimalField(max_digits=14, decimal_places=2)
    totalNetSalary = serializers.DecimalField(max_digits=14, decimal_places=2)
    employeeCount = serializers.IntegerField()
    departmentBreakdown = serializers.ListField()

