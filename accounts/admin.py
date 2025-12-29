from django.contrib import admin

from .models import PasswordResetToken, User


class ApplicantUser(User):
    class Meta:
        proxy = True


class StaffUser(User):
    class Meta:
        proxy = True


class ApplicantUserAdmin(admin.ModelAdmin):
    list_display = ["email", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["email"]
    ordering = ["email"]
    readonly_fields = [
        "email",
        "password",
        "is_active",
        "last_login",
        "date_joined",
    ]
   
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "email",
                    "password",
                    "is_active",
                    "date_joined",
                    "last_login",
                )
            },
        ),
        (
            "Staff Status",
            {
                "fields": ("is_staff",),  
            },
        ),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_staff=False)

    def make_staff(self, request, queryset):
        # Custom action to make selected users staff
        queryset.update(is_staff=True)

    make_staff.short_description = "Make selected users admin or staff"

    actions = [make_staff]


class StaffUserAdmin(admin.ModelAdmin):
    list_display = ["email", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["email"]
    ordering = ["email"]
    readonly_fields = [
        "email",
        "password",
        "username",
        "is_active",
        "last_login",
        "date_joined",
    ]

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_staff=True)


admin.site.register(ApplicantUser, ApplicantUserAdmin)
admin.site.register(StaffUser, StaffUserAdmin)

admin.site.register(PasswordResetToken)