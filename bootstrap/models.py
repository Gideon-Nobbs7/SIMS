from django.db import models

from accounts.models import User


class ADMISSION_STATUS(models.TextChoices):
    DRAFT = "DRAFT", "DRAFT"
    SUBMITTED = "SUBMITTED", "SUBMITTED"
    REJECTED = "REJECTED", "REJECTED"
    ADMITTED = "ADMITTED", "ADMITTED"
    APPROVED = "APPROVED", "APPROVED"
    WAITING_LIST = "WAITING LIST", "WAITING LIST"
    VERIFIED = "VERIFIED", "VERIFIED"
    INTERVIEW = "INTERVIEW", "INTERVIEW"


HTTP_METHODS = [
    ('GET', 'GET'),
    ('POST', 'POST'),
    ('PUT', 'PUT'),
    ('PATCH', 'PATCH'),
    ('DELETE', 'DELETE'),
    ('*', 'ALL METHODS'),
]

CLASS_GROUP = [
    ('LowerPrimary', 'LowerPrimary'),
    ('UpperPrimary', 'UpperPrimary'),
]

class SchoolClass(models.Model):
    name = models.CharField(max_length=20)
    teacher = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        related_name="class_teacher"
    )
    class_group = models.CharField(
        max_length=30,
        choices=CLASS_GROUP,
        null=True
    )
    

    class Meta:
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["teacher"])
        ]
        ordering = ["id"]

    def __str__(self):
        return self.name
    

class Stream(models.Model):
    name = models.CharField(max_length=20)

    class Meta:
        indexes = [
            models.Index(fields=["name"])
        ]
        ordering = ["id"]

    def __str__(self):
        return self.name
    

class Relationship(models.Model):
    name = models.CharField(max_length=25)
    block = models.IntegerField(default=0, choices=[(0, "Active"), (1, "Blocked")],  help_text="0=Active, 1=Blocked")

    def __str__(self):
        return self.name
    
    
class Nationality(models.Model):
    country = models.CharField(max_length=100, unique=True)
    nationality = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return f"{self.country} ({self.nationality})"
    
    class Meta:
        indexes = [
            models.Index(fields=["country"]),
        ]
    

class KlassStatusTransition(models.Model):
    klass = models.ForeignKey(
        SchoolClass, 
        on_delete=models.SET_NULL, 
        null=True,
        blank=True,
        related_name="klass_status_transition"
    )
    current_status = models.CharField(
        max_length=50, 
        choices=ADMISSION_STATUS.choices, 
        default=ADMISSION_STATUS.DRAFT
    )
    can_change_to = models.CharField(
        max_length=50, 
        choices=ADMISSION_STATUS.choices, 
        default=ADMISSION_STATUS.SUBMITTED
    )

    class Meta:
        indexes = [
            models.Index(fields=["klass"])
        ]
        ordering = ["id"]

    def __str__(self):
        if self.klass is not None:
            return f"{self.klass.name}: {self.current_status} -> {self.can_change_to}"
        return f"{self.current_status} -> {self.can_change_to}"
        

class NormalStatusTransition(models.Model):
    """This status transition does not accepts school class"""
    current_status = models.CharField(
        max_length=50, 
        choices=ADMISSION_STATUS.choices, 
        default=ADMISSION_STATUS.DRAFT
    )
    can_change_to = models.CharField(
        max_length=50, 
        choices=ADMISSION_STATUS.choices, 
        default=ADMISSION_STATUS.APPROVED
    )

    class Meta:
        indexes = [
            models.Index(fields=["current_status"])
        ]

    def __str__(self):
        return f"{self.current_status} -> {self.can_change_to}"
    

class Subject(models.Model):
    SUBJECT_TYPES = [
        ("Core", "Core"),
        ("Elective", "Elective")
    ]

    name = models.CharField(max_length=20)
    subject_type = models.CharField(
        max_length=30,
        choices=SUBJECT_TYPES,
        null=True
    )
    for_interview = models.IntegerField(
        default=0,
        choices=[(0, "No"), (1, "Yes")],
        help_text="1 = Can be used for an interview, 0 = Cannot be used for an interview"
    )

    def __str__(self):
        return f"{self.name} - {self.for_interview}"
    

class StatusModel(models.Model):
    status = models.CharField(
        max_length=50, 
        choices=ADMISSION_STATUS.choices, 
        default=ADMISSION_STATUS.DRAFT
    )
    lock_form = models.IntegerField(
        default=0,
        choices=[(0, "No"), (1, "Yes")],
        help_text="1 = Locked Form, 0 = Unlocked Form"
    )
    show_score_btn = models.IntegerField(
        default=0,
        choices=[(0, "No"), (1, "Yes")],
        help_text="1 = Show score button, 0 = Don't show score button"
    )

    class Meta:
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["lock_form"])
        ]

    def __str__(self):
        return f"{self.status} - {self.lock_form} - {self.show_score_btn}"
    

class BootstrapRule(models.Model):
    method = models.CharField(max_length=10, choices=HTTP_METHODS)
    endpoint = models.CharField(max_length=255, help_text="API endpoint path")
    block = models.IntegerField(default=0, choices=[(0, "No"), (1, "Yes")], help_text="1 = Blocked, 0 = Active")

    class Meta:
        indexes = [
            models.Index(fields=["method"]),
            models.Index(fields=["endpoint"]),
            models.Index(fields=["block"]),
        ]

    def __str__(self):
        return f"{self.method}: {self.endpoint} — {'BLOCKED' if self.block == 1 else 'OPEN'}"
    

class BootstrapRuleTable(models.Model):
    table_name = models.CharField(max_length=100)
    alias = models.CharField(max_length=100, help_text="Table alias")
    block = models.IntegerField(default=0, choices=[(0, "No"), (1, "Yes")], help_text="1 = Blocked, 0 = Active")

    class Meta:
        indexes = [
            models.Index(fields=["table_name"]),
            models.Index(fields=["alias"]),
            models.Index(fields=["block"]),
        ]

    def __str__(self):
        return f"{self.table_name}: {self.alias} — {'BLOCKED' if self.block == 1 else 'OPEN'}"


class Department(models.Model):
    """School Department Model - e.g., Science, Languages, Administration"""
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    head_of_department = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='headed_departments',
        help_text="HoD responsible for this department"
    )
    description = models.TextField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['is_active']),
        ]
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"