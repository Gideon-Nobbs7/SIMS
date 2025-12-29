import os

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from accounts.models import User
from bootstrap.models import SchoolClass, Stream, Subject
from core.models import BaseModel
from enrollment.models import (ARCHIVE_CHOICES, LOCKED_STATUS, AcademicYear,
                               Student, Term)

STATUS_CHOICES = [
    ('Draft', 'Draft'),
    ('Pending Approval', 'Pending Approval'),
    ('Approved', 'Approved'),
    ('Rejected', 'Rejected'),
]

ROLE_CHOICES = [
    ('Class Teacher', 'Class Teacher'),
    ('Subject Teacher', 'Subject Teacher'),
]

MATERIAL_TYPE_CHOICES = [
    ('Pdf', 'Pdf'),
    ('Video', 'Video'),
    ('Image', 'Image'),
    ('Document', 'Document'),
    ('Presentation', 'Presentation'),
    ('Other', 'Other'),
]
    
ACTION_CHOICES = [
    ('Approved', 'Approved'),
    ('Rejected', 'Rejected'),
    ('Needs Revision', 'Needs Revision'),
]


# ============================================================================
# FLOW 1: CLASS LISTS & ASSIGNMENTS
# ============================================================================
    

class GradingSystem(BaseModel):
    """Represents a grading system that can be selected by users"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(null=True, blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name
    
    def get_grade_for_score(self, score):
        """Get the appropriate grade for a given score"""
        try:
            grade = self.grades.get(
                min_score__lte=score,
                max_score__gte=score
            )
            return grade
        except Grade.DoesNotExist:
            return None
    

class Grade(BaseModel):
    grading_system = models.ForeignKey(
        GradingSystem,
        on_delete=models.CASCADE,
        related_name='grades'
    )    
    min_score = models.PositiveIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    max_score = models.PositiveIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    letter_grade = models.CharField(max_length=2, null=True)
    numeric_grade = models.PositiveIntegerField(null=True)
    remark = models.CharField(max_length=30, blank=True, null=True)

    class Meta:
        ordering = ['-min_score']
        unique_together = ['min_score', 'max_score']
    
    def clean(self):
        if self.min_score > self.max_score:
            raise ValidationError('Minimum score cannot be greater than maximum score')
    
    def save(self, *args, **kwargs):
        return super().save(*args, **kwargs)
    
    def __str__(self):
        return f'{self.min_score}-{self.max_score} - ({self.letter_grade})'

class ClassList(BaseModel):
    """Manages class assignments for students and teachers"""    
    school_class = models.ForeignKey(
        SchoolClass, 
        on_delete=models.CASCADE,
        related_name='class_list'
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.CASCADE,
        related_name='class_list_acadyr'
    )
    term = models.ForeignKey(
        Term,
        on_delete=models.CASCADE,
        related_name='class_list_term'
    )
    capacity = models.IntegerField(default=0)
    compiled_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='compiled_class_list'
    )
    class Meta:
        indexes = [
            models.Index(fields=['school_class', 'academic_year', 'term']),
        ]

    def __str__(self):
        return f"{self.school_class.name} - {self.academic_year.acadyr} - {self.term.name}"


class StudentClassAssignment(BaseModel):
    """Assigns students to specific classes"""
    class_list = models.ForeignKey(
        ClassList,
        on_delete=models.CASCADE,
        related_name='student_assignments'
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='class_assignments'
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['class_list', 'student']),
        ]

    def __str__(self):
        return f"{self.student.get_full_name()} -> {self.class_list.school_class.name}"


class SubjectTeacher(BaseModel):
    """Assigns teachers to specific classes"""

    STATUS_CHOICES = [
        ('Assigned', 'Assigned'),
        ('Approved', 'Approved'),
        ('Published', 'Published'),
        ('Released', 'Released'),
        ('Submitted', 'Submitted'),
    ]

    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='subject_teacher',
        limit_choices_to={'is_staff': True}
    )
    school_class = models.ForeignKey(
        SchoolClass,
        on_delete=models.CASCADE,
        null=True,
        related_name='subject_teacher_class'
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='teacher_subject'
    )
    stream = models.ForeignKey(
        Stream,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subject_teacher_stream'
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subject_teacher_acadyr'
    )
    term = models.ForeignKey(
        Term,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subject_teacher_term'
    )
    # grading_system = models.ForeignKey(
    #     GradingSystem,
    #     on_delete=models.SET_NULL,
    #     related_name='teacher_grade_system',
    #     null=True,
    #     blank=True
    # )
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        null=True,
        blank=True,
        default='Assigned'
    )
    locked = models.IntegerField(choices=LOCKED_STATUS, null=True, default=0)
    class Meta:
        indexes = [
            models.Index(fields=['school_class', 'teacher']),
            models.Index(fields=['subject', 'stream']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "teacher", "school_class", "subject", "stream", "academic_year", "term"
                ],
                name="unique_subject_teacher_per_term_year"
            )
        ]

    def __str__(self):
        subject_info = f" - {self.subject.name}" if self.subject else ""
        return f"{self.teacher.full_name} -> {self.school_class.name}({subject_info})"


class CapacityDashboard(BaseModel):
    """Capacity metrics for classes"""
    class_list = models.OneToOneField(
        ClassList,
        on_delete=models.CASCADE,
        related_name='capacity_dashboard'
    )
    total_students = models.IntegerField(default=0)
    total_teachers = models.IntegerField(default=0)
    student_capacity_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0.00
    )
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['class_list']),
        ]

    def __str__(self):
        return f"Dashboard: {self.class_list.school_class.name} - {self.total_students}/{self.class_list.capacity}"


# ============================================================================
# FLOW 2 & 5: TEACHING MATERIALS & CONTENT MANAGEMENT
# ============================================================================

class TeacherContentMaterial(BaseModel):
    """Content uploaded by teachers"""   

    STATUS_CHOICES = [
        ('Draft', 'Draft'),
        ('Submitted', 'Submitted'),
        ('Section Head Review', 'Section Head Review'),
        ('Deputy Head Review', 'Deputy Head Review'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ] 

    subject_teacher = models.ForeignKey(
        SubjectTeacher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='content_materials_teacher_class',
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    # material_type = models.CharField(
    #     max_length=20,
    #     choices=MATERIAL_TYPE_CHOICES,
    #     default='Document'
    # )
    file_path = models.FileField(upload_to='teaching_materials/')
    file_name = models.CharField(max_length=255, editable=False)
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default='Draft'
    )
    is_locked = models.IntegerField(choices=LOCKED_STATUS, default=0)  # Locked until approved to be viewed
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['subject_teacher']),
            models.Index(fields=['status', 'is_locked']),
        ]
    
    def save(self, *args, **kwargs):
        self.title = self.title.title()
        if self.file_path and not self.file_name:
            base_name = os.path.basename(self.file_path.name)
            self.file_name, _ = os.path.splitext(base_name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} - {self.teacher_class.subject.name} - {self.teacher_class.class_list.school_class.name}"


class ContentApproval(BaseModel):
    """Tracks approval workflow for teaching materials""" 

    APPROVAL_LEVEL_CHOICES = [
        ('Section Head Approval', 'Section Head Approval'),
        ('Deputy Head Approval', 'Deputy Head Approval'),
    ]

    material_content = models.ForeignKey(
        TeacherContentMaterial,
        on_delete=models.CASCADE,
        related_name='approvals'
    )
    approver = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='content_approvals'
    )
    approval_level = models.CharField(
        max_length=50,
        choices=APPROVAL_LEVEL_CHOICES,
        default='Section Head Approval'
    )
    action = models.CharField(
        max_length=50,
        choices=ACTION_CHOICES
    )
    remarks = models.TextField(blank=True, null=True)
    comments = models.TextField(blank=True, null=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['material_content', 'approval_level']),
            models.Index(fields=['approver']),
        ]

    def save(self, *args, **kwargs):
        if not self.approved_at and self.action in ["Approved"]:
            self.approved_at = timezone.now()
        self.update_content_status()
        super().save(*args, **kwargs)
    
    def update_content_status(self):
        material = self.material_content

        if self.action == 'Rejected':
            material.status = 'Rejected'
            material.save()
            return
        
        elif self.action == 'Needs Revision':
            material.status == 'Draft'
            # material.is_locked = 0  # Unlocking is for viewing by students
            material.save()
            return
        
        elif self.action == 'Approved':
            if self.approval_level == 'Section Head Approval':
                material.status = 'Deputy Head Review'
                material.save()
                return
            
            elif self.approval_level == 'Deputy Head Approval':
                material.status = 'Approved'
                material.is_locked = 0
                material.save()
                return

    def __str__(self):
        return f"{self.approval_level} - {self.action} - {self.material_content.title}"


# ============================================================================
# FLOW 3: EXAMS & ASSESSMENTS
# ============================================================================

class ExamPaper(BaseModel):
    """Exam papers setup and management"""
    STATUS_CHOICES = [
        ('Draft', 'Draft'),
        ('Submitted', 'Submitted'),
        ('Section Head Review', 'Section Head Review'),
        ('Deputy Head Review', 'Deputy Head Review'),
        ('Head Teacher Approval', 'Head Teacher Approval'),
        ('Rejected', 'Rejected'),
    ]
    
    EXAM_TYPE_CHOICES = [
        ('Mid-Term Exam', 'Mid-Term Exam'),
        ('End of Term Exam', 'End of Term Exam'),
        ('Mock Exam', 'Mock Exam'),
        ('Quiz', 'Quiz'),
        ('Assignment', 'Assignment'),
    ]
    
    class_list = models.ForeignKey(
        ClassList,
        on_delete=models.CASCADE,
        related_name='exam_papers_class_list'
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='exam_papers_subject'
    )
    exam_type = models.CharField(
        max_length=20,
        choices=EXAM_TYPE_CHOICES,
        default='End of Term Exam'
    )
    title = models.CharField(max_length=255)
    total_marks = models.DecimalField(max_digits=5, decimal_places=2)
    # exam_date = models.DateField()
    duration_minutes = models.IntegerField(help_text="Duration in minutes")
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default='Draft'
    )
    is_locked = models.IntegerField(choices=LOCKED_STATUS, default=0)
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='created_exam_papers_teacher'
    )

    class Meta:
        indexes = [
            models.Index(fields=['class_list', 'subject', 'exam_type']),
            models.Index(fields=['status', 'is_locked']),
        ]

    def __str__(self):
        return f"{self.title} - {self.subject.name} - {self.class_list.school_class.name}"


class ExamPaperApproval(BaseModel):
    """Approval workflow for exam papers"""
    APPROVAL_LEVEL_CHOICES = [
        ('Section Head', 'Section Head'),
        ('Deputy Head', 'Deputy Head'),
        ('Head Teacher', 'Head Teacher'),
    ]
    
    exam_paper = models.ForeignKey(
        ExamPaper,
        on_delete=models.CASCADE,
        related_name='approvals_paper'
    )
    approver = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='exam_approvals_approver'
    )
    approval_level = models.CharField(
        max_length=50,
        choices=APPROVAL_LEVEL_CHOICES
    )
    action = models.CharField(
        max_length=50,
        choices=ACTION_CHOICES
    )
    remarks = models.TextField(blank=True, null=True)
    approved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['exam_paper', 'approval_level']),
            models.Index(fields=['approver']),
        ]

    def __str__(self):
        return f"{self.approval_level} - {self.action} - {self.exam_paper.title}"


class ExamMark(BaseModel):
    """Stores individual exam marks for students"""
    STATUS_CHOICES = [
        ('Draft', 'Draft'),
        ('Submitted', 'Submitted'),
        ('Verified', 'Verified'),
        ('Approved', 'Approved'),
        ('Locked', 'Locked'),
    ]
    
    exam_paper = models.ForeignKey(
        ExamPaper,
        on_delete=models.CASCADE,
        related_name='exam_marks_paper'
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='exam_marks',
        to_field='spc'
    )
    marks = models.DecimalField(max_digits=5, decimal_places=2)
    grade = models.CharField(max_length=5, blank=True, null=True)
    remarks = models.TextField(blank=True, null=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Draft'
    )
    entered_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='entered_marks'
    )
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_marks'
    )
    entered_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['exam_paper', 'student']),
            models.Index(fields=['status']),
        ]
        unique_together = ['exam_paper', 'student']

    def clean(self):
        if self.marks > self.exam_paper.total_marks:
            raise ValidationError(
                f"Marks obtained cannot exceed total marks ({self.exam_paper.total_marks})"
            )

    def __str__(self):
        return f"{self.student.get_full_name()} - {self.exam_paper.title} - {self.marks_obtained}"


class ReportBatch(BaseModel):
    """Batch processing for report generation"""
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Generating', 'Generating'),
        ('Completed', 'Completed'),
        ('Failed', 'Failed'),
    ]
    
    class_list = models.ForeignKey(
        ClassList,
        on_delete=models.CASCADE,
        related_name='report_batches'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Pending'
    )
    is_locked = models.IntegerField(choices=LOCKED_STATUS, default=0)
    is_published = models.IntegerField(choices=[(0, 'No'), (1, 'Yes')], default=0)
    is_archived = models.IntegerField(choices=ARCHIVE_CHOICES, default=0)
    generated_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='generated_report_batches'
    )
    authorized_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='authorized_report_batches'
    )
    published_at = models.DateTimeField(null=True, blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['class_list']),
            models.Index(fields=['status', 'is_locked', 'is_published']),
        ]

    def __str__(self):
        return (
            f"Report Batch: {self.class_list.school_class.name} - {self.class_list.academic_year.acadyr} - {self.term.name}"
        )


class StudentReport(BaseModel):
    """Individual student reports within a batch"""
    report_batch = models.ForeignKey(
        ReportBatch,
        on_delete=models.CASCADE,
        related_name='student_reports'
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='academic_reports'
    )
    total_marks = models.DecimalField(max_digits=7, decimal_places=2)
    average_marks = models.DecimalField(max_digits=5, decimal_places=2)
    grade = models.CharField(max_length=5)
    position = models.IntegerField()
    teacher_comment = models.TextField(blank=True, null=True)
    head_teacher_comment = models.TextField(blank=True, null=True)
    report_file = models.FileField(
        upload_to='student_reports/',
        blank=True,
        null=True
    )
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['report_batch', 'student']),
            models.Index(fields=['position']),
        ]
        unique_together = ['report_batch', 'student']

    def __str__(self):
        return f"Report: {self.student.get_full_name()} - {self.report_batch.term.name}"
    


# ============================================================================
#            SCORE SHEET
# ============================================================================

class Scoresheet(BaseModel):
    subject_teacher = models.ForeignKey(SubjectTeacher, on_delete=models.CASCADE, related_name="teacher_score_sheet")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="student_score_sheet")
    bot = models.PositiveIntegerField()
    mid = models.PositiveIntegerField()
    internal_exam = models.PositiveIntegerField()
    external_exam = models.PositiveIntegerField(null=True)

    class Meta:
        indexes = [
            models.Index(fields=['subject_teacher', 'student']),
            models.Index(fields=['student']),
        ]

    def __str__(self):
        return f"{self.student.get_full_name()} got {sum([self.bot, self.mid, self.internal_exam, self.external_exam])} marks"
