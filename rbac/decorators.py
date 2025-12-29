from functools import wraps

from django.core.cache import cache
from django.http import JsonResponse

from .models import Permission, UserRole


def get_request_from_args(args):
    for arg in args:
        if hasattr(arg, "user") and hasattr(arg, "method"):
            return arg
    return None


def require_permission(permission_name=None, api_path=None, method=None):
    """
    Decorator to check if user has specific permission
    Usage:
        @require_permission(permission_name='view_students')
        @require_permission(api_path='/api/enrollment/student/', method='GET')
    """

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            request = get_request_from_args(args)
            if not request:
                return JsonResponse({"detail": "Invalid request"}, status=400)
            
            if not request.user.is_authenticated:
                return JsonResponse({   
                    "error": "Authentication required"
                }, status=401)
            
            if request.user.is_superuser:
                return view_func(*args, **kwargs)
            
            if permission_name:
                if _has_permission_by_name(request.user, permission_name):
                    return view_func(*args, **kwargs)
                
            elif api_path and method:
                if _has_permission_by_path(request.user, api_path, method):
                    return view_func(*args, **kwargs)
            
            return JsonResponse({
                "error": "Access denied",
                "detail": "You do not have permission to perform this action"
            }, status=403)
        
        return wrapper
    return decorator


def require_role(*role_names):
    """
    Decorator to check if user has specific role(s)
    Usage:
        @require_role("Admin", "Teacher")
    """

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            # fbv(first arg: request), cbv(first arg: self)
            request = get_request_from_args(args)
            if not request:
                return JsonResponse({"detail": "Invalid request"}, status=400)
            
            if not request.user.is_authenticated:
                return JsonResponse({
                    "error": "Authentication required"
                }, status=401)
            
            if request.user.is_superuser:
                return view_func(*args, **kwargs)  
            
            user_roles = UserRole.objects.filter(
                user=request.user,
                block=0,
                role__name__in=role_names,
                role__block=0
            )
            print("USER ROLES MATCH FILTER:", user_roles.exists())

            if user_roles.exists():
                return view_func(*args, **kwargs)
            
            return JsonResponse({
                "error": "Access denied",
                "detail": f"Requires one of these roles: {' '.join(role_names)}"
            }, status=403)
        
        return wrapper
    return decorator


def _has_permission_by_name(user, permission_name):
    """Check if user has permission by name"""
    cache_key = f"user_perm_name_{user.id}_{permission_name}"
    has_perm = cache.get(cache_key)
    
    if has_perm is not None:
        return has_perm
    
    user_roles = UserRole.objects.filter(
        user=user,
        block=0,
        role__block=0
    ).select_related("role")
    
    for user_role in user_roles:
        perms = user_role.role.get_permissions()
        if any(p["name"] == permission_name for p in perms):
            # cache.set(cache_key, True, 60 * 15)
            return True
    
    # cache.set(cache_key, False, 60 * 15)
    return False


def _has_permission_by_path(user, api_path, method):
    """Check if user has permission by API path and method"""
    cache_key = f"user_perm_path_{user.id}_{method}_{api_path}"
    has_perm = cache.get(cache_key)
    
    if has_perm is not None:
        return has_perm
    
    user_roles = UserRole.objects.filter(
        user=user,
        block=0,
        role__block=0
    ).select_related("role")
    
    for user_role in user_roles:
        perms = user_role.role.get_permissions()
        for perm_data in perms:
            perm = Permission(
                api_path=perm_data["api_path"],
                method=perm_data["method"],
                wildcard=perm_data["wildcard"],
                regex_path=perm_data["regex_path"]
            )
            if perm.matches_path(api_path, method):
                # cache.set(cache_key, True, 60 * 15)
                return True
    
    # cache.set(cache_key, False, 60 * 15)
    return False