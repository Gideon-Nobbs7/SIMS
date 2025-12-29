import uuid
from datetime import timedelta

import pyotp
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

from .managers import UserManager


class User(AbstractUser):
    username = models.CharField(max_length=150, unique=False, null=True, blank=True)
    full_name = models.CharField(max_length=150, unique=False, null=True, blank=True)
    email = models.EmailField(unique=True)
    staff_id = models.CharField(max_length=150, unique=False, null=True, blank=True)
    country_code = models.CharField(max_length=10, null=True, blank=True)
    phone = models.CharField(max_length=150, null=True, blank=True)
    date_created = models.DateTimeField(auto_now_add=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    otp_secret_key = models.CharField(max_length=40, null=True, blank=True, default=pyotp.random_base32)
    is_email_verified = models.BooleanField(default=False, null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["phone"]),
        ]

    def __str__(self):
        return self.email
    
    def generate_otp(self):
        totp = pyotp.TOTP(self.otp_secret_key, interval=300)
        return totp.now()
    
    def verify_otp(self, provided_otp):
        totp = pyotp.TOTP(self.otp_secret_key, interval=300)
        return totp.verify(provided_otp)


class PasswordResetToken(models.Model):
    """Model for password reset tokens"""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=["token"]),
            models.Index(fields=["user", "used"]),
        ]

    def is_expired(self):
        """Check if token is expired"""
        return timezone.now() > self.expires_at
    
    def mark_used(self):
        """Mark token as used"""
        self.used = True
        self.save(update_fields=["used"])

    @classmethod
    def create_token(cls, user):
        """Creates a new password token for user"""
        expires_at = timezone.now() + timedelta(hours=1)
        return cls.objects.create(user=user, expires_at=expires_at)
