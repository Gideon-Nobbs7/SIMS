# from django.contrib.auth.models import User
from django.contrib.auth import get_user_model
from django.core.cache import cache
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

# from .decorators import require_permission, require_role
from .engine import get_user_rbac_bundle, get_user_rbac_bundle_pages
from .models import Page, Permission, Role, RolePage, RolePermission, UserRole
from .serializers import *

User = get_user_model()


class UserPermissionsView(APIView):
    """
    Get current user's permissions and accessible pages
    """
    def get(self, request):
        if not request.user.is_authenticated:
            return Response({
                "error": "Authentication required"
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        user_roles = UserRole.objects.filter(
            user=request.user,
            block=0,
            role__block=0
        ).select_related("role")

        roles_data = []
        all_permissions = []
        all_pages = []

        for user_role in user_roles:
            role = user_role.role
            roles_data.append({
                "id": role.id,
                "name": role.name,
                "custom_name": role.custom_name,
                "description": role.description
            })

            # Get permissions for this role
            permissions = role.get_permissions()
            all_permissions.extend(permissions)

            # Get roles for this role
            pages = role.get_pages()
            all_pages.extend(pages)
        
        # Remove deuplicates
        unique_permissions = {p["id"]: p for p in all_permissions}.values()
        unique_pages = {p["id"]: p for p in all_pages}.values()

        # Sort pages in order
        sorted_pages = sorted(unique_pages, key=lambda x: x["order"])

        page_tree = self._build_page_tree(sorted_pages)

        return Response({
            "user": {
                "id": request.user.id,
                "username": request.user.username,
                "email": request.user.email,
                "is_superuser": request.user.is_superuser
            },
            "roles": roles_data,
            "permissions": list(unique_permissions),
            "pages": page_tree
        })
    
    def _build_page_tree(self, pages):
        """Build hierarchical page structure"""
        page_dict = {p['id']: {**p, 'children': []} for p in pages}
        tree = []
        
        for page in pages:
            if page['parent_id'] is None:
                tree.append(page_dict[page['id']])
            else:
                parent = page_dict.get(page['parent_id'])
                if parent:
                    parent['children'].append(page_dict[page['id']])
        return tree
    
class UserPagesView(APIView):
    def get(self, request):
        user = request.user
        user_page_bundle = get_user_rbac_bundle_pages(user)
        return Response(user_page_bundle, status=status.HTTP_200_OK)

class PermissionsView(APIView):
    def get(self, request):
        permissions = Permission.objects.all()
        serializer = PermissionSerializer(permissions, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    

class PagesView(APIView):
    def get(self, request):
        pages = Page.objects.all()
        serializer = PageSerializer(pages, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class RoleListView(APIView):
    """
    List and create roles
    """
    # @require_permission(permission_name="view_roles")
    def get(self, request):
        roles = Role.objects.all()
        serializer = RoleSerializer(roles, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @swagger_auto_schema(
        operation_description="Role Creation Docs",
        responses={
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RoleSerializer
    )
    
    # @require_permission(permission_name="create_role")
    def post(self, request):
        serializer = RoleSerializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RoleDetailView(APIView):
    """
    Get, update, delete specific role
    """
    # @require_permission(permission_name="view_role")
    def get(self, request, roleId):
        user = request.user
        try:
            role = Role.objects.get(id=roleId)
            serializer = RoleSerializer(role)
            
            # Include permissions and pages
            data = serializer.data
            data["permissions"] = role.get_permissions()
            data["pages"] = role.get_pages()
            
            return Response(data, status=status.HTTP_200_OK)
        except Role.DoesNotExist:
            return Response({
                "error": "Role not found"
            }, status=status.HTTP_404_NOT_FOUND)
    

    @swagger_auto_schema(
        operation_description="Role Update Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RoleSerializer
    )
    # @require_permission(permission_name="update_role")
    def put(self, request, roleId):
        try:
            role = Role.objects.get(id=roleId)
            serializer = RoleSerializer(role, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                
                # Clear cache
                cache.delete(f"role_permissions_{role.pk}")
                cache.delete(f"role_pages_{role.pk}")
                
                return Response(serializer.data, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Role.DoesNotExist:
            return Response({
                "error": "Role not found"
            }, status=status.HTTP_404_NOT_FOUND)
    
    # @require_permission(permission_name='delete_role')
    def delete(self, request, roleId):
        try:
            role = Role.objects.get(id=roleId)
            role.delete()  # Soft delete
            
            # Clear cache
            cache.delete(f"role_permissions_{role.pk}")
            cache.delete(f"role_pages_{role.pk}")
            
            return Response({
            "message": "Role deleted successfully"
            })
        except Role.DoesNotExist:
            return Response({
                "error": "Role not found"
            }, status=status.HTTP_404_NOT_FOUND)


class AssignRolePermissionsView(APIView):

    def get(self, request):
        role_permissions = RolePermission.objects.all()
        serializer = RolePermissionListSerializer(role_permissions, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @swagger_auto_schema(
        operation_description="Assign Permissions to Roles Creation Docs",
        responses={
            200: "Success",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RolePermissionCreateSerializer
    )
    # @require_permission(permission_name="assign_permissions")

    def post(self, request):
        """
        Assign multiple permissions to a role
        """
        serializer = RolePermissionCreateSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            role = serializer.validated_data["role"]
            permission_list = serializer.validated_data["permissionIds"]
            description = serializer.validated_data.get("description")
            block = serializer.validated_data.get("block", 0)

            results = []
            permissions_to_assign = []

            for perm in permission_list:
                role_perm, created = RolePermission.objects.update_or_create(
                    role=role,
                    permission=perm,
                    defaults={
                        "description": description,
                        "block": block
                    }
                )

                permissions_to_assign.append(role_perm.permission.custom_name)

                # If already existed and blocked, reactivate
                if not created:
                    role_perm.block = 0
                    role_perm.save()

                results.append({
                    "permissionName": perm.name,
                    "customName": perm.custom_name,
                    "created": created
                })

            cache.delete(f"role_permissions_{role.id}")

            return Response({
                "message": f"Successfully assigned {','.join(permissions_to_assign)} roles to {role.name}",
                "results": results
            })

        except Role.DoesNotExist:
            return Response({"error": "Role not found"}, status=status.HTTP_404_NOT_FOUND)

class RolePermissionsDetailView(APIView):
    """
    Get, update, delete specific role
    """
    # @require_permission(permission_name="view_role")
    def get(self, request, id):
        user = request.user
        try:
            role_perm = RolePermission.objects.get(id=id)
            serializer = RolePermissionListSerializer(role_perm)
            
            # Include permissions and pages
            data = serializer.data
            return Response(data, status=status.HTTP_200_OK)
        
        except RolePermission.DoesNotExist:
            return Response({
                "error": "Role permission not found"
            }, status=status.HTTP_404_NOT_FOUND)
    

    @swagger_auto_schema(
        operation_description="Role Permission Update Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RolePermissionUpdateSerializer
    )
    # @require_permission(permission_name="update_role")
    def put(self, request, id):
        try:
            role_perm = RolePermission.objects.get(id=id)
            serializer = RolePermissionUpdateSerializer(role_perm, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                
                # Clear cache
                cache.delete(f"role_permissions_{role_perm.id}")
                
                return Response(serializer.data, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        except RolePermission.DoesNotExist:
            return Response({
                "error": "Role permission not found"
            }, status=status.HTTP_404_NOT_FOUND)
    
    # @require_permission(permission_name='delete_role')
    def delete(self, request, id):
        try:
            role_perm = RolePermission.objects.get(id=id)
            role_perm.delete()  # Soft delete
            
            # Clear cache
            cache.delete(f"role_permissions_{role_perm.id}")
            cache.delete(f"role_pages_{role_perm.id}")
            
            return Response({
            "message": "Role permission deleted successfully"
            })
        
        except RolePermission.DoesNotExist:
            return Response({
                "error": "Role permission not found"
            }, status=status.HTTP_404_NOT_FOUND)


class AssignRolePagesView(APIView):
    def get(self, request):
        role_pages = RolePage.objects.all()
        serializer = RolePageListSerializer(role_pages, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @swagger_auto_schema(
        operation_description="Assign Pages to Roles Creation Docs",
        responses={
            200: "Success",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RolePageCreateSerializer
    )
    # @require_permission(permission_name="assign_pages")
    def post(self, request):
        """
        Assign multiple pages to a role
        """
        serializer = RolePageCreateSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            role = serializer.validated_data["role"]
            pages_list = serializer.validated_data["pageIds"]
            description = serializer.validated_data.get("description")
            block = serializer.validated_data.get("block", 0)

            results = []

            for page in pages_list:

                role_page, created = RolePage.objects.update_or_create(
                    role=role,
                    page=page,
                    defaults={
                        "description": description,
                        "block": block
                    }
                )

                # If already existed and blocked, reactivate
                if not created:
                    role_page.block = 0
                    role_page.save()

                results.append({
                    "page": role_page.page.name,
                    "route": role_page.page.route,
                    "created": created
                })

            cache.delete(f"role_pages_{role.id}")

            return Response({
                "message": f"Assigned {len(pages_list)} pages to role {role.name}",
                "results": results
            })

        except Role.DoesNotExist:
            return Response({"error": "Role not found"}, status=status.HTTP_404_NOT_FOUND)
        

class RolePagesDetailView(APIView):
    """
    Get, update, delete specific role
    """
    # @require_permission(permission_name="view_role")
    def get(self, request, id):
        user = request.user
        try:
            role_page = RolePage.objects.get(id=id)
            serializer = RolePageListSerializer(role_page)
            
            # Include permissions and pages
            data = serializer.data
            return Response(data, status=status.HTTP_200_OK)
        
        except RolePage.DoesNotExist:
            return Response({
                "error": "Role page not found"
            }, status=status.HTTP_404_NOT_FOUND)
    

    @swagger_auto_schema(
        operation_description="Role Page Update Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=RolePageUpdateSerializer
    )
    # @require_permission(permission_name="update_role")
    def put(self, request, id):
        try:
            role_page = RolePage.objects.get(id=id)
            serializer = RolePageUpdateSerializer(role_page, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                
                # Clear cache
                cache.delete(f"role_pages_{role_page.id}")
                
                return Response(serializer.data, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        except RolePage.DoesNotExist:
            return Response({
                "error": "Role permission not found"
            }, status=status.HTTP_404_NOT_FOUND)
    
    # @require_permission(permission_name='delete_role')
    def delete(self, request, id):
        try:
            role_perm = RolePage.objects.get(id=id)
            role_perm.delete()  # Soft delete
            
            # Clear cache
            cache.delete(f"role_pages_{role_perm.id}")
            
            return Response({
            "message": "Role page deleted successfully"
            })
        
        except RolePage.DoesNotExist:
            return Response({
                "error": "Role page not found"
            }, status=status.HTTP_404_NOT_FOUND)
    
        

class AssignUserRoleView(APIView):
    def get(self, request):
        user_roles = UserRole.objects.filter(user__is_staff=True).all()
        serializer = UserRoleListSerializer(user_roles, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @swagger_auto_schema(
        operation_description="Assign Roles to Users Creation Docs",
        responses={
            200: "Success",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=UserRoleSerializer
    )
    # @require_permission(permission_name="assign_user_to_a_role")
    def post(self, request):
        """
        Assign multiple roles to a user
        """
        serializer = UserRoleSerializer(
            data=request.data,
            context={"request": request}
        )

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = serializer.validated_data["user"]
            role_ids = serializer.validated_data["roleIds"]
            description = serializer.validated_data.get("description")
            block = serializer.validated_data.get("block", 0)
            assigned_by = request.user

            results = []
            role_names_to_assign = []

            for role in role_ids:
                user_role, created = UserRole.objects.update_or_create(
                    user=user,
                    role=role,
                    defaults={
                        "description": description,
                        "block": block,
                        "assigned_by": assigned_by
                    }
                )
                role_names_to_assign.append(user_role.role.name)

                # If it already exists but was blocked, reactivate it
                if not created:
                    user_role.block = 0
                    user_role.save()

                results.append({
                    "role": role.name,
                    "created": created
                })

            # Clear user cache
            cache.delete_pattern(f"user_permissions_{user.id}_*")
            cache.delete_pattern(f"user_perm_*_{user.id}_*")

            return Response({
                "message": f"Successfully assigned {','.join(role_names_to_assign)} roles to {user.full_name}",
                "results": results
            })

        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
        except Role.DoesNotExist:
            return Response({"error": "Role not found"}, status=status.HTTP_404_NOT_FOUND)

        
class UserRoleDetailView(APIView):
    @swagger_auto_schema(
        operation_description="Assign Roles to Users Creation Docs",
        responses={
            200: "Success",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=UserRoleSerializer
    )
    def put(self, request, id):
        try:
            instance = UserRole.objects.filter(id=id).first()
        except UserRole.DoesNotExist:
            return Response({
                "error": "UserRole not found"
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = UserRoleSerializer(
            instance=instance,
            data=request.data,
            # context={"request": request},
            partial=True
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        user = serializer.validated_data["user"]
        role_ids = serializer.validated_data["roleIds"]
        return Response({
            "message": f"Successfully updated roles for user {user.full_name}"
        }, status=status.HTTP_200_OK)
    

    def delete(self, request, id):
        try:
            user_role = UserRole.objects.filter(id=id).first()
        except UserRole.DoesNotExist:
            return Response({
                "error": "UserRole not found"
            }, status=status.HTTP_404_NOT_FOUND)
        
        user_role.delete()
        return Response({
            "message": "User Role deleted successfully"
        }, status=status.HTTP_200_OK)

        

