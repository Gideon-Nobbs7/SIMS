"""
BOT (Beginning of Term) Clearance Models

This module contains models for managing the BOT clearance process:
- Item management (categories, items, brands, sizes)
- Requirement templates
- Student clearance assignments
- Payment integration via BOTPC
- Warehouse preparation and distribution
"""

import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from accounts.models import User
from bootstrap.models import SchoolClass
from enrollment.models import ACADEMIC_YEAR_CHOICES, Student, Term
from enrollment.utils.mixins import UniqueIDModelMixin


class BotCategory(UniqueIDModelMixin):
    """BOT Category Model - Organizes BOT items into logical categories"""
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(null=True, blank=True)
    display_order = models.IntegerField(default=0, help_text="UI sorting order")
    is_active = models.IntegerField(
        default=1,
        choices=[(0, 'Inactive'), (1, 'Active')]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['is_active', 'display_order']),
        ]
        ordering = ['display_order', 'name']
        verbose_name_plural = "BOT Categories"

    def __str__(self):
        return f"{self.name} ({self.code})"


class BotItem(UniqueIDModelMixin):
    """BOT Item Model - Individual purchasable items"""
    category = models.ForeignKey(
        BotCategory,
        on_delete=models.PROTECT,
        related_name='bot_items'
    )
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(null=True, blank=True)
    item_type = models.CharField(
        max_length=20,
        choices=[
            ('Required', 'Required'),
            ('Optional', 'Optional'),
            ('Recommended', 'Recommended'),
        ],
        default='Required'
    )
    unit_of_measure = models.CharField(max_length=50, default="Piece")
    has_size = models.BooleanField(
        default=False,
        help_text="True if item has size variants (S/M/L/XL)"
    )
    has_brands = models.BooleanField(
        default=False,
        help_text="True if item has brand/quality options"
    )
    track_inventory = models.BooleanField(
        default=True,
        help_text="True to track stock levels"
    )
    image_url = models.CharField(max_length=500, null=True, blank=True)
    is_active = models.IntegerField(
        default=1,
        choices=[(0, 'Inactive'), (1, 'Active')]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['category', 'is_active']),
            models.Index(fields=['code']),
            models.Index(fields=['item_type']),
        ]
        ordering = ['category', 'name']

    def __str__(self):
        return f"{self.name} ({self.code})"


class BotBrand(UniqueIDModelMixin):
    """BOT Brand Model - Brand/quality options for items"""
    bot_item = models.ForeignKey(
        BotItem,
        on_delete=models.CASCADE,
        related_name='brands'
    )
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField(null=True, blank=True)
    is_default = models.BooleanField(
        default=False,
        help_text="Default brand selection in UI"
    )
    stock_quantity = models.IntegerField(default=0)
    reorder_level = models.IntegerField(
        default=10,
        help_text="Alert when stock falls below this"
    )
    is_available = models.BooleanField(
        default=True,
        help_text="Available for purchase"
    )
    is_active = models.IntegerField(
        default=1,
        choices=[(0, 'Inactive'), (1, 'Active')]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['bot_item', 'is_available']),
            models.Index(fields=['is_default']),
        ]
        ordering = ['-is_default', 'name']
        unique_together = [['bot_item', 'code']]

    def __str__(self):
        return f"{self.bot_item.name} - {self.name} (UGX {self.price})"

    def clean(self):
        if self.price <= 0:
            raise ValidationError("Price must be greater than 0")


class BotSizeVariant(UniqueIDModelMixin):
    """BOT Size Variant Model - Size options for items"""
    bot_item = models.ForeignKey(
        BotItem,
        on_delete=models.CASCADE,
        related_name='size_variants'
    )
    size_name = models.CharField(max_length=100)
    size_code = models.CharField(max_length=20)
    display_order = models.IntegerField(default=0)
    is_active = models.IntegerField(
        default=1,
        choices=[(0, 'Inactive'), (1, 'Active')]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['bot_item', 'is_active']),
        ]
        ordering = ['display_order', 'size_name']
        unique_together = [['bot_item', 'size_code']]

    def __str__(self):
        return f"{self.bot_item.name} - Size {self.size_name}"



class BotRequirementTemplate(UniqueIDModelMixin):
    """BOT Requirement Template - Defines required items per class/term"""
    name = models.CharField(max_length=255)
    school_class = models.ForeignKey(
        SchoolClass,
        on_delete=models.PROTECT,
        related_name='bot_requirements'
    )
    term = models.ForeignKey(
        Term,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bot_requirements'
    )
    acadyr = models.CharField(
        max_length=20,
        choices=ACADEMIC_YEAR_CHOICES,
        default='2025/2026'
    )
    boarding_type = models.CharField(
        max_length=10,
        choices=[
            ('Day', 'Day Scholar'),
            ('Boarding', 'Boarding'),
            ('Both', 'Both'),
        ],
        default='Both'
    )
    gender = models.CharField(
        max_length=10,
        choices=[
            ('Male', 'Male'),
            ('Female', 'Female'),
            ('Both', 'Both'),
        ],
        default='Both'
    )
    description = models.TextField(null=True, blank=True)
    is_active = models.IntegerField(
        default=1,
        choices=[(0, 'Inactive'), (1, 'Active')]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['school_class', 'term', 'acadyr']),
            models.Index(fields=['is_active']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class BotRequirementItem(UniqueIDModelMixin):
    """BOT Requirement Item - Line items in requirement template"""
    requirement_template = models.ForeignKey(
        BotRequirementTemplate,
        on_delete=models.CASCADE,
        related_name='requirement_items'
    )
    bot_item = models.ForeignKey(
        BotItem,
        on_delete=models.PROTECT,
        related_name='requirement_items'
    )
    quantity = models.IntegerField(default=1, help_text="Required quantity")
    is_mandatory = models.BooleanField(
        default=True,
        help_text="Must be purchased"
    )
    notes = models.TextField(null=True, blank=True)
    display_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['requirement_template', 'display_order']),
        ]
        ordering = ['display_order', 'bot_item__name']
        unique_together = [['requirement_template', 'bot_item']]

    def __str__(self):
        return f"{self.requirement_template.name} - {self.bot_item.name} x{self.quantity}"



class BotClearanceAssignment(UniqueIDModelMixin):
    """BOT Clearance Assignment - Assigns requirements to students"""
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        to_field='spc',
        related_name='bot_clearances'
    )
    botpc = models.CharField(
        max_length=20,
        unique=True,
        help_text="BOT Payment Code (e.g., HS-BOTPC-2025-0001)"
    )
    requirement_template = models.ForeignKey(
        BotRequirementTemplate,
        on_delete=models.PROTECT,
        related_name='clearance_assignments'
    )
    term = models.ForeignKey(Term, on_delete=models.SET_NULL, null=True)
    acadyr = models.CharField(
        max_length=20,
        choices=ACADEMIC_YEAR_CHOICES,
        default='2025/2026'
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('Pending Selection', 'Pending Selection'),
            ('Items Selected', 'Items Selected'),
            ('Pending Payment', 'Pending Payment'),
            ('Partially Paid', 'Partially Paid'),
            ('Paid', 'Paid'),
            ('Ready for Pickup', 'Ready for Pickup'),
            ('Partially Collected', 'Partially Collected'),
            ('Fully Collected', 'Fully Collected'),
            ('Cleared', 'Cleared'),
            ('Cancelled', 'Cancelled'),
        ],
        default='Pending Selection'
    )
    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Total cost of selected items"
    )
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    balance = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        editable=False,
        default=0,
        help_text="Computed: total_amount - amount_paid"
    )
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bot_assignments'
    )
    payment_deadline = models.DateField(null=True, blank=True)
    pickup_deadline = models.DateField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['student', 'status']),
            models.Index(fields=['botpc']),
            models.Index(fields=['term', 'acadyr']),
            models.Index(fields=['status', 'payment_deadline']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.student.get_full_name()} - {self.botpc} - {self.status}"

    def save(self, *args, **kwargs):
        """Auto-generate BOTPC and calculate balance"""
        if not self.botpc:
            self.botpc = self.generate_botpc()

        self.balance = self.total_amount - self.amount_paid

        # Auto-update status based on payment
        if self.amount_paid >= self.total_amount and self.total_amount > 0:
            if self.status in ['Pending Payment', 'Partially Paid']:
                self.status = 'Paid'
        elif self.amount_paid > 0:
            if self.status == 'Pending Payment':
                self.status = 'Partially Paid'

        super().save(*args, **kwargs)

    def generate_botpc(self):
        """Generate unique BOTPC: HS-BOTPC-YYYY-NNNN"""
        current_year = timezone.now().year
        prefix = f"HS-BOTPC-{current_year}-"

        last_assignment = BotClearanceAssignment.objects.filter(
            botpc__startswith=prefix
        ).order_by('-botpc').first()

        if last_assignment:
            match = re.search(r'-(\d{4})$', last_assignment.botpc)
            if match:
                next_num = int(match.group(1)) + 1
            else:
                next_num = 1
        else:
            next_num = 1

        return f"{prefix}{str(next_num).zfill(4)}"


class BotClearanceSelection(UniqueIDModelMixin):
    """BOT Clearance Selection - Parent's item selections"""
    clearance_assignment = models.ForeignKey(
        BotClearanceAssignment,
        on_delete=models.CASCADE,
        related_name='selections'
    )
    bot_item = models.ForeignKey(
        BotItem,
        on_delete=models.PROTECT,
        related_name='clearance_selections'
    )
    bot_brand = models.ForeignKey(
        BotBrand,
        on_delete=models.PROTECT,
        related_name='clearance_selections'
    )
    size_variant = models.ForeignKey(
        BotSizeVariant,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='clearance_selections',
        help_text="Selected size if applicable"
    )
    quantity = models.IntegerField(default=1)
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Price snapshot at selection time"
    )
    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        editable=False,
        default=0,
        help_text="Computed: quantity * unit_price"
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('Selected', 'Selected'),
            ('Confirmed', 'Confirmed'),
            ('Paid', 'Paid'),
            ('Prepared', 'Prepared'),
            ('Collected', 'Collected'),
            ('Cancelled', 'Cancelled'),
        ],
        default='Selected'
    )
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['clearance_assignment', 'status']),
            models.Index(fields=['bot_item']),
        ]
        ordering = ['bot_item__name']

    def __str__(self):
        size_info = f" - {self.size_variant.size_name}" if self.size_variant else ""
        return f"{self.bot_item.name} ({self.bot_brand.name}){size_info} x{self.quantity}"

    def save(self, *args, **kwargs):
        """Calculate total price"""
        self.total_price = self.unit_price * self.quantity
        super().save(*args, **kwargs)



class BotPickupList(UniqueIDModelMixin):
    """BOT Pickup List - Warehouse preparation list"""
    clearance_assignment = models.ForeignKey(
        BotClearanceAssignment,
        on_delete=models.CASCADE,
        related_name='pickup_lists'
    )
    list_number = models.CharField(
        max_length=20,
        unique=True,
        help_text="Pickup list number (e.g., PKL-2025-0001)"
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('Pending', 'Pending'),
            ('In Preparation', 'In Preparation'),
            ('Ready', 'Ready'),
            ('Partially Collected', 'Partially Collected'),
            ('Completed', 'Completed'),
            ('Cancelled', 'Cancelled'),
        ],
        default='Pending'
    )
    generated_at = models.DateTimeField(auto_now_add=True)
    generated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='generated_pickup_lists'
    )
    prepared_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='prepared_pickup_lists',
        help_text="Warehouse staff who prepared"
    )
    prepared_at = models.DateTimeField(null=True, blank=True)
    parent_notified_at = models.DateTimeField(null=True, blank=True)
    pickup_date = models.DateField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['list_number']),
            models.Index(fields=['clearance_assignment']),
            models.Index(fields=['status', 'generated_at']),
        ]
        ordering = ['-generated_at']

    def __str__(self):
        return f"{self.list_number} - {self.clearance_assignment.student.get_full_name()}"

    def save(self, *args, **kwargs):
        """Auto-generate list number"""
        if not self.list_number:
            self.list_number = self.generate_list_number()
        super().save(*args, **kwargs)

    def generate_list_number(self):
        """Generate unique list number: PKL-YYYY-NNNN"""
        current_year = timezone.now().year
        prefix = f"PKL-{current_year}-"

        last_list = BotPickupList.objects.filter(
            list_number__startswith=prefix
        ).order_by('-list_number').first()

        if last_list:
            match = re.search(r'-(\d{4})$', last_list.list_number)
            if match:
                next_num = int(match.group(1)) + 1
            else:
                next_num = 1
        else:
            next_num = 1

        return f"{prefix}{str(next_num).zfill(4)}"


class BotDistribution(UniqueIDModelMixin):
    """BOT Distribution - Item collection tracking"""
    pickup_list = models.ForeignKey(
        BotPickupList,
        on_delete=models.CASCADE,
        related_name='distributions'
    )
    clearance_selection = models.ForeignKey(
        BotClearanceSelection,
        on_delete=models.CASCADE,
        related_name='distributions'
    )
    quantity_prepared = models.IntegerField(
        help_text="Quantity prepared by warehouse"
    )
    quantity_collected = models.IntegerField(
        default=0,
        help_text="Quantity actually collected"
    )
    collected_by = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text="Name of person who collected"
    )
    collected_by_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bot_distributions_processed',
        help_text="Staff who processed collection"
    )
    collection_date = models.DateTimeField(null=True, blank=True)
    verified = models.BooleanField(
        default=False,
        help_text="Quality/quantity verified"
    )
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bot_distributions_verified'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    discrepancy = models.BooleanField(
        default=False,
        help_text="Any issues found"
    )
    discrepancy_notes = models.TextField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ('Pending', 'Pending'),
            ('Prepared', 'Prepared'),
            ('Collected', 'Collected'),
            ('Verified', 'Verified'),
            ('Discrepancy', 'Discrepancy'),
            ('Resolved', 'Resolved'),
        ],
        default='Pending'
    )
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['pickup_list', 'status']),
            models.Index(fields=['clearance_selection']),
            models.Index(fields=['discrepancy']),
        ]
        ordering = ['clearance_selection__bot_item__name']

    def __str__(self):
        return f"{self.pickup_list.list_number} - {self.clearance_selection.bot_item.name}"
