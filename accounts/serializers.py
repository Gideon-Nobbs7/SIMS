from django.contrib.auth.password_validation import validate_password
from djoser.serializers import UserCreateSerializer, UserSerializer
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from accounts.utils.email import send_email_otp
from enrollment.models import Student
from rbac.models import Role, UserRole
from tasks.email import send_email_otp_task

from .models import User


class CustomUserCreateSerializer(UserCreateSerializer):
    countryCode = serializers.CharField(source="country_code", max_length=10)
    username = serializers.CharField(required=False)
    fullName = serializers.CharField(source="full_name", required=False, allow_null=True, allow_blank=True)
    staffId = serializers.CharField(source="staff_id", required=False, allow_null=True, allow_blank=True)

    class Meta(UserCreateSerializer.Meta):
        model = User
        fields = ["id", "fullName", "staffId", "username", "email", "phone", "countryCode", "password"]
    
    def create(self, validated_data):
        password = validated_data.pop("password")
        staff_id = validated_data.get("staff_id")

        user = User(**validated_data)
        user.set_password(password)

        phone = validated_data.get("phone")
        if phone.startswith("0"):
            raise ValueError("Phone number should not start with 0")
        
        user.save()

        otp = user.generate_otp()
        send_email_otp_task.delay(user.id, otp)
        # send_email_otp(user, otp)
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password")

        for field, value in validated_data.items():
            setattr(instance, field, value)

        if password:
            instance.set_password(password)
        
        if instance.staff_id:
            instance.is_staff = True
        
        instance.save()
        return instance

class CustomUserSerializer(UserSerializer):
    countryCode = serializers.SerializerMethodField()
    fullName = serializers.CharField(source="full_name", read_only=True)
    staffID = serializers.CharField(source="staff_id", read_only=True)
    isStaff = serializers.BooleanField(source="is_staff", read_only=True)

    class Meta(UserSerializer.Meta):
        model = User
        fields = ["id", "username", "email", "fullName", "countryCode", "phone", "isStaff", "staffID"]
    
    def get_admissionID(self, obj):
        if hasattr(obj, "admission"):
            return obj.admission.id
        return None
    
    def get_countryCode(self, obj):
        if hasattr(obj, "country_code"):
            return obj.country_code
        return None
    
    def create(self, validated_data):
        user = User(**validated_data)
        user.save()
        return user
    
    
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "phone", "country_code", "password"]


class ApplicantRegisterSerializer(CustomUserCreateSerializer):
    staffID = serializers.CharField(source="staff_id", read_only=True)
    isStaff = serializers.BooleanField(source="is_staff", read_only=True)
    class Meta(CustomUserCreateSerializer.Meta):
        model = User
        fields = ["id", "fullName", "username", "email", "countryCode", "phone", "password", "staffID", "isStaff"] 
        read_only_fields = ["id"]

    def create(self, validated_data):
        user =  super().create(validated_data)

        # Assign admin role to signed up user

        applicant_role = Role.objects.get(name="Applicant")
        UserRole.objects.get_or_create(user=user, role=applicant_role)

        return user


class AdminRegisterSerializer(CustomUserCreateSerializer):
    occupation = None
    relationship = None
    class Meta(CustomUserCreateSerializer.Meta):
        model = User
        fields = ["id", "username", "fullName", "email", "staffId", 
                "countryCode", "phone", "password"
        ] 
        read_only_fields = ["id"]

    def create(self, validated_data):
        user =  super().create(validated_data)

        if not validated_data.get("staff_id"):  
            raise serializers.ValidationError("Staff ID must be set")
        user.is_staff = True
        user.save()

        # Assign admin role to signed up user
        # admin_role = Role.objects.get(name="Admin")
        # UserRole.objects.get_or_create(user=user, role=admin_role)

        return user

    # def validate(self, attrs):
    #     if self.instance is not None:
    #         attrs.pop("password", None)
    #         return attrs
    #     return super().validate(attrs)

class AdminListSerializer(serializers.ModelSerializer):
    userID = serializers.IntegerField(source="id", read_only=True)
    fullName = serializers.CharField(source="full_name", required=False, allow_null=True, allow_blank=True)
    staffId = serializers.CharField(source="staff_id", required=False, allow_null=True, allow_blank=True)
    countryCode = serializers.CharField(source="country_code", required=False, allow_null=True, allow_blank=True)
    class Meta:
        model = User
        fields = ['userID', 'username', 'fullName', 'email', 'staffId', 'phone', 'countryCode']


class LoginStudentSerializer(serializers.Serializer):
    studentID = serializers.IntegerField(source="id", required=False)
    firstName = serializers.CharField(source="first_name", max_length=200)
    middleName = serializers.CharField(
        source="middle_name", max_length=200, required=False, allow_null=True, allow_blank=True
    )
    lastName = serializers.CharField(source="last_name", max_length=200)
    className = serializers.SerializerMethodField()

    class Meta:
        model = Student

    def get_className(self, obj):
        return obj.class_applied.name if obj.class_applied is not None else None
    

def generate_user_data_payload(user):
    """
    Generates the detailed user and admissions data structure used during login
    """
    user_data = CustomUserSerializer(user).data

    admissions_data = []

    user_admissions = user.admissions.select_related("student", "student__class_applied")
    
    for user_adm in user_admissions:
        student = getattr(user_adm, "student", None)
        
        admissions_data.append({
            "admissionID": user_adm.id,
            "admissionCode": user_adm.application_code,
            "status": user_adm.status,
            "locked": user_adm.locked,
            "academicYear": user_adm.acadyr,
            "hasPaid": user_adm.has_paid,
            "paymentDate": user_adm.payment_date,
            "dateSubmitted": user_adm.updated_at.strftime("%Y-%m-%d"),
            "studentData": LoginStudentSerializer(student).data if student else None
        })
    
    payload = {
        "user": user_data,
        "admissions": admissions_data
    }
    return payload


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        try:
            data = super().validate(attrs)
            user = self.user
            # print(user)
            user_payload = generate_user_data_payload(user)
            data.update(user_payload)
            return data
        except AuthenticationFailed:
            raise AuthenticationFailed(
                detail="Invalid credentials"
            )


class VerifyOTPSerializer(serializers.Serializer):
    otp = serializers.CharField()


class PasswordResetRequestSerializer(serializers.Serializer):
    """Serializer for password reset request"""
    email = serializers.EmailField()

    def validate_email(self, value):
        if not User.objects.filter(email=value).exists():
            pass # to prevent password enumeration
        return value
    

class ConfirmPasswordResetSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = serializers.CharField(validators=[validate_password])
    password_confirm = serializers.CharField()

    def validate(self, attrs):
        """Validate passwords match"""
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError("Passwords do not match")
        attrs.pop("password_confirm")
        return attrs
   