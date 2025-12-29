from rest_framework import serializers

from accounts.models import User

from .models import Page, Permission, Role, RolePage, RolePermission, UserRole


class RoleSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    customName = serializers.CharField(source="custom_name")
    # isActive = serializers.BooleanField(source="is_active")
    class Meta:
        model = Role
        fields = ['id', 'name', 'customName', 'description', 'block', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        id = validated_data.pop("id", None)
        defaults = validated_data
        obj, _ = Role.objects.update_or_create(
            id = id,
            defaults=defaults
        )
        return obj


class PermissionSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    customName = serializers.CharField(source="custom_name")
    apiPath = serializers.CharField(source="api_path")
    regexPath = serializers.CharField(source="regex_path")
    class Meta:
        model = Permission
        fields = ['id', 'name', 'customName', 'description', 'apiPath', 'method', 'wildcard', 'regexPath', 'open', 'block', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        id = validated_data.pop("id", None)
        defaults = validated_data
        obj, _ = Permission.objects.update_or_create(
            id = id,
            defaults=defaults
        )
        return obj


class PageSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    customName = serializers.CharField(source="custom_name")
    class Meta:
        model = Page
        fields = ['id', 'name', 'customName', 'description', 'icon', 'route', 'parent', 'order', 'open', 'block', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        id = validated_data.pop("id", None)
        defaults = validated_data
        obj, _ = Page.objects.update_or_create(
            id = id,
            defaults=defaults
        )
        return obj


class UserRoleListSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all()
    )
    roleIds = serializers.PrimaryKeyRelatedField(
        source="role",
        queryset=Role.objects.all()
    )
    email = serializers.SerializerMethodField()
    roleName = serializers.SerializerMethodField()
    assignedBy = serializers.PrimaryKeyRelatedField(
        source="assigned_by",
        read_only=True
    )
    
    class Meta:
        model = UserRole
        fields = ['id', 'user', 'email', 'roleIds', 'roleName', 'description', 'block', 'assigned_at', 'assignedBy']
        read_only_fields = ['id', 'assigned_at']

    def get_email(self, obj):
        return obj.user.email
    
    def get_roleName(self, obj):
        return obj.role.name
    

class UserRoleSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all()
    )
    roleIds = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(
            queryset=Role.objects.all()
        )
    )
    email = serializers.SerializerMethodField()
    roleName = serializers.SerializerMethodField()
    assignedBy = serializers.PrimaryKeyRelatedField(
        source="assigned_by",
        read_only=True
    )
    
    class Meta:
        model = UserRole
        fields = ['id', 'user', 'email', 'roleIds', 'roleName', 'description', 'block', 'assigned_at', 'assignedBy']
        read_only_fields = ['id', 'assigned_at']

    def get_email(self, obj):
        return obj.user.email
    
    def get_roleName(self, obj):
        return obj.role.name
    
    def create(self, validated_data):
        id = validated_data.pop("id", None)
        role_ids = validated_data.pop("roleIds", [])
        user = validated_data["user"]
        assigned_by = self.context["request"].user

        created_roles = []

        for role in role_ids:
            obj, created = UserRole.objects.update_or_create(
                id=id,
                user=user,
                role=role,
                defaults={
                    "description": validated_data.get("description"),
                    "block": validated_data.get("block", 0),
                    "assigned_by": assigned_by
                }
            )
            created_roles.append(obj)
        return created_roles
    
    # def update(self, instance, validated_data):
    #     id = validated_data.pop("id", None)
    #     role_ids = validated_data.pop("roleIds", [])
    #     user = validated_data["user"]
    #     assigned_by = self.context["request"].user

    #     existing_roles = UserRole.objects.filter(user=user)

    #     role = role_ids[0]

    #     updated_roles = []
    #     for role in role_ids:
    #         obj, _ = UserRole.objects.update_or_create(
    #             id=id,
    #             user=user,
    #             role=role,
    #             defaults={
    #                 "description": validated_data.get("description", instance.description),
    #                 "block": validated_data.get("block", instance.block),
    #                 "assigned_by": assigned_by
    #             }
    #         )
    #         updated_roles.append(obj)
        
    #     # Remove roles not included in update payload
    #     # One role to a user
    #     # existing_roles.exclude(
    #     #     role__in=[r.id for r in role_ids]
    #     # ).delete()
    #     return updated_roles[0] if updated_roles else instance   

    def update(self, instance, validated_data):
        roles = validated_data.pop("roleIds", None)
        description = validated_data.pop("description", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        
        if roles:
            instance.role = roles[0]
        if description is not None:
            instance.description = description

        instance.save()
        return instance 


class RolePermissionCreateSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    roleId = serializers.PrimaryKeyRelatedField(
        source="role", 
        queryset=Role.objects.all()
    )
    permissionIds = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(
            queryset=Permission.objects.all()
        )
    )
    class Meta:
        model = RolePermission
        fields = ['id', 'roleId', 'permissionIds', 'description', 'block', 'created_at']
        read_only_fields = ['id', 'created_at']


class RolePermissionUpdateSerializer(serializers.ModelSerializer):
    roleId = serializers.PrimaryKeyRelatedField(
        source="role", 
        queryset=Role.objects.all()
    )
    permissionId = serializers.PrimaryKeyRelatedField(
        source="permission", 
        queryset=Permission.objects.all()
    )

    class Meta:
        model = RolePage
        fields = ['id', 'roleId', 'permissionId', 'description', 'block']
        read_only_fields = ['id']


class RolePermissionListSerializer(serializers.ModelSerializer):
    roleId = serializers.PrimaryKeyRelatedField(
        source="role", 
        queryset=Role.objects.all()
    )
    roleName = serializers.CharField(source='role.name')
    permissionIds = serializers.PrimaryKeyRelatedField(
        source="permission", 
        queryset=Permission.objects.all()
    )
    permissionName = serializers.CharField(source='permission.name')
    roleCustomName = serializers.CharField(source='role.custom_name')
    permissionCustomName = serializers.CharField(source='permission.custom_name')

    class Meta:
        model = RolePermission
        fields = ['id', 'roleId', 'roleName', 'roleCustomName', 'permissionIds', 'permissionName', 'permissionCustomName', 'description', 'block', 'created_at']
        read_only_fields = ['id', 'created_at']


class RolePageCreateSerializer(serializers.ModelSerializer):
    roleId = serializers.PrimaryKeyRelatedField(
        source="role", 
        queryset=Role.objects.all()
    )
    pageIds = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(
            queryset=Page.objects.all()
        )
    )

    class Meta:
        model = RolePage
        fields = ['id', 'roleId', 'pageIds', 'description', 'block', 'created_at']
        read_only_fields = ['id', 'created_at']


class RolePageUpdateSerializer(serializers.ModelSerializer):
    roleId = serializers.PrimaryKeyRelatedField(
        source="role", 
        queryset=Role.objects.all()
    )
    pageId = serializers.PrimaryKeyRelatedField(
        source="page", 
        queryset=Page.objects.all()
    )

    class Meta:
        model = RolePage
        fields = ['id', 'roleId', 'pageId', 'description', 'block']
        read_only_fields = ['id']


class RolePageListSerializer(serializers.ModelSerializer):
    roleId = serializers.PrimaryKeyRelatedField(
        source="role", 
        queryset=Role.objects.all()
    )
    roleName = serializers.CharField(source='role.name')
    pageIds = serializers.PrimaryKeyRelatedField(
        source="page", 
        queryset=Page.objects.all()
    )
    pageName = serializers.CharField(source='page.name')
    roleCustomName = serializers.CharField(source='role.custom_name')
    pageCustomName = serializers.CharField(source='page.custom_name')
    route = serializers.CharField(source='page.route')

    class Meta:
        model = RolePage
        fields = ['id', 'roleId', 'roleName', 'roleCustomName', 'pageIds', 'pageName', 'pageCustomName', 'route', 'description', 'block', 'created_at']
        
    def get_roleName(self, obj):
        return obj.role.name
    
    def get_pageName(self, obj):
        return obj.page.name
    