"""
BOT (Beginning of Term) Clearance Serializers

This module contains serializers for the BOT clearance system:
- Item management (categories, items, brands, sizes)
- Requirement templates
- Student clearance assignments
- Warehouse preparation and distribution
"""

from rest_framework import serializers

from accounts.models import User
from bootstrap.models import SchoolClass
from bot.models import (BotBrand, BotCategory, BotClearanceAssignment,
                        BotClearanceSelection, BotDistribution, BotItem,
                        BotPickupList, BotRequirementItem,
                        BotRequirementTemplate, BotSizeVariant)
from enrollment.models import Student, Term

# ============================================================================
# User Serializer (minimal, for displaying user info)
# ============================================================================

class UserMinimalSerializer(serializers.ModelSerializer):
    """Minimal user serializer for displaying user names"""
    full_name = serializers.CharField(source='get_full_name', read_only=True)

    class Meta:
        model = User
        fields = ['id', 'email', 'full_name']
        read_only_fields = fields


# ============================================================================
# Category Serializers
# ============================================================================

class BotCategorySerializer(serializers.ModelSerializer):
    """Serializer for BOT Category"""

    class Meta:
        model = BotCategory
        fields = [
            'id', 'name', 'code', 'description', 'display_order',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# ============================================================================
# Brand Serializers
# ============================================================================

class BotBrandSerializer(serializers.ModelSerializer):
    """Serializer for BOT Brand"""
    item_name = serializers.CharField(source='bot_item.name', read_only=True)
    stock_status = serializers.SerializerMethodField()

    class Meta:
        model = BotBrand
        fields = [
            'id', 'bot_item', 'item_name', 'name', 'code', 'price',
            'description', 'is_default', 'stock_quantity', 'reorder_level',
            'is_available', 'is_active', 'stock_status',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'stock_status']

    def get_stock_status(self, obj):
        """Return stock status indicator"""
        if obj.stock_quantity <= 0:
            return 'Out of Stock'
        elif obj.stock_quantity <= obj.reorder_level:
            return 'Low Stock'
        return 'In Stock'


class BotBrandCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating BOT Brand"""

    class Meta:
        model = BotBrand
        fields = [
            'bot_item', 'name', 'code', 'price', 'description',
            'is_default', 'stock_quantity', 'reorder_level',
            'is_available', 'is_active'
        ]


# ============================================================================
# Size Variant Serializers
# ============================================================================

class BotSizeVariantSerializer(serializers.ModelSerializer):
    """Serializer for BOT Size Variant"""
    item_name = serializers.CharField(source='bot_item.name', read_only=True)

    class Meta:
        model = BotSizeVariant
        fields = [
            'id', 'bot_item', 'item_name', 'size_name', 'size_code',
            'display_order', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# ============================================================================
# Item Serializers
# ============================================================================

class BotItemListSerializer(serializers.ModelSerializer):
    """Serializer for listing BOT Items"""
    category_name = serializers.CharField(source='category.name', read_only=True)
    brand_count = serializers.SerializerMethodField()
    size_count = serializers.SerializerMethodField()

    class Meta:
        model = BotItem
        fields = [
            'id', 'category', 'category_name', 'name', 'code',
            'description', 'item_type', 'unit_of_measure',
            'has_size', 'has_brands', 'track_inventory',
            'image_url', 'is_active', 'brand_count', 'size_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_brand_count(self, obj):
        """Return count of active brands"""
        return obj.brands.filter(is_active=1).count()

    def get_size_count(self, obj):
        """Return count of active sizes"""
        return obj.size_variants.filter(is_active=1).count()


class BotItemDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for BOT Items (includes brands and sizes)"""
    category_name = serializers.CharField(source='category.name', read_only=True)
    brands = BotBrandSerializer(many=True, read_only=True)
    size_variants = BotSizeVariantSerializer(many=True, read_only=True)

    class Meta:
        model = BotItem
        fields = [
            'id', 'category', 'category_name', 'name', 'code',
            'description', 'item_type', 'unit_of_measure',
            'has_size', 'has_brands', 'track_inventory',
            'image_url', 'is_active', 'brands', 'size_variants',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class BotItemCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating BOT Items"""

    class Meta:
        model = BotItem
        fields = [
            'category', 'name', 'code', 'description', 'item_type',
            'unit_of_measure', 'has_size', 'has_brands',
            'track_inventory', 'image_url', 'is_active'
        ]


# ============================================================================
# Requirement Template Serializers
# ============================================================================

class BotRequirementItemSerializer(serializers.ModelSerializer):
    """Serializer for BOT Requirement Item"""
    item_name = serializers.CharField(source='bot_item.name', read_only=True)
    item_code = serializers.CharField(source='bot_item.code', read_only=True)
    category_name = serializers.CharField(source='bot_item.category.name', read_only=True)
    has_size = serializers.BooleanField(source='bot_item.has_size', read_only=True)
    has_brands = serializers.BooleanField(source='bot_item.has_brands', read_only=True)

    class Meta:
        model = BotRequirementItem
        fields = [
            'id', 'requirement_template', 'bot_item', 'item_name',
            'item_code', 'category_name', 'has_size', 'has_brands',
            'quantity', 'is_mandatory', 'notes', 'display_order',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class BotRequirementTemplateListSerializer(serializers.ModelSerializer):
    """Serializer for listing BOT Requirement Templates"""
    class_name = serializers.CharField(source='school_class.name', read_only=True)
    term_name = serializers.CharField(source='term.name', read_only=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = BotRequirementTemplate
        fields = [
            'id', 'name', 'school_class', 'class_name', 'term',
            'term_name', 'acadyr', 'boarding_type', 'gender',
            'description', 'is_active', 'item_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_item_count(self, obj):
        """Return count of requirement items"""
        return obj.requirement_items.count()


class BotRequirementTemplateDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for BOT Requirement Templates (includes items)"""
    class_name = serializers.CharField(source='school_class.name', read_only=True)
    term_name = serializers.CharField(source='term.name', read_only=True)
    requirement_items = BotRequirementItemSerializer(many=True, read_only=True)

    class Meta:
        model = BotRequirementTemplate
        fields = [
            'id', 'name', 'school_class', 'class_name', 'term',
            'term_name', 'acadyr', 'boarding_type', 'gender',
            'description', 'is_active', 'requirement_items',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class BotRequirementTemplateCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating BOT Requirement Templates"""

    class Meta:
        model = BotRequirementTemplate
        fields = [
            'name', 'school_class', 'term', 'acadyr',
            'boarding_type', 'gender', 'description', 'is_active'
        ]


# ============================================================================
# Clearance Selection Serializers
# ============================================================================

class BotClearanceSelectionSerializer(serializers.ModelSerializer):
    """Serializer for BOT Clearance Selection"""
    item_name = serializers.CharField(source='bot_item.name', read_only=True)
    brand_name = serializers.CharField(source='bot_brand.name', read_only=True)
    size_name = serializers.CharField(source='size_variant.size_name', read_only=True, allow_null=True)

    class Meta:
        model = BotClearanceSelection
        fields = [
            'id', 'clearance_assignment', 'bot_item', 'item_name',
            'bot_brand', 'brand_name', 'size_variant', 'size_name',
            'quantity', 'unit_price', 'total_price', 'status',
            'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'total_price', 'created_at', 'updated_at']


class BotClearanceSelectionCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating BOT Clearance Selection"""

    class Meta:
        model = BotClearanceSelection
        fields = [
            'clearance_assignment', 'bot_item', 'bot_brand',
            'size_variant', 'quantity', 'unit_price', 'notes'
        ]

    def validate(self, data):
        """Validate that selected brand belongs to selected item"""
        bot_item = data.get('bot_item')
        bot_brand = data.get('bot_brand')
        size_variant = data.get('size_variant')

        if bot_brand and bot_brand.bot_item != bot_item:
            raise serializers.ValidationError(
                "Selected brand does not belong to the selected item"
            )

        if size_variant and size_variant.bot_item != bot_item:
            raise serializers.ValidationError(
                "Selected size does not belong to the selected item"
            )

        return data


# ============================================================================
# Clearance Assignment Serializers
# ============================================================================

class BotClearanceAssignmentListSerializer(serializers.ModelSerializer):
    """Serializer for listing BOT Clearance Assignments"""
    student_name = serializers.CharField(source='student.get_full_name', read_only=True)
    student_spc = serializers.CharField(source='student.spc', read_only=True)
    class_name = serializers.CharField(source='student.current_class.name', read_only=True)
    template_name = serializers.CharField(source='requirement_template.name', read_only=True)
    term_name = serializers.CharField(source='term.name', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.get_full_name', read_only=True, allow_null=True)
    selection_count = serializers.SerializerMethodField()

    class Meta:
        model = BotClearanceAssignment
        fields = [
            'id', 'student', 'student_name', 'student_spc', 'class_name',
            'botpc', 'requirement_template', 'template_name', 'term',
            'term_name', 'acadyr', 'status', 'total_amount', 'amount_paid',
            'balance', 'assigned_by', 'assigned_by_name', 'payment_deadline',
            'pickup_deadline', 'selection_count', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'botpc', 'balance', 'created_at', 'updated_at']

    def get_selection_count(self, obj):
        """Return count of selections"""
        return obj.selections.count()


class BotClearanceAssignmentDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for BOT Clearance Assignments (includes selections)"""
    student_name = serializers.CharField(source='student.get_full_name', read_only=True)
    student_spc = serializers.CharField(source='student.spc', read_only=True)
    class_name = serializers.CharField(source='student.current_class.name', read_only=True)
    template_name = serializers.CharField(source='requirement_template.name', read_only=True)
    term_name = serializers.CharField(source='term.name', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.get_full_name', read_only=True, allow_null=True)
    selections = BotClearanceSelectionSerializer(many=True, read_only=True)

    class Meta:
        model = BotClearanceAssignment
        fields = [
            'id', 'student', 'student_name', 'student_spc', 'class_name',
            'botpc', 'requirement_template', 'template_name', 'term',
            'term_name', 'acadyr', 'status', 'total_amount', 'amount_paid',
            'balance', 'assigned_by', 'assigned_by_name', 'payment_deadline',
            'pickup_deadline', 'selections', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'botpc', 'balance', 'created_at', 'updated_at']


class BotClearanceAssignmentCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating BOT Clearance Assignments"""

    class Meta:
        model = BotClearanceAssignment
        fields = [
            'student', 'requirement_template', 'term', 'acadyr',
            'assigned_by', 'payment_deadline', 'pickup_deadline', 'notes'
        ]


# ============================================================================
# Distribution Serializers
# ============================================================================

class BotDistributionSerializer(serializers.ModelSerializer):
    """Serializer for BOT Distribution"""
    item_name = serializers.CharField(source='clearance_selection.bot_item.name', read_only=True)
    brand_name = serializers.CharField(source='clearance_selection.bot_brand.name', read_only=True)
    size_name = serializers.CharField(source='clearance_selection.size_variant.size_name', read_only=True, allow_null=True)
    collected_by_user_name = serializers.CharField(source='collected_by_user.get_full_name', read_only=True, allow_null=True)
    verified_by_name = serializers.CharField(source='verified_by.get_full_name', read_only=True, allow_null=True)

    class Meta:
        model = BotDistribution
        fields = [
            'id', 'pickup_list', 'clearance_selection', 'item_name',
            'brand_name', 'size_name', 'quantity_prepared',
            'quantity_collected', 'collected_by', 'collected_by_user',
            'collected_by_user_name', 'collection_date', 'verified',
            'verified_by', 'verified_by_name', 'verified_at',
            'discrepancy', 'discrepancy_notes', 'status', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class BotDistributionCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating BOT Distribution"""

    class Meta:
        model = BotDistribution
        fields = [
            'pickup_list', 'clearance_selection', 'quantity_prepared'
        ]


# ============================================================================
# Pickup List Serializers
# ============================================================================

class BotPickupListListSerializer(serializers.ModelSerializer):
    """Serializer for listing BOT Pickup Lists"""
    student_name = serializers.CharField(source='clearance_assignment.student.get_full_name', read_only=True)
    student_spc = serializers.CharField(source='clearance_assignment.student.spc', read_only=True)
    botpc = serializers.CharField(source='clearance_assignment.botpc', read_only=True)
    generated_by_name = serializers.CharField(source='generated_by.get_full_name', read_only=True, allow_null=True)
    prepared_by_name = serializers.CharField(source='prepared_by.get_full_name', read_only=True, allow_null=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = BotPickupList
        fields = [
            'id', 'clearance_assignment', 'student_name', 'student_spc',
            'botpc', 'list_number', 'status', 'generated_at',
            'generated_by', 'generated_by_name', 'prepared_by',
            'prepared_by_name', 'prepared_at', 'parent_notified_at',
            'pickup_date', 'item_count', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'list_number', 'generated_at', 'created_at', 'updated_at']

    def get_item_count(self, obj):
        """Return count of distribution items"""
        return obj.distributions.count()


class BotPickupListDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for BOT Pickup Lists (includes distributions)"""
    student_name = serializers.CharField(source='clearance_assignment.student.get_full_name', read_only=True)
    student_spc = serializers.CharField(source='clearance_assignment.student.spc', read_only=True)
    botpc = serializers.CharField(source='clearance_assignment.botpc', read_only=True)
    generated_by_name = serializers.CharField(source='generated_by.get_full_name', read_only=True, allow_null=True)
    prepared_by_name = serializers.CharField(source='prepared_by.get_full_name', read_only=True, allow_null=True)
    distributions = BotDistributionSerializer(many=True, read_only=True)

    class Meta:
        model = BotPickupList
        fields = [
            'id', 'clearance_assignment', 'student_name', 'student_spc',
            'botpc', 'list_number', 'status', 'generated_at',
            'generated_by', 'generated_by_name', 'prepared_by',
            'prepared_by_name', 'prepared_at', 'parent_notified_at',
            'pickup_date', 'distributions', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'list_number', 'generated_at', 'created_at', 'updated_at']


class BotPickupListCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating BOT Pickup Lists"""

    class Meta:
        model = BotPickupList
        fields = [
            'clearance_assignment', 'generated_by', 'pickup_date', 'notes'
        ]
