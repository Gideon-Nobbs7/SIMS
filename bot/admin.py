from django.contrib import admin

from bot.models import (BotBrand, BotCategory, BotClearanceAssignment,
                        BotClearanceSelection, BotDistribution, BotItem,
                        BotPickupList, BotRequirementItem,
                        BotRequirementTemplate, BotSizeVariant)


@admin.register(BotCategory)
class BotCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'is_active', 'display_order', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name', 'code']
    ordering = ['display_order', 'name']


@admin.register(BotItem)
class BotItemAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'category', 'item_type', 'has_size', 'has_brands', 'is_active', 'created_at']
    list_filter = ['category', 'item_type', 'has_size', 'has_brands', 'is_active']
    search_fields = ['name', 'code']
    ordering = ['category', 'name']


@admin.register(BotBrand)
class BotBrandAdmin(admin.ModelAdmin):
    list_display = ['name', 'bot_item', 'price', 'stock_quantity', 'is_default', 'is_available', 'is_active', 'created_at']
    list_filter = ['bot_item', 'is_default', 'is_available', 'is_active']
    search_fields = ['name', 'code']
    ordering = ['bot_item', '-is_default', 'name']


@admin.register(BotSizeVariant)
class BotSizeVariantAdmin(admin.ModelAdmin):
    list_display = ['size_name', 'size_code', 'bot_item', 'display_order', 'is_active', 'created_at']
    list_filter = ['bot_item', 'is_active']
    search_fields = ['size_name', 'size_code']
    ordering = ['bot_item', 'display_order']


@admin.register(BotRequirementTemplate)
class BotRequirementTemplateAdmin(admin.ModelAdmin):
    list_display = ['name', 'school_class', 'term', 'acadyr', 'boarding_type', 'gender', 'is_active', 'created_at']
    list_filter = ['school_class', 'term', 'acadyr', 'boarding_type', 'gender', 'is_active']
    search_fields = ['name']
    ordering = ['-created_at']


@admin.register(BotRequirementItem)
class BotRequirementItemAdmin(admin.ModelAdmin):
    list_display = ['requirement_template', 'bot_item', 'quantity', 'is_mandatory', 'display_order', 'created_at']
    list_filter = ['requirement_template', 'is_mandatory']
    search_fields = ['bot_item__name']
    ordering = ['requirement_template', 'display_order']


@admin.register(BotClearanceAssignment)
class BotClearanceAssignmentAdmin(admin.ModelAdmin):
    list_display = ['botpc', 'student', 'status', 'total_amount', 'amount_paid', 'balance', 'payment_deadline', 'created_at']
    list_filter = ['status', 'term', 'acadyr']
    search_fields = ['botpc', 'student__first_name', 'student__last_name', 'student__spc']
    ordering = ['-created_at']
    readonly_fields = ['botpc', 'balance']


@admin.register(BotClearanceSelection)
class BotClearanceSelectionAdmin(admin.ModelAdmin):
    list_display = ['clearance_assignment', 'bot_item', 'bot_brand', 'size_variant', 'quantity', 'total_price', 'status', 'created_at']
    list_filter = ['status', 'bot_item']
    search_fields = ['clearance_assignment__botpc', 'bot_item__name']
    ordering = ['-created_at']
    readonly_fields = ['total_price']


@admin.register(BotPickupList)
class BotPickupListAdmin(admin.ModelAdmin):
    list_display = ['list_number', 'clearance_assignment', 'status', 'generated_at', 'prepared_at', 'pickup_date']
    list_filter = ['status', 'generated_at']
    search_fields = ['list_number', 'clearance_assignment__botpc', 'clearance_assignment__student__first_name']
    ordering = ['-generated_at']
    readonly_fields = ['list_number']


@admin.register(BotDistribution)
class BotDistributionAdmin(admin.ModelAdmin):
    list_display = ['pickup_list', 'clearance_selection', 'quantity_prepared', 'quantity_collected', 'status', 'verified', 'discrepancy', 'created_at']
    list_filter = ['status', 'verified', 'discrepancy']
    search_fields = ['pickup_list__list_number', 'clearance_selection__bot_item__name']
    ordering = ['-created_at']
