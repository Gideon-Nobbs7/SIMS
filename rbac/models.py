import re

from django.conf import settings
from django.core.cache import cache
from django.db import models

from enrollment.models import User

HTTP_METHODS = [
    ('GET', 'GET'),
    ('POST', 'POST'),
    ('PUT', 'PUT'),
    ('PATCH', 'PATCH'),
    ('DELETE', 'DELETE'),
    ('*', 'ALL METHODS'),
]

class Role(models.Model):
    name = models.CharField(max_length=50, unique=True)
    custom_name = models.CharField(max_length=100, blank=True, null=True, help_text="Display name for UI")
    description = models.TextField(blank=True, null=True)
    # is_active = models.BooleanField(default=True)
    block = models.IntegerField(default=0, choices=[(0, 'No'), (1, 'Yes')], help_text="1 = Blocked, 0 = Active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
    
    def __str__(self):
        return f"{self.name} - {self.custom_name}"
    
    def is_blocked(self):
        return self.block == 1
    
    def get_permissions(self):
        """"Get all Permissions associated with role Eg: View Students, View Reports"""
        cache_key = f"role_permissions_{self.id}"
        permissions = cache.get(cache_key)

        if permissions is None:
            permissions = list(
                Permission.objects.filter(
                    rolepermission__role=self,
                    rolepermission__block=0,
                    block=0
                ).values("id", "name", "custom_name", "api_path", "method", "wildcard", "regex_path", "open", "block")
            )
            # cache.set(cache_key, permissions, 5)
        return permissions
    
    def get_pages(self):
        cache_key = f"role_page_{self.id}"
        pages = cache.get(cache_key)

        if pages is None:
            pages = list(
                Page.objects.filter(
                    rolepage__role=self,
                    block=0
                ).values("id", "name", "custom_name", "icon", "route", "parent", "parent_icon", "order", "open", "block", "display")
            )
            # cache.set(cache_key, pages, 5)
        return pages
    

class Permission(models.Model):    
    name = models.CharField(max_length=100, unique=True)
    custom_name = models.CharField(max_length=150, blank=True, null=True, help_text="Display name for UI")
    description = models.TextField(blank=True, null=True)
    api_path = models.CharField(max_length=255, help_text="API endpoint path e.g., /api/enrollment/student/")
    method = models.CharField(max_length=10, choices=HTTP_METHODS, default='GET')
    wildcard = models.BooleanField(default=False, help_text="If True, matches paths starting with api_path")
    regex_path = models.CharField(max_length=255, blank=True, null=True, help_text="Regex pattern for dynamic paths")
    open = models.IntegerField(default=0, choices=[(0, 'Protected'), (1, 'Open')], help_text="1 = Open to all, 0 = Requires permission")
    block = models.IntegerField(default=0, choices=[(0, 'Active'), (1, 'Blocked')], help_text="1 = Disabled, 0 = Active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=["api_path", "method"]),
            models.Index(fields=["block", "open"])
        ]
    
    def __str__(self):
        return f"{self.custom_name or self.name} ({self.method} {self.api_path})"
    
    def is_blocked(self):
        return self.block == 1
    
    def is_open(self):
        return self.open == 1
    
    def matches_path(self, path, method):
        """Check if this permission matches the given path and method"""
        if self.is_blocked():
            return False
        
        perm_path = self.api_path.rstrip("/")
        check_path = path.rstrip("/")

        if self.method != "*" and self.method != method:
            return False
        
        if check_path == perm_path:
            return True
        
        if self.wildcard:
            if check_path.startswith(perm_path):
                remaining = check_path[len(perm_path):]
                if not remaining or remaining.startswith("/"):
                    return True
        
        if self.regex_path:
            try:
                if re.match(self.regex_path, check_path):
                    return True
            except re.error:
                pass
        return False
    

class Page(models.Model):
    name = models.CharField(max_length=100, unique=True, help_text="Unique identifier for the page")
    custom_name = models.CharField(max_length=150, help_text="Display name shown in UI")
    description = models.TextField(blank=True, null=True)
    icon = models.CharField(max_length=50, blank=True, null=True, help_text="Icon class or name")
    route = models.CharField(max_length=255, help_text="Frontend route path e.g., /dashboard", null=True, blank=True)
    parent = models.CharField(max_length=255, help_text="Parent and can have children", null=True, blank=True)
    parent_icon = models.CharField(max_length=50, null=True, blank=True, help_text="Parent icon")
    order = models.IntegerField(default=0, help_text="Display order in menu")
    open = models.IntegerField(default=0, choices=[(0, "Protected"), (1, "Open")], help_text="1 = Visible to all, 0 = Requires role")
    block = models.IntegerField(default=0, choices=[(0, "Active"), (1, "Blocked")], help_text="1 = Hidden, 0 = Visible")
    display = models.IntegerField(default=0, choices=[(0, "No"), (1, "Yes")], null=True, blank=True, help_text="1 = Hidden, 0 = Display")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # upload display is turned off (0)
    # add parent icon

    class Meta:
        ordering = ["order", "name"]
    
    def __str__(self):
        return self.custom_name
    
    def is_blocked(self):
        return self.block == 1
    
    def is_open(self):
        return self.open == 1
    
    def is_display(self):
        return self.open == 1
    

class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)
    description = models.TextField(blank=True, null=True)
    block = models.IntegerField(default=0, choices=[(0, "Active"), (1, "Blocked")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("role","permission")
    
    def __str__(self):
        return f"{self.role.name} - {self.permission.name}"
    
    def is_blocked(self):
        return self.block == 1


class RolePage(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    page = models.ForeignKey(Page, on_delete=models.CASCADE)
    description = models.TextField(blank=True, null=True)
    block = models.IntegerField(default=0, choices=[(0, "Active"), (1, "Blocked")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("role", "page")
    
    def __str__(self):
        return f"{self.role.name} - {self.page.custom_name}"
    
    def is_blocked(self):
        return self.block == 1
    

class UserRole(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="user_roles")
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    description = models.TextField(blank=True, null=True)
    block = models.IntegerField(default=0, choices=[(0, "Active"), (1, "Blocked")])
    assigned_at = models.DateTimeField(auto_now_add=True)
    assigned_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_roles")
    
    def __str__(self):
        return f"{self.user.username} - {self.role.name}"
    
    def is_blocked(self):
        return self.block == 1