from typing import Any, Dict, List, Tuple

from .models import *


def _role_qs_for_user(user):
    return UserRole.objects.filter(user=user, block=0, role__block=0)


def get_user_roles(user):
    roles = list(
        _role_qs_for_user(user).select_related("role").values(
            "role__id", "role__name", "role__custom_name"
        )
    )
    return roles


def get_user_permissions(user):
    role_ids = _role_qs_for_user(user).values_list("role_id", flat=True)
    open_perms = Permission.objects.filter(open=1, block=0, wildcard=False)
    perms_qs = Permission.objects.filter(
        rolepermission__role__in=role_ids,
        rolepermission__block=0,
        block=0
    )
    perms = (
        open_perms
        .union(perms_qs)
        .values(
            "id", "name", "custom_name", "api_path", "method", "wildcard", "regex_path", "open", "block"
        )
    )
    return list(perms)


def get_user_pages(user):
    role_ids = _role_qs_for_user(user).values_list("role_id", flat=True)
    open_pages = Page.objects.filter(open=1, block=0)
    pages_qs = Page.objects.filter(
        rolepage__role__in=role_ids,
        rolepage__block=0,
        block=0
    ).values(
        "id", "name", "custom_name", "icon", "route", "parent", "order", "open", "block", "display", "parent_icon"
    )
    # pages = (
    #     open
    #     .union(pages_qs)
    #     .values(
    #         "id", "name", "custom_name", "api_path", "method", "wildcard", "regex_path", "open", "block"
    #     )
    # )
    pages = list(pages_qs)
    pages.sort(key=lambda x: x.get("order", 0))
    return pages


def has_admin_role(user):
    return UserRole.objects.filter(user=user, role__name="Admin").exists()


def user_has_page_access(user, route: str) -> Tuple[bool, str]:
    """
    Check if user has access to a frontend route/page.
    This is for FRONTEND route protection (React/Vue routes).
    
    Returns:
        (True, reason) if allowed, (False, reason) if denied
    """
    if not getattr(user, "is_authenticated", False):
        return False, "Authentication required"
    
    if getattr(user, "is_superuser", False):
        return True, "Superuser access"
    
    # Normalize route
    requested_route = (route or "").rstrip("/")
    if not requested_route:
        requested_route = "/"
    
    # Get user's pages
    pages = get_user_pages(user)
    if not pages:
        return False, "User has no page access"
    
    # Check for exact match or parent match
    for page in pages:
        page_route = (page.get("route") or "").rstrip("/")
        
        # Exact match
        if page_route == requested_route:
            return True, f"Page access: {page.get('custom_name')}"
        
        # Parent route match (e.g., /enrollment allows /enrollment/applications)
        if requested_route.startswith(page_route + "/"):
            return True, f"Parent page access: {page.get('custom_name')}"
    
    return False, f"No page access for route: {requested_route}"


def user_has_rbac_permission(user, path: str, method: str) -> Tuple[bool, str]:
    """
    Check if the user has permission for the given path and HTTP method.
    Returns (True, reason) or (False, reason).
    Uses Permission.matches_path() for exact/wildcard/regex matching.
    """
    if not getattr(user, "is_authenticated", False):
        return False, "Authentication required"

    if getattr(user, "is_superuser", False):
        return True, "Superuser"
    
    requested_path = (path or "").rstrip("/")
    requested_method = (method or "GET").upper()

    # is_admin = has_admin_role(user)
    # if not is_admin:
    #     return False, "User is not an admin"

    perms = get_user_permissions(user)
    if not perms:
        return False, "User has no permissions"
    
    for pd in perms:
        perm_obj = Permission(
            api_path=pd.get("api_path") or "",
            method=pd.get("method") or "*",
            wildcard=pd.get("wildcard", False) or False,
            regex_path=pd.get("regex_path") or None
        )
        if perm_obj.matches_path(requested_path, requested_method):
            return True, f"Open permission: {pd.get('name')}"
        
    return False, f"No permission found for {requested_method} {requested_path}"


def get_user_rbac_bundle(user) -> Dict[str, Any]:
    """
    Return roles, permissions and pages as a single bundle for the frontend.
    """
    return {
        "roles": get_user_roles(user),
        "permissions": get_user_permissions(user),
        "pages": get_user_pages(user)
    }


def get_user_rbac_bundle_pages(user) -> Dict[str, Any]:
    """
    Return roles, permissions and pages as a single bundle for the frontend.
    """
    return {
        "roles": get_user_roles(user),
        "pages": get_user_pages(user)
    }