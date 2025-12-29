from django.contrib import admin

from .models import Page, Permission, Role, RolePage, RolePermission, UserRole


# @admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ['name', 'custom_name', 'block', 'created_at']
    list_filter = ['block', 'created_at']
    search_fields = ['name', 'custom_name', 'description']

admin.site.register(Role, RoleAdmin)

# @admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ['name', 'custom_name', 'method', 'api_path', 'wildcard', 'open', 'block']
    list_filter = ['method', 'wildcard', 'open', 'block']
    search_fields = ['name', 'custom_name', 'api_path', 'description']
admin.site.register(Permission, PermissionAdmin)

# @admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ['name', 'custom_name', 'route', 'parent', 'order', 'open', 'block']
    list_filter = ['open', 'block', 'parent']
    search_fields = ['name', 'custom_name', 'route']
    ordering = ['order', 'name']
admin.site.register(Page, PageAdmin)


# @admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ['user', 'role', 'block', 'assigned_at']
    list_filter = ['role', 'block', 'assigned_at']
    search_fields = ['user__username', 'user__email', 'role__name']
    # raw_id_fields = ['user', 'assigned_by']
admin.site.register(UserRole, UserRoleAdmin)


# @admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):
    list_display = ['role', 'permission', 'block', 'created_at']
    list_filter = ['role', 'block', 'created_at']
    search_fields = ['role__name', 'permission__name']
admin.site.register(RolePermission, RolePermissionAdmin)


# @admin.register(RolePage)
class RolePageAdmin(admin.ModelAdmin):
    list_display = ['role', 'page', 'block', 'created_at']
    list_filter = ['role', 'block', 'created_at']
    search_fields = ['role__name', 'page__name']
admin.site.register(RolePage, RolePageAdmin)