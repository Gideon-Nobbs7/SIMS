import os
from datetime import datetime

from django.core.exceptions import ValidationError
from django.db import models

from accounts.models import User

from .utils.app_code import generate_application_code
from .utils.mixins import UniqueIDModelMixin

VALID_FILE_EXTENSIONS = [
    ".pdf", ".doc", ".docx", ".txt", ".rtf", ".xls", ".xlsx", ".csv", ".heic", ".jpg", ".jpeg", ".png", ".ods",
    ".zip", ".mp4", ".mp3", ".mov"
]

MAX_FILE_SIZE = 50 * 1024 * 1024

def validate_file_extension(value):
    ext = os.path.splitext(value.name)[1].lower()
    if not ext in VALID_FILE_EXTENSIONS:
        raise ValidationError(f"Unsupported file type: {ext}")
    
def validate_file_size(value):
    if value.size > MAX_FILE_SIZE:
        raise ValidationError(f"File size exceeds maximum allowed size of {MAX_FILE_SIZE / (1024 * 1024)} MB")


ACADEMIC_YEAR_CHOICES = [
    ('2025/2026', '2025/2026'),
    ('2026/2027', '2026/2027'),
    ('2027/2028', '2027/2028'),
    ('2028/2029', '2028/2029'),
    ('2029/2030', '2029/2030'),
    ('2030/2031', '2030/2031'),
    ('2031/2032', '2031/2032'),
    ('2032/2033', '2032/2033'),
    ('2033/2034', '2033/2034'),
    ('2034/2035', '2034/2035'),
]

PUBLIC_CHOICES = [
    (0, 'Private'),
    (1, 'Public'),
]

ARCHIVE_CHOICES = [
    (0, 'No'),
    (1, 'Yes'),
]

HAS_PAID = [
    (0, 'No'),
    (1, 'Yes'),
]

IS_DEFAULT = [
    (0, 'No'),
    (1, 'Yes'),
]

IS_CURRENT = [
    (0, 'No'),
    (1, 'Yes'),
]

LOCKED_STATUS = [
    (0, 'No'),
    (1, 'Yes'),
]

class ADMISSION_STATUS(models.TextChoices):
    DRAFT = "DRAFT", "DRAFT"
    SUBMITTED = "SUBMITTED", "SUBMITTED"
    REJECTED = "REJECTED", "REJECTED"
    ADMITTED = "ADMITTED", "ADMITTED"
    APPROVED = "APPROVED", "APPROVED"
    WAITING_LIST = "WAITING LIST", "WAITING LIST"
    VERIFIED = "VERIFIED", "VERIFIED"
    INTERVIEW = "INTERVIEW", "INTERVIEW"
    # verified to admit....verified


class DAY_BOARDING(models.TextChoices):
    DAY = "Day", "Day"
    BOARDING = "Boarding", "Boarding"


class UPLOAD_TYPE(models.TextChoices):
    BIRTH_CERTIFICATE = "birthCert", "Birth Certificate"
    TRANSFER_LETTER = "transferLetter", "Transfer Letter"
    PASSPORT_PHOTO = "passportPhoto", "Passport Photo"
    PARENT_ID = "parentIDCard", "Parent ID"


class AcademicYear(models.Model):
    acadyr = models.CharField(max_length=20, choices=ACADEMIC_YEAR_CHOICES, default='2025/2026')
    archive = models.IntegerField(choices=ARCHIVE_CHOICES, default=0)
    is_current = models.IntegerField(choices=IS_CURRENT, default=0)

    class Meta:
        indexes = [
            models.Index(fields=["acadyr"]),
        ]

    def __str__(self):
        return f"{self.id} - {self.acadyr}"
    

class Admission(UniqueIDModelMixin):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="admissions")
    application_code = models.CharField(max_length=30, default=generate_application_code, editable=False)
    status = models.CharField(max_length=30, choices=ADMISSION_STATUS.choices, default=ADMISSION_STATUS.DRAFT)
    locked = models.IntegerField(choices=LOCKED_STATUS, default=0)
    acadyr = models.CharField(max_length=20, choices=ACADEMIC_YEAR_CHOICES, default="2025/2026")
    has_paid = models.IntegerField(choices=HAS_PAID, default=0)
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    adm_payment_ref = models.CharField(max_length=200, null=True, blank=True)
    payment_date = models.DateField(default="2025-03-21")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["id"]),
            models.Index(fields=["status", "locked"])
        ]
 
    def __str__(self):
        return f"Admission: -> {self.application_code} - {self.id} - {self.user.email}"
    

class Accomodation(models.Model):
    id = models.BigAutoField(primary_key=True, unique=True)
    name = models.CharField(max_length=200, blank=False, null=False)
    capacity = models.IntegerField(null=True, blank=True)
    
    # waiting_for_boarding_confirmtion = models.BooleanField()

    class Meta:
        indexes = [
            models.Index(fields=["id", "name"]),
            models.Index(fields=["capacity"]),
        ]

    def __str__(self):
        return f"{self.name} - {self.capacity}"    

class InterviewScore(UniqueIDModelMixin):
    admission_id = models.ForeignKey(Admission, on_delete=models.SET_NULL, null=True, related_name="interview")
    subject = models.CharField(max_length=150, null=True, blank=True)
    score = models.FloatField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["admission_id"]),
            models.Index(fields=["subject", "score"])
        ]

    def __str__(self):
        return f"{self.subject} - {self.score}"


class Term(models.Model):
    id = models.AutoField(unique=True, primary_key=True)
    name = models.CharField(max_length=25)

    def __str__(self):
        return self.name
    

class Student(UniqueIDModelMixin):
    admission_id = models.OneToOneField(Admission, on_delete=models.CASCADE, unique=True, related_name="student")
    first_name = models.CharField(max_length=200)
    middle_name = models.CharField(max_length=200, null=True, blank=True)
    last_name = models.CharField(max_length=200)
    dob = models.DateField()
    gender = models.CharField(max_length=20)
    nationality = models.CharField(max_length=50, blank=True, null=True)
    previous_school = models.CharField(max_length=150, null=True, blank=True)
    class_applied = models.ForeignKey("bootstrap.SchoolClass", on_delete=models.SET_NULL, null=True, blank=True)
    stream = models.ForeignKey("bootstrap.Stream", on_delete=models.SET_NULL, null=True, blank=True)
    day_boarding = models.CharField(choices=DAY_BOARDING.choices, default=DAY_BOARDING.DAY)
    spc = models.CharField(max_length=20, unique=True, null=True, blank=True)
    start_acadyr = models.CharField(
        max_length=20, 
        choices=ACADEMIC_YEAR_CHOICES, 
        default="2025/2026", 
        null=True,
        blank=True
    )
    current_acadyr = models.CharField(
        max_length=20, 
        choices=ACADEMIC_YEAR_CHOICES, 
        default="2025/2026", 
        null=True,
        blank=True
    )
    start_term = models.ForeignKey(Term, on_delete=models.SET_NULL, null=True, blank=True, related_name="start_term")
    current_term = models.ForeignKey(Term, on_delete=models.SET_NULL, null=True, blank=True, related_name="current_term")

    # SchoolPay integration fields
    schoolpay_registered = models.BooleanField(default=False)
    schoolpay_registered_at = models.DateTimeField(null=True, blank=True)
    schoolpay_registration_error = models.TextField(null=True, blank=True)
    schoolpay_external_code = models.CharField(max_length=100, null=True, blank=True, help_text="Application code used for SchoolPay registration")

    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)


    class Meta:
        indexes = [
            models.Index(fields=["admission_id"]),
            models.Index(fields=["spc"]),
            models.Index(fields=["current_acadyr"])
        ]

    def get_full_name(self):
        name_parts = [self.first_name, self.middle_name, self.last_name] if self.middle_name else [self.first_name, self.last_name]
        return " ".join(name_parts).strip()

    def __str__(self):
        return f"{self.first_name} {self.last_name}: {self.admission_id.id}"
    
    def generate_spc():
        """
        Generate unique Student Payment Code in format HS-SPC-YYYY-NNNN
        """
        year = datetime.now().year
        prefix = f"HS-SPC-{year}-"

        last_student = Student.objects.filter(
            spc__startswith=prefix
        ).order_by("-spc").first()

        if last_student:
            try:
                last_num = int(last_student.spc.split("-")[-1])
                next_num = last_num + 1
            except (ValueError, IndexError):
                next_num = 1
        else:
            next_num = 1

        return f"{prefix}{next_num:04d}"

    
    def save(self, *args, **kwargs):
        # SPC is now generated by SchoolPay API, not auto-generated locally
        super().save(*args, **kwargs)
    

class StudentAccomodation(UniqueIDModelMixin):
    student = models.OneToOneField(
        Student, on_delete=models.CASCADE, related_name="student_accomodation", null=True, blank=True
    )
    accomodation = models.ForeignKey(
        Accomodation, on_delete=models.CASCADE, related_name="accomodation_student", null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["accomodation", "student"]),
        ]

    def __str__(self):
        return f"{self.student.get_full_name()} in {self.accomodation.name}"
    

class PayItem(UniqueIDModelMixin):
    item = models.CharField(max_length=200, blank=False, null=False)

    def __str__(self):
        return self.item
    

class StudentPayment(UniqueIDModelMixin):
    spc = models.ForeignKey(Student, 
        on_delete=models.CASCADE,
        to_field='spc',
        related_name='student_payment_code'
    )
    payment_ref = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    pay_item = models.ForeignKey(PayItem, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    manual_date = models.DateField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["spc"]),
            models.Index(fields=["pay_item"]),
        ]

    def __str__(self):
        return f"{self.student.first_name} {self.student.last_name} - {self.pay_item.name}: {self.amount}"

class ParentGuardian(UniqueIDModelMixin):
    admission_id = models.OneToOneField(Admission, on_delete=models.CASCADE, unique=True, related_name="parent")
    full_name = models.CharField(max_length=200)
    email = models.EmailField()
    national_id = models.CharField(max_length=50, blank=False, null=False)
    relationship = models.ForeignKey("bootstrap.Relationship", on_delete=models.SET_NULL, null=True, blank=True)
    country_code_pri = models.CharField(max_length=10, blank=True, null=True)
    phone_primary = models.CharField(max_length=20, blank=False, null=False)
    country_code_alt = models.CharField(max_length=10, blank=True, null=True)
    phone_alt = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField()
    occupation = models.CharField(max_length=150, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["admission_id"]),
            models.Index(fields=["phone_primary", "country_code_pri"])
        ]

    def __str__(self):
        return f"{self.full_name} - {self.relationship.name} - {self.admission_id.id}"
    

class EmergencyContact(UniqueIDModelMixin):
    admission_id = models.OneToOneField(Admission, on_delete=models.CASCADE, unique=True, related_name="emergency")
    name = models.CharField(max_length=200)
    relationship = models.ForeignKey("bootstrap.Relationship", on_delete=models.SET_NULL, null=True, blank=True)
    country_code = models.CharField(max_length=10, null=True, blank=True)
    phone = models.CharField(max_length=20, blank=False, null=False)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["admission_id"]),
            models.Index(fields=["phone", "country_code"])
        ]

    def __str__(self):
        return f"{self.name} - {self.relationship} - {self.admission_id.id}"
    

class Setting(UniqueIDModelMixin):
    property = models.CharField(max_length=150)
    value = models.TextField()
    is_public = models.IntegerField(choices=PUBLIC_CHOICES, default=0)
    description = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    def __str__(self):
        return f"{self.property} - {self.description}"
    

class Upload(UniqueIDModelMixin):
    admission_id = models.ForeignKey(Admission, on_delete=models.CASCADE, null=True, related_name="upload")
    type = models.CharField(max_length=30, choices=UPLOAD_TYPE.choices)
    file_path = models.FileField(upload_to="attachments/", validators=[validate_file_extension])
    original_name = models.CharField(max_length=255, editable=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["admission_id"]),
            models.Index(fields=["type"])
        ]

    def save(self, *args, **kwargs):
        if self.file_path and not self.original_name:
            base_name = os.path.basename(self.file_path.name)
            self.original_name, _ = os.path.splitext(base_name)
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.original_name
    

class Remark(models.Model):
    admission_id = models.ForeignKey(Admission, on_delete=models.CASCADE, related_name="remark")
    admin_id = models.ForeignKey(User, on_delete=models.CASCADE, related_name="remark_admin")
    status_from = models.CharField(max_length=50, choices=ADMISSION_STATUS.choices, default=ADMISSION_STATUS.DRAFT)
    status_to = models.CharField(max_length=50, choices=ADMISSION_STATUS.choices, default=ADMISSION_STATUS.APPROVED)
    remarks = models.TextField(blank=True, null=True)
    has_mailed = models.IntegerField(
        default=0, 
        choices=[(0, "No"), (1, "Yes")], 
        help_text="1 = Has mailed, 0 = Not mailed"
    )
    created_at = models.DateField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["admission_id", "admin_id"])
        ]

    def __str__(self):
        return f"Remarks for {self.admission_id.student}"
        
