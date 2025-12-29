# rbac/middleware.py
import logging
import re

from asgiref.sync import iscoroutinefunction, sync_to_async
from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.utils.decorators import sync_and_async_middleware
from rest_framework import status

from .engine import (has_admin_role, user_has_page_access,
                     user_has_rbac_permission)
from .models import Permission, UserRole
from .utils import *

logger = logging.getLogger(__name__)


EXEMPT_PATHS = [
        r'^/auth/signup/?$',
        r'^/auth/login/?$',
        r'^/auth/refresh_token/?$',
        r'^/auth/token/verify/?$',
        r'^/auth/password/reset',
        r'^/auth/password/reset/confirm',
        r'^/auth/otp/resend/?$',
        r'^/auth/otp/verify/?$',
        r'^/auth/',
        r'^/admin/',
        r'^/finance/',
        r'^/bot/',
        r'^/static/',
        r'^/media/',
        r'^/docs/$',
        r'^/redoc/$',
        r'^/swagger/$',
    ]

API_PATHS = [
    # r'^/auth/',
    # r'^/bot/',
    r'^/enrollment/',
    # r'^/finance/',
    r'^/transport/',
    r'^/bootstrap/',
    r'^/rbac/',
]

# Frontend routes based on pages from RBAC setup
FRONTEND_ROUTES = [
    # Applicant/Student routes
    r'^/applicant/my_applications/?$',
    r'^/applicant/my_transport/?$',
    r'^/applicant/form/?$',
    
    # Admin routes - Upload
    r'^/admin/upload/?$',
    
    # Admin routes - User Management
    r'^/admin/users/?$',
    r'^/admin/roles/?$',
    r'^/admin/pages/?$',
    r'^/admin/permissions/?$',
    r'^/admin/user_roles/?$',
    r'^/admin/role_permissions/?$',
    r'^/admin/role_pages/?$',
    
    # Admin routes - Online Admissions
    r'^/admin/draft/?$',
    r'^/admin/pending/?$',
    r'^/admin/verified/?$',
    r'^/admin/approved/?$',
    r'^/admin/admitted/?$',
    r'^/admin/rejected/?$',
    
    # Admin routes - Transport
    r'^/admin/bus_tracking/?$',
    r'^/admin/buses/?$',
    r'^/admin/drivers/?$',
    r'^/admin/routes/?$',
    r'^/admin/driver_bus_routes/?$',
    r'^/admin/transport_types/?$',
    r'^/admin/transport_tariffs/?$',
    r'^/admin/generated_fuel_coupons/?$',
    r'^/admin/my_fuel_requests/?$',
    r'^/admin/pending_L1_approval/?$',
    r'^/admin/pending_L2_approval/?$',
    r'^/admin/all_fuel_requests/?$',
    r'^/admin/my_maintenance_requests/?$',
    r'^/admin/pending_maintenance_requests/?$',
    r'^/admin/all_maintenance_requests/?$',
]


def _is_exempt(path: str) -> bool:
    for p in EXEMPT_PATHS:
        if re.match(p, path):
            return True
    return False

def _is_api_path(path: str) -> bool:
    """Check if path is an API endpoint"""
    for pattern in API_PATHS:
        if re.match(pattern, path):
            return True
    return False

def _is_frontend_route(path: str) -> bool:
    """Check if path is a frontend route"""
    for pattern in FRONTEND_ROUTES:
        if re.match(pattern, path):
            return True
    return False

@sync_and_async_middleware
def rbac_middleware(get_response):
    """
    Async-capable middleware suitable for Daphne.
    Place this high in MIDDLEWARE so it runs before views.
    """
    if iscoroutinefunction(get_response):
        # Async path
        async def middleware(request):
            # Skip RBAC if disabled
            if not getattr(settings, "RBAC_ENABLED", True):
                return await get_response(request)

            path = request.path_info
            method = request.method.upper()

            # Quick allow exempt paths
            if _is_exempt(path):
                return await get_response(request)

            # Check for auth header
            auth_header = request.headers.get("Authorization", "")
            if not auth_header:
                return JsonResponse({
                    "error": "Authentication required",
                    "detail": "No authentication token provided",
                    "path": path,
                    "method": method
                }, status=status.HTTP_401_UNAUTHORIZED)

            # Extract token
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
            else:
                token = auth_header

            # Decode token (wrap in sync_to_async)
            token_payload = await sync_to_async(decode_access_token)(token=token)
            if not token_payload:
                return JsonResponse({
                    "error": "Invalid token",
                    "detail": "Token is invalid or expired",
                    "path": path,
                    "method": method
                }, status=status.HTTP_401_UNAUTHORIZED)

            if "error" in token_payload:
                return JsonResponse({
                    "error": token_payload["error"],
                    "detail": token_payload.get("detail", "Token is invalid")
                }, status=401)

            user_id = token_payload.get("user_id")
            if not user_id:
                return JsonResponse({
                    "error": "Invalid token",
                    "detail": "Token does not contain user ID",
                    "path": path,
                    "method": method
                }, status=status.HTTP_401_UNAUTHORIZED)

            # Get user from token (wrap in sync_to_async)
            user = await sync_to_async(get_user_from_token)(token=token)
            if not user:
                return JsonResponse({
                    "error": "Authentication required",
                    "detail": "User not found"
                }, status=status.HTTP_401_UNAUTHORIZED)

            # Attach user to request
            request.user = user

            # If superuser -> allow
            if user.is_superuser:
                return await get_response(request)

            # Call RBAC engine in threadpool (engine functions are sync)
            is_api = _is_api_path(path)
            is_frontend = _is_frontend_route(path)
        
            if is_api:
                ok, reason = await sync_to_async(user_has_rbac_permission)(user, path, method)
                if not ok:
                    return JsonResponse({
                        "error": "Access denied",
                        "detail": reason,
                        "type": "permission"
                    }, status=status.HTTP_403_FORBIDDEN)
            
            elif is_frontend:
                ok, reason = await sync_to_async(user_has_page_access)(user, path)
                if not ok:
                    return JsonResponse({
                        "error": "Access denied",
                        "detail": reason,
                        "type": "page"
                    }, status=status.HTTP_403_FORBIDDEN)
            
            else:
                # Default behavior: check permissions for all authenticated requests
                ok, reason = await sync_to_async(user_has_rbac_permission)(user, path, method)
                if not ok:
                    return JsonResponse({
                        "error": "Access denied",
                        "detail": reason,
                        "type": "permission"
                    }, status=status.HTTP_403_FORBIDDEN)
            # Continue to next middleware/view
            return await get_response(request)
        return middleware
    
    else:
        # Sync path
        def middleware(request):
            # Skip RBAC if disabled
            if not getattr(settings, "RBAC_ENABLED", True):
                return get_response(request)

            path = request.path_info
            method = request.method.upper()

            # Quick allow exempt paths
            if _is_exempt(path):
                return get_response(request)

            # Check for auth header
            auth_header = request.headers.get("Authorization", "")
            if not auth_header:
                return JsonResponse({
                    "error": "Authentication required",
                    "detail": "No authentication token provided",
                    "path": path,
                    "method": method
                }, status=status.HTTP_401_UNAUTHORIZED)

            # Extract token
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
            else:
                token = auth_header

            # Decode token
            token_payload = decode_access_token(token=token)
            if not token_payload:
                return JsonResponse({
                    "error": "Invalid token",
                    "detail": "Token is invalid or expired",
                    "path": path,
                    "method": method
                }, status=status.HTTP_401_UNAUTHORIZED)

            if "error" in token_payload:
                return JsonResponse({
                    "error": token_payload["error"],
                    "detail": token_payload.get("detail", "Token is invalid")
                }, status=401)

            user_id = token_payload.get("user_id")
            if not user_id:
                return JsonResponse({
                    "error": "Invalid token",
                    "detail": "Token does not contain user ID",
                    "path": path,
                    "method": method
                }, status=status.HTTP_401_UNAUTHORIZED)

            # Get user from token
            user = get_user_from_token(token=token)
            if not user:
                return JsonResponse({
                    "error": "Authentication required",
                    "detail": "User not found"
                }, status=status.HTTP_401_UNAUTHORIZED)

            # Attach user to request
            request.user = user

            # If superuser -> allow
            if user.is_superuser:
                return get_response(request)
            
            is_api = _is_api_path(path)
            is_frontend = _is_frontend_route(path)  

            # Call RBAC engine
            if is_api:
                ok, reason = user_has_rbac_permission(user, path, method)
                if not ok:
                    return JsonResponse({
                        "error": "Access denied",
                        "detail": reason,
                        "type": "permission"
                    }, status=status.HTTP_403_FORBIDDEN)
            
            elif is_frontend:
                ok, reason = user_has_page_access(user, path)
                if not ok:
                    return JsonResponse({
                        "error": "Access denied",
                        "detail": reason,
                        "type": "page"
                    }, status=status.HTTP_403_FORBIDDEN)
            
            else:
                # Default behavior: check permissions for all authenticated requests
                ok, reason = user_has_rbac_permission(user, path, method)
                if not ok:
                    return JsonResponse({
                        "error": "Access denied",
                        "detail": reason,
                        "type": "permission"
                    }, status=status.HTTP_403_FORBIDDEN)
            # Continue to next middleware/view
            return get_response(request)
        
        return middleware