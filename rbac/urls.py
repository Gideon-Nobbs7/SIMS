from django.urls import path

from .views import (AssignRolePagesView, AssignRolePermissionsView,
                    AssignUserRoleView, PagesView, PermissionsView,
                    RoleDetailView, RoleListView, RolePagesDetailView,
                    RolePermissionsDetailView, UserPagesView,
                    UserPermissionsView, UserRoleDetailView)

urlpatterns = [
    # Get current user's permissions and pages
    path("permissions/me", UserPermissionsView.as_view(), name="user_permissions_pages"),
    path("pages/me", UserPagesView.as_view(), name="user_pages"),
    path("permissions", PermissionsView.as_view(), name="permissions_list"),
    path("pages", PagesView.as_view(), name="pages_list"),

    # Role Management
    path("roles", RoleListView.as_view(), name="role-list"),
    path("roles/<int:roleId>", RoleDetailView.as_view(), name="role_detail"),

    # Assign permissions and pages to roles
    path("roles/permissions", AssignRolePermissionsView.as_view(), name="assign_role_permissions"),
    path("roles/permissions/<int:id>", RolePermissionsDetailView.as_view(), name="role_permissions_detail"),

    path("roles/pages", AssignRolePagesView.as_view(), name="assign_role_pages"),
    path("roles/pages/<int:id>", RolePagesDetailView.as_view(), name="role_pages_detail"),

    # Assign roles to users
    path("users/roles", AssignUserRoleView.as_view(), name="user_roles"),
    path("users/roles/<int:id>", UserRoleDetailView.as_view(), name="update_user_roles"),
]