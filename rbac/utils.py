from os import getenv

import jwt
from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.core.cache import cache

from .models import Page, Permission, UserRole

User = get_user_model()


def decode_access_token(token):
    """
    Decode JWT token and return dict {user_id, **extra}
    """
    try:
        if token.startswith("Bearer "):
            token = token[7:]
        
        payload = jwt.decode(
            jwt=token,
            key=getenv("SECRET_KEY"),
            algorithms=["HS256"]
        )
        print("User ID: ", payload.get("user_id"))

        return {
            "user_id": payload.get("user_id"),
            "exp": payload.get("exp")
        }
    except jwt.DecodeError:
        return {
            "error": "Decode Error",
            "detail": "The jwt could not be decoded"
        }
    except jwt.ExpiredSignatureError:
        return {
            "error": "Expired token",
            "detail": "The JWT token has been expired"
        }
    except Exception as e:
        return {
            "error": f"Token decode error at {str(e)}"
        }


def get_user_from_token(token):
    """
    Get user object from JWT. Returns User object or None
    """
    payload = decode_access_token(token)

    if not payload:
        return None
    
    try:
        user = User.objects.get(id=payload["user_id"])
        return user
    except User.DoesNotExist:
        return None


def get_user_permissions(user_id):
    """
    Get all perrmissions for a user based on their roles. Returns list of permission dictionaries
    """
    cache_key = f"user_all_permissions_{user_id}"
    cached_permissions = cache.get(cache_key)

    if cached_permissions is not None:
        return cached_permissions
    
    user_roles = UserRole.objects.filter(
        user__id=user_id,
        block=0,
        role__block=0
    ).select_related("role")

    all_permissions = []

    for user_role in user_roles:
        role_permissions = user_role.role.get_permissions()
        # print("Role Permissions: ", role_permissions)
        all_permissions.extend(role_permissions)

    unique_permissions = {p["id"]:p for p in all_permissions}.values()
    unique_permissions = list(unique_permissions)
    print("=========================================")
    # print("Unique Permissions: ", unique_permissions)

    # Get only unblocked permissions
    filtered_permissions = [
        p for p in unique_permissions if p.get("block") == 0
    ]

    # cache.set(cache_key, filtered_permissions, 60*15)
    # print("Filtered Permissions: ", filtered_permissions)
    # return filtered_permissions
    return filtered_permissions


def check_permissions(user_id, requested_path, requested_method):
    """
    Check if user has permission for requested path and method
    
    Args:
        user_id (int): User ID
        requested_path (str): Requested URL path
        requested_method (str): HTTP method (GET, POST, etc.)
    
    Returns:
        tuple: (bool, str) - (has_permission, reason)
    """    
    requested_path = requested_path.rstrip('/')
    requested_method = requested_method.upper()
    
    cache_key = f"perm_check_{user_id}_{requested_method}_{requested_path}"
    cached_result = cache.get(cache_key)
    
    if cached_result is not None:
        return cached_result
    
    user_permissions = get_user_permissions(user_id)
    
    if not user_permissions:
        result = (False, "User has no permissions assigned")
        # cache.set(cache_key, result, 60 * 5)
        return result
    
    found_match = False
    
    for perm_data in user_permissions:
        # Create Permission object for matching
        perm = Permission(
            api_path=perm_data["api_path"],
            method=perm_data["method"],
            wildcard=perm_data.get("wildcard", False),
            regex_path=perm_data.get("regex_path")
        )
        
        if perm.matches_path(requested_path, requested_method):
            found_match = True
            
            if perm_data.get("open") == 1: # check if it is an open endpoint
                result = (True, f"Open endpoint - {perm_data['name']}")
            else:
                result = (True, f"Matched permission: {perm_data['name']}")
            
            # cache.set(cache_key, result, 60 * 5)
            return result
    
    if not found_match:
        result = (False, f"No permission found for {requested_method} {requested_path}")
        # cache.set(cache_key, result, 60 * 5)
        return result

def clear_user_permissions_cache(user_id):
    cache_key = f"user_all_permissions_{user_id}"
    cache.delete(cache_key)

    try:
        cache.delete_many(f"user_all_permissions_{user_id}_*")
    except AttributeError:
        pass
    return {"success": "Cache deleted"}


def get_user_pages(user_id):
    user_roles = UserRole.objects.filter(
        user__id=user_id,
        block=0,
        role__block=0,
        role__is_active=True
    ).select_related("role")

    all_pages = []

    for user_role in user_roles:
        role_pages = user_role.role.get_pages()
        all_pages.extend(role_pages)
    
    unique_pages = {p["id"]:p for p in all_pages}.values()
    unique_pages = list(unique_pages)
    print("=========================================")
    print("Unique Permissions: ", unique_pages)

    # Get only unblocked pages
    filtered_pages = [
        p for p in unique_pages if p.get("block") == 0
    ]

    print("Filtered Permissions: ", filtered_pages)
    return filtered_pages


def check_user_pages(user_id, route):
    """
    Check if user has permission for requested route
    
    Args:
        user_id (int): User ID
        route (str): Frontend URL path
    
    Returns:
        tuple: (bool, str) - (has_permission, reason)
    """
    requested_route = route.rstrip("/")
    
    user_pages = get_user_pages(user_id)

    if not user_pages:
        result = (False, "User has no pages assigned")
        # cache.set(cache_key, result, 5)
        return result
    
    for page_data in user_pages:
        # will check in the fuuture if the permission is open
        if page_data.get("open") == 1:
            page = Page(
                name=page_data["name"],
                icon=page_data["icon"],
                route=page_data["route"],
            )

            result = (True, "Open page - accessible to all authenticated users")
            # cache.set(cache_key, result, 60*5)
        
        page = Page(
            name=page_data["name"],
            icon=page_data["icon"],
            route=page_data["route"],
        )

        result = (True, f"Matched pages - {page_data['name']}")
        # cache.set(cache_key, result, 60*15)
        return result
    
    result = (True, f"No pages found for {requested_route}")
    # cache.set(cache_key, result, 60*5)
    return result