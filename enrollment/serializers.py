from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from bootstrap.models import Relationship, SchoolClass, Stream

from .models import *


class AdmissionSerializer(serializers.Serializer):
    admissionID = serializers.PrimaryKeyRelatedField(source="id", read_only=True)
    applicationCode = serializers.CharField(source="application_code", read_only=True)
    status = serializers.ChoiceField(choices=ADMISSION_STATUS.choices, default=ADMISSION_STATUS.DRAFT)
    locked = serializers.ChoiceField(choices=LOCKED_STATUS, default=0)
    acadyr = serializers.ChoiceField(choices=ACADEMIC_YEAR_CHOICES, default="2025/2026")
    hasPaid = serializers.ChoiceField(source="has_paid", choices=HAS_PAID, default=0, read_only=True)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True, read_only=True)
    AdmPaymentRef = serializers.CharField(source="adm_payment_ref", max_length=200, allow_null=True, read_only=True)
    PaymentDate = serializers.DateField(source="payment_date", read_only=True)
    paymentDetails = serializers.SerializerMethodField()

    class Meta:
        model = Admission
        fields = [
            "admissionID", "applicationCode", "status", "locked", "acadyr",
            "hasPaid", "amount", "AdmPaymentRef", "PaymentDate", "paymentDetails"
        ]
        read_only_fields = ["admissionID", "applicationCode", "status", "locked", "hasPaid", "amount", "AdmPaymentRef", "PaymentDate"]

    def get_paymentDetails(self, obj):
        """Get detailed payment information from Payment model"""
        if not obj.adm_payment_ref:
            return None

        try:
            # Import here to avoid circular dependency
            from finance.models import Payment

            payment = Payment.objects.get(payment_reference=obj.adm_payment_ref)
            return {
                "paymentReference": payment.payment_reference,
                "amount": str(payment.amount),
                "status": payment.status,
                "paymentMethod": payment.payment_method,
                "paymentChannel": payment.payment_channel,
                "paymentDate": payment.payment_date.isoformat(),
                "validationStatus": payment.validation_status,
            }
        except:
            # If Payment record not found, return basic info
            return None


class AcademicYearSerializer(serializers.ModelSerializer):

    class Meta:
        model = AcademicYear
        fields = ["id", "acadyr", "archive", "is_current"]
        read_only_fields = ["id"]


class TermSerializer(serializers.ModelSerializer):

    class Meta:
        model = Term
        fields = ["id", "name"]
        read_only_fields = ["id"]


class SettingSerializer(serializers.ModelSerializer):

    class Meta:
        model = Setting
        fields = ["id", "property", "value", "is_public", "description"]
        read_only_fields = ["id", "admission_id"]


class ParentGuardianSerializer(serializers.ModelSerializer):
    parentName = serializers.CharField(source="full_name", max_length=200)
    admissionID = serializers.PrimaryKeyRelatedField(source="admission_id", read_only=True)
    email = serializers.EmailField()
    parentNationalIDNum = serializers.CharField(source="national_id", max_length=50)
    relationshipId = serializers.PrimaryKeyRelatedField(
        source="relationship", queryset=Relationship.objects.all()
    )
    relationshipName = serializers.SerializerMethodField()
    countryCodePri = serializers.CharField(source="country_code_pri", max_length=10)
    phonePrimary = serializers.CharField(source="phone_primary", max_length=20)
    countryCodeAlt = serializers.CharField(source="country_code_alt", max_length=10, required=False, allow_null=True)
    phoneAlt = serializers.CharField(source="phone_alt", max_length=20, required=False, allow_null=True)
    address = serializers.CharField(max_length=50)
    occupation = serializers.CharField(max_length=150, required=False, allow_null=True)
     
    class Meta:
        model = ParentGuardian
        fields = [
            "id", "admissionID", "parentName", "email", "parentNationalIDNum", "relationshipId", "relationshipName",
            "countryCodePri", "phonePrimary", "countryCodeAlt", "phoneAlt", "address", "occupation"
        ]
        read_only_fields = ["id", "admissionID"]

    def get_relationshipName(self, obj):
        return obj.relationship.name


class EmergencyContactSerializer(serializers.ModelSerializer):
    admissionID = serializers.PrimaryKeyRelatedField(source="admission_id", read_only=True) 
    emgName = serializers.CharField(source="name", max_length=200)
    emgRelId = serializers.PrimaryKeyRelatedField(
        source="relationship", queryset=Relationship.objects.all()
    )
    emgRelName = serializers.SerializerMethodField()
    countryCodeEmg = serializers.CharField(source="country_code", max_length=10)
    emgPhone = serializers.CharField(source="phone", max_length=20)
    
    
    class Meta:
        model = EmergencyContact
        fields = ["id", "emgName", "emgRelId", "emgRelName", "countryCodeEmg", "emgPhone", "admissionID"]
        read_only_fields = ["id", "admissionID"]

    def get_emgRelName(self, obj):
        return obj.relationship.name


class StudentSerializer(serializers.ModelSerializer):
    firstName = serializers.CharField(source="first_name", max_length=200)
    middleName = serializers.CharField(
        source="middle_name", max_length=200, required=False, allow_null=True, allow_blank=True
    )
    lastName = serializers.CharField(source="last_name", max_length=200)
    dob = serializers.DateField()
    gender = serializers.CharField(max_length=20)
    previousSchool = serializers.CharField(
        source='previous_school', 
        max_length=150, 
        required=False, 
        allow_null=True,
        allow_blank=True,
        trim_whitespace=True
    )
    classApplied = serializers.PrimaryKeyRelatedField(source='class_applied', queryset=SchoolClass.objects.all())
    className = serializers.SerializerMethodField()
    streamID = serializers.PrimaryKeyRelatedField(source='stream', queryset=Stream.objects.all())
    streamName = serializers.CharField(source='stream.name', read_only=True)
    dayBoarding = serializers.ChoiceField(source="day_boarding", choices=DAY_BOARDING.choices, default=DAY_BOARDING.DAY)
    admissionID = serializers.PrimaryKeyRelatedField(source="admission_id", read_only=True)
    admission_status = serializers.SerializerMethodField()
    application_code = serializers.SerializerMethodField()
    spcCode = serializers.CharField(source="spc", read_only=True)
    acadyr = serializers.ChoiceField(
        source="current_acadyr", 
        choices=ACADEMIC_YEAR_CHOICES,
        read_only=True
    )
    currentTerm = serializers.CharField(source="current_term.name", read_only=True)

    class Meta:
        model = Student
        fields = [
            "id", "firstName", "middleName", "lastName", "dob", "gender", "nationality",
            "previousSchool", "classApplied", "className", "dayBoarding", "admissionID",
            "streamID", "streamName", "admission_status", "application_code", "spcCode", "currentTerm", "acadyr"
        ]
        read_only_fields = ["id", "admissionID", "firstName", "middleName", "lastName",
                             "admission_status", "application_code", "spcCode", "currentTerm",
                             "acadyr"
                            ]
    
    def validate_previousSchool(self, value):
        return value or None
    
    def create(self, validated_data):
        # validated_data["spc"] = Student.generate_spc()
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        return super().update(instance, validated_data)

    def get_admission_status(self, obj):
        return obj.admission_id.status
    
    def get_application_code(self, obj):
        return obj.admission_id.application_code
    
    def get_className(self, obj):
        return obj.class_applied.name if obj.class_applied else None
    

class StudentAdmissionSerializer(serializers.ModelSerializer):
    admissionID = serializers.PrimaryKeyRelatedField(source="id", read_only=True)
    student = StudentSerializer()
    dateSubmitted = serializers.SerializerMethodField()

    class Meta:
        model = Admission
        fields = ["admissionID", "status", "locked", "student", "dateSubmitted"]
    
    def get_dateSubmitted(self, obj):
        return obj.updated_at.strftime("%Y-%m-%d")

    
class UploadFileSerializer(serializers.ModelSerializer):
    admissionID = serializers.PrimaryKeyRelatedField(source="admission_id", read_only=True)
    fileType = serializers.ChoiceField(source="type", choices=UPLOAD_TYPE.choices)
    fileName = serializers.CharField(source="original_name", max_length=255, read_only=True)
    file = serializers.FileField(source="file_path", validators=[validate_file_extension, validate_file_size])

    class Meta:
        model = Upload
        fields = ["id", "admissionID", "fileType", "fileName", "file", "uploaded_at"]
        read_only_fields = ["admissionID", "uploaded_at"]
    
    def create(self, validated_data):
        file_obj = validated_data.get("file_path")
        if file_obj and not validated_data.get("original_name"):
            validated_data["original_name"] = file_obj.name
        return super().create(validated_data)


class MultipleFileUploadSerializer(serializers.Serializer):
    files = serializers.ListField(
        child=serializers.FileField(validators=[validate_file_extension, validate_file_size]),
        min_length=1,
        max_length=3,
        help_text="Admission files to upload"
    )
    fileType = serializers.ListField(
        child=serializers.ChoiceField(choices=UPLOAD_TYPE.choices),
        min_length=1,
        help_text="Admission file type"
    )

    def validate(self, data):
        files = data.get("files", [])
        file_types = data.get("fileType", [])

        if len(files) != len(file_types):
            raise serializers.ValidationError("Files and File types do not match")
        return data
    
    def save(self, admission_id):
        files = self.validated_data.get("files")
        file_types = self.validated_data.get("fileType")

        uploaded_files = []
        for file_type, file_obj in zip(file_types, files):
            upload = Upload.objects.create(
                admission_id=admission_id,
                type=file_type,
                file_path=file_obj,
                original_name=file_obj.name
            )
            uploaded_files.append(upload)
        return uploaded_files
    

class InterviewScoreSerializer(serializers.ModelSerializer):
    admissionID = serializers.PrimaryKeyRelatedField(
        source="admission_id",
        queryset=Admission.objects.all(), required=True
    )
    subject = serializers.CharField(max_length=150, required=False)
    score = serializers.FloatField()

    class Meta:
        model = InterviewScore
        fields = ["admissionID", "subject", "score"]
        read_only_fields = ["id", "admissionID"]


class InterviewScoreDeleteSerializer(serializers.Serializer):
    subject = serializers.CharField(required=False, allow_null=True)


class UpdateStatusSerializer(serializers.Serializer):
    admissionID = serializers.PrimaryKeyRelatedField(
        source="admission_id",
        queryset=Admission.objects.all(), required=True
    )
    status = serializers.ChoiceField(choices=ADMISSION_STATUS.choices)
    deleteInterview = serializers.BooleanField(default=False, required=False)

    class Meta:
        fields = ["admissionID", "status", "deleteInterview"]


class AdmissionPackageSerializer(serializers.Serializer):
    admission = serializers.JSONField()
    guardian = serializers.JSONField()
    emergency = serializers.JSONField()
    student = serializers.JSONField()
    files = serializers.ListField(
        child=serializers.FileField(validators=[validate_file_extension]),
        min_length=1,
        max_length=3,
        help_text="A list of files to upload"
    )
    fileType = serializers.ListField(
        child=serializers.ChoiceField(choices=UPLOAD_TYPE.choices),
        min_length=1,
        help_text="File Type"
    )

    def validate(self, data):
        files = data.get("files", [])
        file_types = data.get("fileType", [])

        if files and file_types:
            if len(files) != len(file_types):
                raise serializers.ValidationError({"error": "Number of files and types must match"})
        elif files or file_types:
            raise serializers.ValidationError({
                "error": "Both files and fileTypes must be provided together"
            })
        
        # serialize the data using their serializers
        admission_serializer = AdmissionSerializer(data=data.get("admission", {}))
        if not admission_serializer.is_valid(raise_exception=True):
            raise serializers.ValidationError({"admission": admission_serializer.errors})
        
        guardian_serializer = ParentGuardianSerializer(data=data.get("guardian", {}))
        if not guardian_serializer.is_valid(raise_exception=True):
            raise serializers.ValidationError({"guuardian": guardian_serializer.errors})
        
        emergency_serializer = EmergencyContactSerializer(data=data.get("emergency", {}))
        if not emergency_serializer.is_valid(raise_exception=True):
            raise serializers.ValidationError({"emergency": emergency_serializer.errors})
        
        student_serializer = StudentSerializer(data=data.get("student", {}))
        if not student_serializer.is_valid(raise_exception=True):
            raise serializers.ValidationError({"student": student_serializer.errors})
        
        data["admission"] = admission_serializer
        data["guardian"] = guardian_serializer
        data["emergency"] = emergency_serializer
        data["student"] = student_serializer

        return data

    def create(self, validated_data):
        admission_serializer = validated_data.pop("admission")
        guardian_serializer = validated_data.pop("guardian")
        emergency_serializer = validated_data.pop("emergency")
        student_serializer = validated_data.pop("student")
        files = validated_data.pop("files", [])
        file_types = validated_data.pop("fileType", [])
        # upload_data = validated_data.pop("upload")
        
        user = self.context["request"].user
        
        # convert serializer object to validated_data to pop
        admission_data = admission_serializer.validated_data
        guardian_data = guardian_serializer.validated_data
        emergency_data = emergency_serializer.validated_data
        student_data = student_serializer.validated_data

        # first_name = student_data.pop("firstName", None)
        # middle_name = student_data.pop("middleName", None)
        # last_name = student_data.pop("lastName", None)
        
        # # Handle full name for student
        # if first_name and last_name:
        #     name_parts = [first_name, middle_name, last_name] if middle_name else [first_name, last_name]
        #     student_data["full_name"] = " ".join(name_parts).strip()
        
        with transaction.atomic():
            admission = Admission.objects.create(user=user, **admission_data)
            
            guardian = ParentGuardian.objects.create(admission_id=admission, **guardian_data)
            emergency = EmergencyContact.objects.create(admission_id=admission, **emergency_data)
            student = Student.objects.create(admission_id=admission, **student_data)

            # files = upload_data.get("files")
            # file_types = upload_data.get("fileType")

            uploaded_files = []
            if files and file_types:
                for file_type, file_obj in zip(file_types, files):
                    upload = Upload.objects.create(
                        admission_id=admission,
                        type=file_type,
                        file_path=file_obj,
                        original_name=file_obj.name
                    )
                    uploaded_files.append(upload)
        
        return {
            "admission": admission,
            "guardian": guardian,
            "emergency": emergency,
            "student": student,
            "uploads": uploaded_files
        }
    

    def update(self, instance, validated_data):
        validated_data.pop('admissionID', None)
        admission_data = validated_data.pop("admission", {})
        guardian_data = validated_data.pop("guardian", {})
        emergency_data = validated_data.pop("emergency", {})
        student_data = validated_data.pop("student", {})
        files = validated_data.pop("files", [])
        file_types = validated_data.pop("fileType", [])
        
        # Handle full name for student
        # first_name = student_data.pop("firstName", None)
        # middle_name = student_data.pop("middleName", None)
        # last_name = student_data.pop("lastName", None)
        
        # if first_name and last_name:
        #     name_parts = [first_name, middle_name, last_name] if middle_name else [first_name, last_name]
        #     student_data["full_name"] = " ".join(name_parts).strip()
        
        with transaction.atomic():
            # Update admission and related fields
            admission = instance['admission']
            for attr, value in admission_data.items():
                setattr(admission, attr, value)
            admission.save()
            
            guardian, _ = ParentGuardian.objects.update_or_create(
                admission_id=admission,
                defaults=guardian_data
            )
        
            emergency, _ = EmergencyContact.objects.update_or_create(
                admission_id=admission,
                defaults=emergency_data
            )
            
            student, _ = Student.objects.update_or_create(
                admission_id=admission,
                defaults=student_data
            )

            uploaded_files = list(Upload.objects.get(admission_id=admission))

            if files and file_types:
                for file_type, file_obj in zip(file_types, files):
                    upload = Upload.objects.create(
                        admission_id=admission,
                        type=file_type,
                        file_path=file_obj,
                        original_name=file_obj.name
                    )
                    uploaded_files.append(upload)
        return {
            "admission": admission,
            "guardian": guardian,
            "emergency": emergency,
            "student": student,
            "uploads": uploaded_files
        }
    
    def to_representation(self, instance):
        if isinstance(instance, dict):
            return {
                "admissionID": instance['admission'].id,
                "admission": AdmissionSerializer(instance['admission']).data,
                "guardian": ParentGuardianSerializer(instance['guardian']).data if instance.get("guardian") else None,
                "emergency": EmergencyContactSerializer(instance['emergency']).data if instance.get("emergency") else None,
                "student": StudentSerializer(instance['student']).data if instance.get("student") else None,
                "uploads": UploadFileSerializer(instance.get('uploads', []), many=True).data
            }
        return super().to_representation(instance)



class RemarkSerializer(serializers.ModelSerializer):
    admissionID = serializers.PrimaryKeyRelatedField(
        source="admission_id", queryset=Admission.objects.all())
    adminID = serializers.PrimaryKeyRelatedField(
        source="admin_id", queryset=User.objects.all()
    )

    class Meta:
        model = Remark
        fields = [
            "id", 
            "admissionID", 
            "adminID", 
            "status_from", 
            "status_to",
            "remarks",
            "created_at"
        ]


class AccomodationSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    remainingSpace = serializers.SerializerMethodField()
    class Meta:
        model = Accomodation
        fields = ["id", "name", "capacity", "remainingSpace"]
    
    def create(self, validated_data):
        id = validated_data.pop("id", None)
        obj, _ = Accomodation.objects.update_or_create(
            id=id,
            defaults=validated_data
        )
        return obj
    
    def get_remainingSpace(self, obj):
        student_accomodation = StudentAccomodation.objects.filter(
            accomodation__name=obj.name
        ).count()
        return obj.capacity - student_accomodation


class StudentAccomodationSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    admissionID = serializers.IntegerField(
        source="student.admission_id.id", read_only=True
    )
    studentID = serializers.PrimaryKeyRelatedField(
        source="student", queryset=Student.objects.all()
        )
    studentName = serializers.SerializerMethodField()
    className = serializers.CharField(
        source="student.class_applied.name",
        read_only=True
    )
    accomodationID = serializers.PrimaryKeyRelatedField(
        source="accomodation", queryset=Accomodation.objects.all())
    accomodationName = serializers.CharField(
        source="accomodation.name",
        read_only=True
    )

    class Meta:
        model = StudentAccomodation
        fields = [
            "id", "studentID", "studentName", "className", 
            "accomodationID", "accomodationName", "admissionID"
        ]
    
    def get_studentName(self, obj):
        return obj.student.get_full_name()
    
    def create(self, validated_data):
        id = validated_data.pop("id", None)
        student = validated_data["student"]
        if student.day_boarding != DAY_BOARDING.BOARDING:
            raise serializers.ValidationError({
                "error": "Cannot accomodate non-boarding student"
            })
        
        if student.class_applied.name not in ["Primary Six (P.6)", "Primary Seven (P.7)"]:
            raise serializers.ValidationError({
                "error": "Cannot accomodate student below Primary 6 and 7"
            })
        
        obj, _ = StudentAccomodation.objects.update_or_create(
            id=id,
            defaults=validated_data
        )
        return obj