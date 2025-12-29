from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenVerifyView

from .views import (AdminRegisterViewSet, ApplicantRegisterViewSet,
                    CustomTokenVerifyView, DriverListView, LoginViewSet,
                    LogoutView, PasswordResetConfirmView,
                    PasswordResetRequestView, RefreshViewSet, ResendOTPView,
                    StaffListView, VerifyOTPView)

router = DefaultRouter(trailing_slash=False)
router.register(r"admin/signup", AdminRegisterViewSet, basename="admin_signup")
router.register(r"signup", ApplicantRegisterViewSet, basename="signup")


urlpatterns = [
    path("", include(router.urls)),
    path("list/staff", StaffListView.as_view(), name="staff_list"),
    path("list/drivers", DriverListView.as_view(), name="driver_list"),
    path("login", LoginViewSet.as_view(), name="login"),
    path("logout", LogoutView.as_view(), name="logout"),
    path("refresh_token", RefreshViewSet.as_view(), name="refresh_token"),
    path("token/verify", CustomTokenVerifyView.as_view(), name="token_verify"),
    path("otp/resend/<int:user_id>", ResendOTPView.as_view(), name="resend_otp"),
    path("password/reset", PasswordResetRequestView.as_view(), name="password_reset_request"),
    path("password/reset/confirm", PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("otp/verify/<int:user_id>", VerifyOTPView.as_view(), name="verify_otp"),
]