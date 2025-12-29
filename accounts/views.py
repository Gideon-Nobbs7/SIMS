import pyotp
from djoser.views import UserViewSet
from drf_yasg.utils import swagger_auto_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import (TokenObtainPairView,
                                            TokenRefreshView, TokenVerifyView)

from accounts.utils.email import send_email_otp
from enrollment.models import Setting
from rbac.models import UserRole
from tasks.email import \
    send_password_reset_email_task  # send_email_otp, send_email_otp_task

from .models import PasswordResetToken, User
from .serializers import *


class ApplicantRegisterViewSet(UserViewSet):
    """"Sign up endpoint for applicants"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    serializer_class = ApplicantRegisterSerializer

    def get_serializer_class(self):
        return ApplicantRegisterSerializer
    

class AdminRegisterViewSet(UserViewSet):
    """"Sign up endpoint for admins"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    serializer_class = AdminRegisterSerializer

    def get_serializer_class(self):
        return AdminRegisterSerializer
    
    def get_queryset(self):
        return User.objects.filter(is_staff=True).all()
    
    # def create(self, request, *args, **kwargs):
    #     email = request.data.get("email")

    #     try:
    #         instance = User.objects.get(email=email, is_staff=True)
    #         serializer = self.get_serializer(instance, request.data, partial=True)
    #     except User.DoesNotExist:
    #         serializer = self.get_serializer(data=request.data)
        
    #     serializer.is_valid(raise_exception=True)
    #     user = serializer.save()

    #     user.is_staff = True
    #     user.save()

    #     return Response(AdminListSerializer(user).data, status=status.HTTP_200_OK)


class StaffListView(APIView):

    def get(self, request):
        admin_users = User.objects.filter(is_staff=True).all()
        serializer = AdminListSerializer(admin_users, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

class DriverListView(APIView):

    def get(self, request):
        driver_role_name = Setting.objects.get(
            property="driverRoleName"
        ).value

        drivers = UserRole.objects.select_related("user").filter(
            role__name=driver_role_name
        ) 

        driver_list = []
        for data in drivers:
            user = data.user
            driver_list.append(user)
        
        serializer = AdminListSerializer(driver_list, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
        


class LoginViewSet(TokenObtainPairView):
    """
    User login endpoint.

    Authenticate user with email and password.
    Returns JWT access and refresh tokens upon successful authentication.
    """

    permission_classes = [permissions.AllowAny]
    pass 


class RefreshViewSet(TokenRefreshView):
    """
    Refresh token endpoint
    
    Creates a new access token from a refresh token
    """
    permission_classes = [permissions.AllowAny]
    pass 


class LogoutView(APIView):
    """View for user logout."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get("refresh")
            if not refresh_token:
                return Response(
                    {"detail": "Refresh token is required"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response(
                {"detail": "Successfully logges out"},
                status=status.HTTP_205_RESET_CONTENT
            )
        except TokenError as e:
            return Response(
                {"detail": "Invalid or expired token"},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        

class PasswordResetRequestView(APIView):
    """
    Password reset request endpoint

    Send password reset email to user. Currently adds tokens to api response 
    """
    permission_classes = [permissions.AllowAny]

    @swagger_auto_schema(
        operation_description="Password Reset Docs: Send password reset to email. " \
        "Currently adds tokens to api response",
        responses={
            200: "Success",
            400: "Bad Request",
        },
        request_body=PasswordResetRequestSerializer
    )
    def post(self, request):
        """Send password reset email"""
        serializer = PasswordResetRequestSerializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            try:
                email = serializer.validated_data["email"]
                user = User.objects.get(email=email)
                token = PasswordResetToken.create_token(user=user)

                # send email in prod together with token
                try:
                    # Celery task to send the email
                    send_password_reset_email_task.delay(user.pk, token.token)
                except Exception as e:
                    return Response(
                        {"error": f"Failed to send password reset email. Try again at {str(e)}"},
                        status=status.HTTP_400_BAD_REQUEST)
                
            except User.DoesNotExist:
                pass
            return Response(
                {"detail": "If an account with this email exists, a reset link has been sent"},
                status=status.HTTP_200_OK
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PasswordResetConfirmView(APIView):
    """
    Password reset confirmation endpoint

    Reset password using token from email 
    """

    @swagger_auto_schema(
        operation_description="Password Reset Confirmation: Reset password using" \
        "token from email. You can get token from the response from " \
        "PasswordResetRequest endpoint",
        responses={
            200: "Success",
            400: "Bad Request",
        },
        request_body=ConfirmPasswordResetSerializer
    )
    def post(self, request):
        """Reset password with token"""
        serializer = ConfirmPasswordResetSerializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            token_value = serializer.validated_data["token"]
            new_password = serializer.validated_data["password"]
            try:
                token = PasswordResetToken.objects.get(
                    token=token_value,
                    used=False
                )

                if token.is_expired():
                    return Response(
                        {"detail": "Token is expired"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Update password
                user = token.user
                user.set_password(new_password)
                user.save()

                # Mark token as used
                token.mark_used()

                return Response(
                    {"detail": "Password has been reset successfully"},
                    status=status.HTTP_200_OK
                )
            except PasswordResetToken.DoesNotExist:
                return Response(
                    {"detail": "Invalid token"},
                    status=status.HTTP_400_BAD_REQUEST
                )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class VerifyOTPView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @swagger_auto_schema(
        operation_description="OTP Verrfication",
        responses={
            200: "Success",
            400: "Bad Request",
        },
        request_body=VerifyOTPSerializer
    )
    def post(self, request, user_id):
        user = User.objects.get(id=user_id)
        serializer = VerifyOTPSerializer(data=request.data)
        if serializer.is_valid():
            otp = serializer.validated_data["otp"]

            if user.verify_otp(otp):
                user.is_email_verified = True
                user.save()

                refresh = RefreshToken.for_user(user)
                user_data_payload = generate_user_data_payload(user)

                response_data = {
                    "message": "OTP verified successfully",
                    "refresh": str(refresh),
                    "access": str(refresh.access_token)
                }
                response_data.update(user_data_payload)

                return Response(response_data, status=status.HTTP_200_OK)
            
            else:
                return Response({
                    "error": "Invalid or expired OTP."
                }, status=status.HTTP_400_BAD_REQUEST)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

class ResendOTPView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    
    def post(self, request, user_id):
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            pass # prevent user_id enumeration

        user.otp_secret_key = pyotp.random_base32()
        user.save()

        new_otp = user.generate_otp()
        send_email_otp(user, new_otp)
        return Response(
            {"message": "A new OTP has been sent to your email."}, 
            status=status.HTTP_200_OK
        )
    
class CustomTokenVerifyView(TokenVerifyView):
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
            return Response({"is_valid": True}, status=status.HTTP_200_OK)
        except TokenError as e:
            return Response(
                {"is_valid": False, "detail": str(e)}, 
                status=status.HTTP_401_UNAUTHORIZED
            )