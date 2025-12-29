from django.contrib import admin

from .models import *

# Register your models here.
admin.site.register(Relationship)
admin.site.register(SchoolClass)
admin.site.register(StatusModel)
admin.site.register(KlassStatusTransition)
admin.site.register(Subject)
admin.site.register(Nationality)
admin.site.register(Stream)
@admin.register(BootstrapRule)
class BootstrapRuleAdmin(admin.ModelAdmin):
    list_display = ("id", "method", "endpoint", "block")
    list_filter = ("method", "block")
    search_fields = ("endpoint", "method")

@admin.register(BootstrapRuleTable)
class BootstrapRuleTableAdmin(admin.ModelAdmin):
    list_display = ("id", "table_name", "alias", "block")
    list_filter = ("table_name", "block")
    search_fields = ("table_name", "alias")