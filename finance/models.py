from django.core.exceptions import ValidationError
from django.db import models

from accounts.models import User
from bootstrap.models import Department, SchoolClass
from enrollment.models import ACADEMIC_YEAR_CHOICES, Student, Term
from enrollment.utils.mixins import UniqueIDModelMixin


class FeeType(UniqueIDModelMixin):
    """Fee Type Model - e.g., Tuition, Transport, Boarding, Pocket Money"""
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, unique=True)
    is_tuition = models.BooleanField(default=False, help_text="True if this is a tuition fee type")
    description = models.TextField(null=True, blank=True)
    is_active = models.IntegerField(
        default=1,
        choices=[(0, 'Inactive'), (1, 'Active')],
        help_text="1 = Active, 0 = Inactive"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['is_active']),
        ]
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"


class FeeStructure(UniqueIDModelMixin):
    """Fee Structure Model - Defines fees per class/term/academic year"""
    name = models.CharField(max_length=255)
    fee_type = models.ForeignKey(FeeType, on_delete=models.PROTECT, related_name='fee_structures')
    school_class = models.ForeignKey(
        SchoolClass,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fee_structures',
        help_text="Nullable for non-tuition fees that apply to all classes"
    )
    term = models.ForeignKey(
        Term,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fee_structures',
        help_text="Nullable for annual fees"
    )
    acadyr = models.CharField(
        max_length=20,
        choices=ACADEMIC_YEAR_CHOICES,
        default='2025/2026'
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    is_mandatory = models.BooleanField(default=True)
    description = models.TextField(null=True, blank=True)
    is_active = models.IntegerField(
        default=0,
        choices=[(0, 'Inactive'), (1, 'Active')],
        help_text="1 = Active (auto-assign), 0 = Inactive"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['fee_type', 'school_class', 'term', 'acadyr']),
            models.Index(fields=['is_active']),
            models.Index(fields=['acadyr']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} - {self.amount}"

    def clean(self):
        """Validate that amount is positive"""
        if self.amount <= 0:
            raise ValidationError("Amount must be greater than 0")


class StudentFeeAssignment(UniqueIDModelMixin):
    """Student Fee Assignment Model - Links students to fee structures"""
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        to_field='spc',
        related_name='fee_assignments'
    )
    fee_structure = models.ForeignKey(
        FeeStructure,
        on_delete=models.PROTECT,
        related_name='student_assignments',
        null=True,
        blank=True,
        help_text="Nullable for custom fees that don't have a fee structure"
    )
    term = models.ForeignKey(Term, on_delete=models.SET_NULL, null=True)
    acadyr = models.CharField(
        max_length=20,
        choices=ACADEMIC_YEAR_CHOICES,
        default='2025/2026'
    )
    amount_due = models.DecimalField(max_digits=10, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    balance = models.DecimalField(max_digits=10, decimal_places=2, editable=False)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ('Pending', 'Pending'),
            ('Partially Paid', 'Partially Paid'),
            ('Fully Paid', 'Fully Paid'),
            ('Overdue', 'Overdue'),
        ],
        default='Pending'
    )
    auto_assigned = models.BooleanField(
        default=False,
        help_text="True if assigned automatically via fee structure activation"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['student', 'status']),
            models.Index(fields=['term', 'acadyr']),
            models.Index(fields=['fee_structure']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        fee_name = self.fee_structure.name if self.fee_structure else "Custom Fee"
        return f"{self.student.get_full_name()} - {fee_name} - Balance: {self.balance}"

    def save(self, *args, **kwargs):
        """Calculate balance before saving"""
        self.balance = self.amount_due - self.amount_paid
        
        # Update status based on payment
        if self.amount_paid >= self.amount_due:
            self.status = 'Fully Paid'
        elif self.amount_paid > 0:
            self.status = 'Partially Paid'
        else:
            self.status = 'Pending'
            
        super().save(*args, **kwargs)


class Payment(UniqueIDModelMixin):
    """Payment Model - Tracks all incoming payments"""
    payment_reference = models.CharField(
        max_length=255,
        unique=True,
        help_text="Unique payment reference from bank/gateway (PRN)"
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        to_field='spc',
        related_name='payments',
        help_text="Linked student - null if SPC is invalid"
    )
    spc = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        help_text="Student Payment Code - for tuition/custom fees"
    )
    tpc = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        help_text="Transport Payment Code - for transport fees"
    )
    botpc = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        help_text="BOT Payment Code - for BOT clearance"
    )
    apc = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        help_text="Admission Payment Code - for admission fees (application_code)"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateTimeField()
    payment_method = models.CharField(
        max_length=50,
        choices=[
            ('Bank Transfer', 'Bank Transfer'),
            ('Mobile Money', 'Mobile Money'),
            ('Card', 'Card'),
        ],
        default='Bank Transfer'
    )
    payment_channel = models.CharField(
        max_length=100,
        help_text="Bank name or payment gateway name"
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('Valid', 'Valid'),
            ('Pending Validation', 'Pending Validation'),
            ('Invalid', 'Invalid'),
            ('Suspense', 'Suspense'),
        ],
        default='Pending Validation'
    )
    validation_status = models.CharField(
        max_length=20,
        choices=[
            ('Auto Validated', 'Auto Validated'),
            ('Manual Review', 'Manual Review'),
            ('Rejected', 'Rejected'),
        ],
        null=True,
        blank=True
    )
    validated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='validated_payments',
        help_text="User who manually validated the payment"
    )
    validated_at = models.DateTimeField(null=True, blank=True)
    webhook_data = models.JSONField(
        default=dict,
        help_text="Raw webhook payload for audit trail"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['payment_reference']),
            models.Index(fields=['spc', 'status']),
            models.Index(fields=['tpc', 'status']),
            models.Index(fields=['botpc', 'status']),
            models.Index(fields=['apc', 'status']),
            models.Index(fields=['student', 'payment_date']),
            models.Index(fields=['status', 'validation_status']),
            models.Index(fields=['payment_date']),
        ]
        ordering = ['-payment_date']

    def __str__(self):
        return f"{self.payment_reference} - {self.amount} - {self.status}"
    
    def clean(self):
        """Validate that exactly one of spc, tpc, botpc, or apc is provided"""
        codes = [self.spc, self.tpc, self.botpc, self.apc]
        filled = [c for c in codes if c]

        if len(filled) == 0:
            raise ValidationError("Payment must have exactly one payment code (SPC, TPC, BOTPC, or APC)")
        if len(filled) > 1:
            raise ValidationError("Payment cannot have multiple payment codes (SPC, TPC, BOTPC, APC)")


class PaymentAllocation(UniqueIDModelMixin):
    """Payment Allocation Model - Links payments to specific fee assignments"""
    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name='allocations'
    )
    student_fee_assignment = models.ForeignKey(
        StudentFeeAssignment,
        on_delete=models.CASCADE,
        related_name='payment_allocations',
        null=True,
        blank=True,
        help_text="For tuition/custom fees"
    )
    transport_fee_assignment = models.ForeignKey(
        'TransportFeeAssignment',
        on_delete=models.CASCADE,
        related_name='payment_allocations',
        null=True,
        blank=True,
        help_text="For transport fees"
    )
    bot_clearance_assignment = models.ForeignKey(
        'bot.BotClearanceAssignment',
        on_delete=models.CASCADE,
        related_name='payment_allocations',
        null=True,
        blank=True,
        help_text="For BOT clearance fees"
    )
    amount_allocated = models.DecimalField(max_digits=10, decimal_places=2)
    allocation_date = models.DateTimeField(auto_now_add=True)
    allocated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payment_allocations',
        help_text="User who manually allocated - null for auto-allocation"
    )
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['payment']),
            models.Index(fields=['student_fee_assignment']),
            models.Index(fields=['transport_fee_assignment']),
            models.Index(fields=['bot_clearance_assignment']),
            models.Index(fields=['allocation_date']),
        ]
        ordering = ['-allocation_date']

    def __str__(self):
        if self.student_fee_assignment:
            fee_name = self.student_fee_assignment.fee_structure.name if self.student_fee_assignment.fee_structure else "Custom Fee"
            return f"{self.payment.payment_reference} -> {fee_name}: {self.amount_allocated}"
        elif self.transport_fee_assignment:
            route_name = self.transport_fee_assignment.route.name if self.transport_fee_assignment.route else "Transport"
            return f"{self.payment.payment_reference} -> Transport ({route_name}): {self.amount_allocated}"
        elif self.bot_clearance_assignment:
            botpc = self.bot_clearance_assignment.botpc
            return f"{self.payment.payment_reference} -> BOT ({botpc}): {self.amount_allocated}"
        return f"{self.payment.payment_reference} -> Unallocated: {self.amount_allocated}"
    
    def clean(self):
        """Validate that exactly one assignment type is set"""
        assignments = [
            self.student_fee_assignment,
            self.transport_fee_assignment,
            self.bot_clearance_assignment
        ]
        filled = [a for a in assignments if a is not None]

        if len(filled) == 0:
            raise ValidationError("Must allocate to either student fee, transport fee, or BOT clearance")
        if len(filled) > 1:
            raise ValidationError("Cannot allocate to multiple assignment types simultaneously")


class SuspenseAccount(UniqueIDModelMixin):
    """Suspense Account Model - Tracks payments that couldn't be auto-validated"""
    payment = models.OneToOneField(
        Payment,
        on_delete=models.CASCADE,
        related_name='suspense_entry'
    )
    reason = models.CharField(
        max_length=50,
        choices=[
            ('Invalid SPC', 'Invalid SPC'),
            ('No Matching Student', 'No Matching Student'),
            ('Duplicate Payment', 'Duplicate Payment'),
            ('Other', 'Other'),
        ]
    )
    description = models.TextField(help_text="Detailed description of the issue")
    resolved = models.BooleanField(default=False)
    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_suspense_accounts'
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['resolved', 'created_at']),
            models.Index(fields=['payment']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        status = "Resolved" if self.resolved else "Pending"
        return f"Suspense: {self.payment.payment_reference} - {self.reason} ({status})"


class DailyReconciliation(UniqueIDModelMixin):
    """Daily Reconciliation Model - Tracks daily payment reconciliation"""
    reconciliation_date = models.DateField(unique=True)
    total_payments = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text="Total amount of all payments"
    )
    total_valid_payments = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text="Total amount of valid payments"
    )
    total_suspense_payments = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text="Total amount in suspense"
    )
    payment_count = models.IntegerField(default=0)
    suspense_count = models.IntegerField(default=0)
    reconciled_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='reconciliations'
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('In Progress', 'In Progress'),
            ('Completed', 'Completed'),
            ('Requires Review', 'Requires Review'),
        ],
        default='In Progress'
    )
    notes = models.TextField(null=True, blank=True)
    bank_statement_file = models.FileField(
        upload_to='finance/reconciliation/',
        null=True,
        blank=True,
        help_text="Bank statement upload for comparison"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['reconciliation_date']),
            models.Index(fields=['status', 'reconciliation_date']),
        ]
        ordering = ['-reconciliation_date']

    def __str__(self):
        return f"Reconciliation {self.reconciliation_date} - {self.status}"


class CustomFeeRequest(UniqueIDModelMixin):
    """Custom Fee Request Model - Handles one-off fees for students (trips, special activities, etc.)"""
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        to_field='spc',
        related_name='custom_fee_requests',
        help_text="Student for whom the custom fee is requested"
    )
    requested_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='requested_custom_fees',
        help_text="Teacher/Headteacher who requested the custom fee"
    )
    fee_type = models.ForeignKey(
        FeeType,
        on_delete=models.PROTECT,
        related_name='custom_fee_requests',
        help_text="Type of custom fee (must be non-tuition)"
    )
    description = models.TextField(
        help_text="Detailed description of the custom fee (e.g., 'Science fair trip to Nairobi')"
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Amount to be charged"
    )
    due_date = models.DateField(
        null=True,
        blank=True,
        help_text="Payment due date"
    )
    term = models.ForeignKey(
        Term,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='custom_fee_requests',
        help_text="Term for which this fee is applicable"
    )
    acadyr = models.CharField(
        max_length=20,
        choices=ACADEMIC_YEAR_CHOICES,
        default='2025/2026',
        help_text="Academic year for this custom fee"
    )
    approved = models.BooleanField(
        default=False,
        help_text="Whether the fee has been approved"
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_custom_fees',
        help_text="Finance officer who approved the fee"
    )
    approved_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the fee was approved"
    )
    rejection_reason = models.TextField(
        null=True,
        blank=True,
        help_text="Reason for rejection if status is Rejected"
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('Pending', 'Pending'),
            ('Approved', 'Approved'),
            ('Rejected', 'Rejected'),
        ],
        default='Pending',
        help_text="Current status of the custom fee request"
    )
    student_fee_assignment = models.ForeignKey(
        StudentFeeAssignment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='custom_fee_request',
        help_text="Created fee assignment after approval"
    )
    notes = models.TextField(
        null=True,
        blank=True,
        help_text="Additional notes or comments"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['student', 'status']),
            models.Index(fields=['requested_by', 'status']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['term', 'acadyr']),
            models.Index(fields=['fee_type']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"Custom Fee: {self.student.get_full_name()} - {self.fee_type.name} - {self.amount} ({self.status})"

    def clean(self):
        """Validate that amount is positive and fee_type is not tuition"""
        if self.amount <= 0:
            raise ValidationError("Amount must be greater than 0")
        
        if self.fee_type and self.fee_type.is_tuition:
            raise ValidationError("Custom fees cannot use tuition fee types. Please use a non-tuition fee type.")


class TransportFeeAssignment(UniqueIDModelMixin):
    """Transport Fee Assignment Model - Links students to transport fees via transport bookings"""
    student_transport_booking = models.OneToOneField(
        'transportation.StudentTransportBooking',
        on_delete=models.CASCADE,
        related_name='transport_fee_assignment',
        help_text="Link to student transport booking"
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.SET_NULL,
        to_field='spc',
        null=True, 
        blank=True,
        related_name='transport_fee_assignments',
        # help_text="Denormalized for efficient queries"
    )
    term = models.ForeignKey(
        Term,
        on_delete=models.SET_NULL,
        null=True,
        related_name='transport_fee_assignments'
    )
    acadyr = models.CharField(
        max_length=20,
        choices=ACADEMIC_YEAR_CHOICES,
        default='2025/2026'
    )
    route = models.ForeignKey(
        'transportation.Route',
        on_delete=models.SET_NULL,
        null=True,
        related_name='transport_fee_assignments',
        help_text="Denormalized from booking for reporting"
    )
    transport_type = models.ForeignKey(
        'transportation.TransportType',
        on_delete=models.SET_NULL,
        null=True,
        related_name='transport_fee_assignments',
        help_text="Denormalized from booking"
    )
    amount_due = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Amount from TransportTariff based on stop + transport_type"
    )
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    balance = models.DecimalField(max_digits=10, decimal_places=2, editable=False)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ('Pending', 'Pending'),
            ('Partially Paid', 'Partially Paid'),
            ('Fully Paid', 'Fully Paid'),
            ('Overdue', 'Overdue'),
        ],
        default='Pending'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['student', 'status']),
            models.Index(fields=['term', 'acadyr']),
            models.Index(fields=['route']),
            models.Index(fields=['student_transport_booking']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        route_name = self.route.name if self.route else "Unknown Route"
        return f"{route_name} - Balance: {self.balance}"

    def save(self, *args, **kwargs):
        """Calculate balance before saving"""
        self.balance = self.amount_due - self.amount_paid
        
        # Update status based on payment
        if self.amount_paid >= self.amount_due:
            self.status = 'Fully Paid'
        elif self.amount_paid > 0:
            self.status = 'Partially Paid'
        else:
            self.status = 'Pending'
            
        super().save(*args, **kwargs)

    def clean(self):
        """Validate that amount is positive"""
        if self.amount_due <= 0:
            raise ValidationError("Amount due must be greater than 0")


class PaymentGatewayTransaction(UniqueIDModelMixin):
    """
    Payment Gateway Transaction Model
    
    Stores gateway-specific transaction data separately from the main Payment model.
    This keeps Payment model clean and gateway-agnostic, making it easy to add
    new payment gateways (PesaPal, etc.) in the future.
    """
    payment = models.OneToOneField(
        Payment,
        on_delete=models.CASCADE,
        related_name='gateway_transaction',
        help_text="Link to main payment record"
    )
    gateway_name = models.CharField(
        max_length=50,
        choices=[
            ('PESAPAL', 'PesaPal'),
            ('SCHOOLPAY', 'SchoolPay'),
        ],
        help_text="Payment gateway used"
    )
    
    # Gateway transaction identifiers
    gateway_reference = models.CharField(
        max_length=255,
        db_index=True,
        help_text="Gateway's unique transaction reference"
    )
    gateway_order_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        db_index=True,
        help_text="Gateway's order tracking ID"
    )
    
    # Gateway-specific status
    gateway_status = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text="Gateway's payment status description"
    )
    gateway_status_code = models.IntegerField(
        null=True,
        blank=True,
        help_text="Gateway's numeric status code"
    )
    
    # Payment method details from gateway
    gateway_payment_method = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text="Specific payment method used (e.g., M-PESA, Visa Card)"
    )
    gateway_payment_account = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text="Account used (e.g., phone number, card last 4 digits)"
    )
    
    # Transaction flow tracking
    redirect_url = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        help_text="Payment page URL sent to user"
    )
    callback_url = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        help_text="Return URL after payment"
    )
    
    # Webhook/IPN tracking
    ipn_received_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When IPN/webhook notification was received"
    )
    callback_received_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When user returned from gateway"
    )
    
    # Gateway response data
    gateway_response = models.JSONField(
        default=dict,
        help_text="Full gateway response for debugging and audit"
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['gateway_name', 'gateway_reference']),
            models.Index(fields=['gateway_order_id']),
            models.Index(fields=['payment']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.gateway_name} - {self.gateway_reference}"


class DepartmentalBudget(UniqueIDModelMixin):
    """
    Departmental Budget Model - Annual budget allocation per department.
    Tracks budget amount, spending, and approval workflow.
    """
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='budgets'
    )
    acadyr = models.CharField(
        max_length=20,
        choices=ACADEMIC_YEAR_CHOICES,
        default='2025/2026'
    )
    fiscal_year = models.CharField(
        max_length=20,
        help_text="Fiscal year (e.g., 2025)"
    )
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        help_text="Total budget allocated to department"
    )
    amount_spent = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        help_text="Amount already spent"
    )
    amount_committed = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        help_text="Amount committed in pending requisitions"
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('Draft', 'Draft'),
            ('Submitted', 'Submitted'),
            ('Approved', 'Approved'),
            ('Active', 'Active'),
            ('Closed', 'Closed'),
        ],
        default='Draft'
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_budgets'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['department', 'fiscal_year']),
            models.Index(fields=['acadyr', 'status']),
        ]
        ordering = ['-created_at']
        unique_together = ['department', 'fiscal_year']

    def __str__(self):
        return f"{self.department.name} - {self.fiscal_year} Budget"

    @property
    def available_balance(self):
        """Calculate available budget balance"""
        return self.total_amount - self.amount_spent - self.amount_committed

    @property
    def utilization_percentage(self):
        """Calculate budget utilization percentage"""
        if self.total_amount > 0:
            return round((self.amount_spent / self.total_amount) * 100, 2)
        return 0


class BudgetLineItem(UniqueIDModelMixin):
    """
    Budget Line Item Model - Individual budget items within a departmental budget.
    Allows granular tracking of different expense categories.
    """
    budget = models.ForeignKey(
        DepartmentalBudget,
        on_delete=models.CASCADE,
        related_name='line_items'
    )
    category = models.CharField(
        max_length=100,
        help_text="Budget category (e.g., Supplies, Equipment, Services)"
    )
    description = models.TextField()
    allocated_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )
    spent_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    committed_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['budget', 'category']),
        ]
        ordering = ['category']

    def __str__(self):
        return f"{self.category}: {self.allocated_amount}"

    @property
    def available_balance(self):
        """Calculate available balance for this line item"""
        return self.allocated_amount - self.spent_amount - self.committed_amount


class Requisition(UniqueIDModelMixin):
    """
    Requisition Model - Purchase request from a department.
    Workflow: Draft -> Submitted -> HoD Approved -> Finance Approved -> Fulfilled
    """
    REQUISITION_STATUS = [
        ('Draft', 'Draft'),
        ('Submitted', 'Submitted'),
        ('HoD Approved', 'HoD Approved'),
        ('HoD Rejected', 'HoD Rejected'),
        ('Finance Approved', 'Finance Approved'),
        ('Finance Rejected', 'Finance Rejected'),
        ('Procurement', 'In Procurement'),
        ('Fulfilled', 'Fulfilled'),
        ('Cancelled', 'Cancelled'),
    ]

    requisition_number = models.CharField(
        max_length=50,
        unique=True,
        help_text="Auto-generated requisition number (e.g., REQ-2025-0001)"
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name='requisitions'
    )
    budget = models.ForeignKey(
        DepartmentalBudget,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='requisitions',
        help_text="Budget to charge this requisition against"
    )
    budget_line_item = models.ForeignKey(
        BudgetLineItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='requisitions'
    )
    requested_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='requested_requisitions'
    )
    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    justification = models.TextField(
        help_text="Business justification for the requisition"
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    priority = models.CharField(
        max_length=20,
        choices=[
            ('Low', 'Low'),
            ('Medium', 'Medium'),
            ('High', 'High'),
            ('Urgent', 'Urgent'),
        ],
        default='Medium'
    )
    status = models.CharField(
        max_length=20,
        choices=REQUISITION_STATUS,
        default='Draft'
    )
    needed_by_date = models.DateField(
        null=True,
        blank=True,
        help_text="Date when items are needed"
    )

    # HoD Approval
    hod_approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='hod_approved_requisitions'
    )
    hod_approved_at = models.DateTimeField(null=True, blank=True)
    hod_rejection_reason = models.TextField(null=True, blank=True)

    # Finance Approval
    finance_approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='finance_approved_requisitions'
    )
    finance_approved_at = models.DateTimeField(null=True, blank=True)
    finance_rejection_reason = models.TextField(null=True, blank=True)

    # Fulfillment
    fulfilled_at = models.DateTimeField(null=True, blank=True)
    fulfilled_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='fulfilled_requisitions'
    )

    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['requisition_number']),
            models.Index(fields=['department', 'status']),
            models.Index(fields=['requested_by', 'status']),
            models.Index(fields=['status', 'created_at']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.requisition_number} - {self.title}"

    def save(self, *args, **kwargs):
        if not self.requisition_number:
            # Auto-generate requisition number
            from django.utils import timezone
            year = timezone.now().year
            last_req = Requisition.objects.filter(
                requisition_number__startswith=f'REQ-{year}-'
            ).order_by('-requisition_number').first()

            if last_req:
                last_num = int(last_req.requisition_number.split('-')[-1])
                new_num = last_num + 1
            else:
                new_num = 1

            self.requisition_number = f'REQ-{year}-{new_num:04d}'

        super().save(*args, **kwargs)


class RequisitionItem(UniqueIDModelMixin):
    """
    Requisition Item Model - Individual items in a requisition.
    """
    requisition = models.ForeignKey(
        Requisition,
        on_delete=models.CASCADE,
        related_name='items'
    )
    item_name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=1
    )
    unit = models.CharField(
        max_length=50,
        default='pieces',
        help_text="Unit of measurement (e.g., pieces, boxes, kg)"
    )
    estimated_unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    actual_unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Actual price after procurement"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['requisition']),
        ]
        ordering = ['id']

    def __str__(self):
        return f"{self.item_name} x {self.quantity}"

    @property
    def estimated_total(self):
        return self.quantity * self.estimated_unit_price

    @property
    def actual_total(self):
        if self.actual_unit_price:
            return self.quantity * self.actual_unit_price
        return None


class StaffPayroll(UniqueIDModelMixin):
    """
    Staff Payroll Model - Monthly payroll record for staff members.
    """
    staff = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='payroll_records'
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payroll_records'
    )
    payroll_month = models.DateField(
        help_text="First day of the payroll month"
    )
    basic_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text="Base monthly salary"
    )
    total_allowances = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    total_deductions = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    gross_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text="Basic salary + allowances"
    )
    net_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text="Gross salary - deductions"
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('Draft', 'Draft'),
            ('Pending Approval', 'Pending Approval'),
            ('Approved', 'Approved'),
            ('Paid', 'Paid'),
            ('Cancelled', 'Cancelled'),
        ],
        default='Draft'
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_payrolls'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text="Bank transfer reference"
    )
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['staff', 'payroll_month']),
            models.Index(fields=['department', 'payroll_month']),
            models.Index(fields=['status', 'payroll_month']),
        ]
        ordering = ['-payroll_month', 'staff__username']
        unique_together = ['staff', 'payroll_month']

    def __str__(self):
        return f"{self.staff.get_full_name()} - {self.payroll_month.strftime('%B %Y')}"

    def save(self, *args, **kwargs):
        """Calculate gross and net salary before saving"""
        self.gross_salary = self.basic_salary + self.total_allowances
        self.net_salary = self.gross_salary - self.total_deductions
        super().save(*args, **kwargs)


class PayrollLineItem(UniqueIDModelMixin):
    """
    Payroll Line Item Model - Individual allowances and deductions.
    """
    ITEM_TYPES = [
        ('Allowance', 'Allowance'),
        ('Deduction', 'Deduction'),
    ]

    payroll = models.ForeignKey(
        StaffPayroll,
        on_delete=models.CASCADE,
        related_name='line_items'
    )
    item_type = models.CharField(
        max_length=20,
        choices=ITEM_TYPES
    )
    name = models.CharField(
        max_length=100,
        help_text="Name of allowance/deduction (e.g., Housing, NSSF, PAYE)"
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )
    is_percentage = models.BooleanField(
        default=False,
        help_text="If true, amount is a percentage of basic salary"
    )
    percentage_value = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Percentage value if is_percentage is True"
    )
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['payroll', 'item_type']),
        ]
        ordering = ['item_type', 'name']

    def __str__(self):
        return f"{self.item_type}: {self.name} - {self.amount}"


class PayrollDeductionType(UniqueIDModelMixin):
    """
    Payroll Deduction Type Model - Predefined deduction/allowance types.
    Used for consistency across payroll records.
    """
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    item_type = models.CharField(
        max_length=20,
        choices=[
            ('Allowance', 'Allowance'),
            ('Deduction', 'Deduction'),
        ]
    )
    default_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )
    is_percentage = models.BooleanField(default=False)
    percentage_value = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )
    is_mandatory = models.BooleanField(
        default=False,
        help_text="If true, applies to all staff automatically"
    )
    is_active = models.BooleanField(default=True)
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['item_type', 'is_active']),
        ]
        ordering = ['item_type', 'name']

    def __str__(self):
        return f"{self.name} ({self.code}) - {self.item_type}"

