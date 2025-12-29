from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from accounts.models import User
from bootstrap.models import SchoolClass, Stream, Subject
from enrollment.models import (AcademicYear, Student, Term,
                               validate_file_extension, validate_file_size)

from .models import (ACTION_CHOICES, ROLE_CHOICES, STATUS_CHOICES,
                     CapacityDashboard, ClassList, ContentApproval, ExamMark,
                     ExamPaper, ExamPaperApproval, Grade, GradingSystem,
                     ReportBatch, Scoresheet, StudentClassAssignment,
                     StudentReport, SubjectTeacher, TeacherContentMaterial)

# ============================================================================
# CLASS LISTS & ASSIGNMENTS SERIALIZERS
# ============================================================================


class ClassListSerializer(serializers.ModelSerializer):
    schoolClassID = serializers.PrimaryKeyRelatedField(
        source="school_class", queryset=SchoolClass.objects.all()
    )
    schoolClassName = serializers.CharField(source='school_class.name', read_only=True)
    academicYearID = serializers.PrimaryKeyRelatedField(
        source="academic_year", queryset=AcademicYear.objects.all()
    )
    academicYear = serializers.CharField(source='academic_year.acadyr', read_only=True)
    termID = serializers.PrimaryKeyRelatedField(
        source="term", queryset=Term.objects.all()
    )
    termName = serializers.CharField(source='term.name', read_only=True)   
    capacity = serializers.IntegerField()
    compiledBy = serializers.CharField(source='compiled_by.full_name', read_only=True, allow_null=True)
    
    # studentAssignments = StudentClassAssignmentSerializer(many=True, read_only=True)
    # teacherAssignments = TeacherClassAssignmentSerializer(many=True, read_only=True)
    # capacityDashboard = CapacityDashboardSerializer(read_only=True)

    class Meta:
        model = ClassList
        fields = [
            'id', 'schoolClassID', 'schoolClassName', 'academicYearID', 'academicYear', 
            'termID', 'termName', 'capacity', 'compiledBy', 'created_at'
        ]

    @transaction.atomic
    def create(self, validated_data):
        id = validated_data.pop("id", None)
        school_class = validated_data.get('school_class')
        academic_year = validated_data.get('academic_year')
        term = validated_data.get('term')
        
        validated_data['compiled_by'] = self.context["request"].user

        filters = {
            "school_class": school_class,
            "academic_year": academic_year,
            "term": term
        }
        if id is not None:
            filters["id"] = id

        instance = ClassList.objects.filter(**filters).first()
        if instance:
            return self.update(instance=instance, validated_data=validated_data)
        
        created = super().create(validated_data)

        CapacityDashboard.objects.get_or_create(
            class_list=created,
            defaults={
                'total_students': 0,
                'total_teachers': 0,
                'student_capacity_percentage': Decimal('0')
            }
        )
        return created
    

class StudentClassAssignmentSerializer(serializers.ModelSerializer):
    classListID = serializers.PrimaryKeyRelatedField(
        source="class_list", queryset=ClassList.objects.all()
    )
    className = serializers.CharField(source="class_list.school_class.name", read_only=True)
    studentID = serializers.PrimaryKeyRelatedField(
        source="student", queryset=Student.objects.all()
    )
    studentName = serializers.SerializerMethodField()
    studentSPC = serializers.CharField(source='student.spc', read_only=True)
    assignedAt = serializers.DateTimeField(source='assigned_at', read_only=True)

    class Meta:
        model = StudentClassAssignment
        fields = [
            'id', 'classListID', 'className', 'studentID', 
            'studentName', 'studentSPC', 'assignedAt'
        ]
    
    def get_studentName(self, obj):
        return obj.student.get_full_name() if obj.student else "N/A"

    @transaction.atomic
    def create(self, validated_data):
        id = validated_data.pop('id', None)
        class_list = validated_data.get('class_list')
        student = validated_data.get('student')
        
        filters = {
            'class_list': class_list,
            'student': student
        }

        if id is not None:
            filters['id'] = id
        
        instance = StudentClassAssignment.objects.filter(**filters).first()
        if instance:
            return self.update(instance=instance, validated_data=validated_data)

        super().create(validated_data)     


class SubjectTeacherSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    classID = serializers.PrimaryKeyRelatedField(
        source="school_class", queryset=SchoolClass.objects.all()
    )
    className = serializers.CharField(source="school_class.name", read_only=True)
    teacherID = serializers.PrimaryKeyRelatedField(
        source="teacher", queryset=User.objects.all()
    )
    teacherName = serializers.CharField(source='teacher.full_name', read_only=True)
    subjectID = serializers.PrimaryKeyRelatedField(
        source="subject", queryset=Subject.objects.all()
    )
    subjectName = serializers.CharField(source='subject.name', read_only=True)
    streamID = serializers.PrimaryKeyRelatedField(
        source="stream", queryset=Stream.objects.all(), required=False
    )
    streamName = serializers.CharField(source='stream.name', read_only=True)
    acadyrID = serializers.PrimaryKeyRelatedField(
        source="academic_year", queryset=AcademicYear.objects.all()
    )
    academicYear = serializers.CharField(source='academic_year.acadyr', read_only=True)
    termID = serializers.PrimaryKeyRelatedField(
        source="term", queryset=Term.objects.all()
    )
    term = serializers.CharField(source='term.name', read_only=True)
    # gradingSystemID = serializers.PrimaryKeyRelatedField(
    #     source="grading_system", queryset=GradingSystem.objects.all()
    # )
    # gradingSystem = serializers.CharField(source='grading_system.name', read_only=True)
    status = serializers.ChoiceField(choices=SubjectTeacher.STATUS_CHOICES, read_only=True)
    assignedAt = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = SubjectTeacher
        fields = [
            'id', 'classID', 'className', 'teacherID', 'teacherName', 'subjectID', 'subjectName',
            'acadyrID', 'academicYear', 'termID', 'term', 'streamID', 'streamName', 'status', 'locked', 'assignedAt'
        ]

    @transaction.atomic
    def create(self, validated_data):
        id = validated_data.pop('id', None)
        class_list = validated_data.get('school_class')
        teacher = validated_data.get('teacher')
        
        filters = {
            'class_list': class_list,
            'teacher': teacher,
        }
        if id is not None:
            filters["id"] = id

        obj, created = SubjectTeacher.objects.update_or_create(
            id=id,
            defaults=validated_data
        )
        return obj

class SubjectTeacherItemSerializer(serializers.ModelSerializer):  
    teacherID = serializers.PrimaryKeyRelatedField(
        source="teacher", queryset=User.objects.all()
    )
    classID = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(
            queryset=SchoolClass.objects.all()
        )
    )
    subjectID = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(
            queryset=Subject.objects.all()
        )
    )
    streamID = serializers.ListField(
        child=serializers.PrimaryKeyRelatedField(
            queryset=Stream.objects.all()
        )
    )
    acadyrID = serializers.PrimaryKeyRelatedField(
        source="academic_year", queryset=AcademicYear.objects.all()
    )
    termID = serializers.PrimaryKeyRelatedField(
        source="term", queryset=Term.objects.all()
    )

    def validate(self, data):
        teacher = data.get("teacher")
        class_ids = data.get("classID", [])
        subject_ids = data.get("subjectID", [])
        stream_ids = data.get("streamID", [])
        academic_year = data.get("academic_year")
        term = data.get("term")

        for class_id in class_ids:
            for stream_id in stream_ids:
                for subject_id in subject_ids:
                    if SubjectTeacher.objects.filter(
                        teacher=teacher,
                        school_class=class_id,
                        stream=stream_id,
                        subject=subject_id,
                        term=term,
                        academic_year=academic_year,
                    ).exists():
                        raise serializers.ValidationError(
                        "This subject and class is already assigned to this teacher for the term and academic year"
                    )
                    return data

    class Meta:
        model = SubjectTeacher
        fields = [
            "teacherID", "classID", "subjectID",
            "streamID", "acadyrID", "termID"
        ] 
    

# ============================================================================
#                   TEACHING MATERIALS SERIALIZERS
# ============================================================================

class TeacherContentSerializer(serializers.ModelSerializer):
    subjectTeacherID = serializers.PrimaryKeyRelatedField(
        source="subject_teacher", queryset=SubjectTeacher.objects.all()
    )
    teacherClassSubject = serializers.CharField(
        source="subject_teacher.subject.name",
        read_only=True
    )
    teacherName = serializers.CharField(
        source="subject_teacher.teacher.full_name",
        read_only=True
    )
    teacherRole = serializers.ChoiceField(
        source="subject_teacher.role",
        choices=ROLE_CHOICES,
        read_only=True
    )
    materialFile = serializers.FileField(
        source="file_path", 
        validators=[validate_file_extension, validate_file_size]
    )
    materialFileName = serializers.CharField(
        source="file_name", read_only=True
    )
    isLocked = serializers.IntegerField(source="is_locked", read_only=True)
    uploadedAt = serializers.DateTimeField(
        source="uploaded_at", read_only=True
    )

    class Meta:
        model = TeacherContentMaterial
        fields = [
            "id", "subjectTeacherID", "teacherClassSubject", "teacherName",
            "teacherRole", "materialFile", "materialFileName", "isLocked",
            "uploadedAt"
        ]


class MultipleContentSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(max_length=255)
    files = serializers.ListField(
        child=serializers.FileField(validators=[validate_file_extension, validate_file_size]),
        min_length=1,
        help_text="Teaching materials to upload"
    )

    def save(self, teacher_class):
        title = self.validated_data.get("title")
        description = self.validated_data.get("description")
        material_files = self.validated_data.get("files")

        uploaded_content = []

        for file_obj in material_files:
            material = TeacherContentMaterial.objects.create(
                teacher_class=teacher_class,
                title=title,
                description=description,
                file_path=file_obj,
                file_name=file_obj.name
            )
            uploaded_content.append(material)
        return uploaded_content
    



# ============================================================================
#               SCORE SHEET AND GRADE SERIALIZER
# ============================================================================


class GradeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Grade
        fields = [
            'id', 'min_score', 'max_score', 
            'numeric_grade', 'letter_grade', 'remark'
        ]


class GradingSystemSerializer(serializers.ModelSerializer):
    grades = GradeSerializer(many=True, read_only=True)

    class Meta:
        model = GradingSystem
        fields = ['id', 'name', 'description', 'grades']


class GradingSystemCreateSerializer(serializers.ModelSerializer):
    grades = GradeSerializer(many=True)

    class Meta:
        model = GradingSystem
        fields = ['name', 'description', 'grades']
    

    def create(self, validated_data):
        grades = validated_data.pop('grades')
        grading_system = GradingSystem.objects.create(**validated_data)

        for grade in grades:
            Grade.objects.create(
                grading_system=grading_system,
                **grade
            )
        return grading_system


class StudentScoreCreateSerializer(serializers.Serializer):
    bot = serializers.IntegerField(required=False)
    mid = serializers.IntegerField(required=False)
    internalExam = serializers.IntegerField(required=False)
    externalExam = serializers.IntegerField(required=False)


class ScoreSheetBulkCreateSerializer(serializers.Serializer):
    subjectTeacherID = serializers.IntegerField()
    students = serializers.DictField(
        child=StudentScoreCreateSerializer()
    )

    def create(self, validated_data):
        subject_teacher_id = validated_data["subjectTeacherID"]
        students = validated_data["students"]

        results = []

        with transaction.atomic():
            for student_id, marks in students.items():
                obj, created = Scoresheet.objects.update_or_create(
                    subject_teacher_id=subject_teacher_id,
                    student_id=student_id,
                    defaults={
                        "bot": marks.get("bot", 0),
                        "mid": marks.get("mid", 0),
                        "internal_exam": marks.get("internalExam", 0),
                        "external_exam": marks.get("externalExam", 0)
                    }
                )
                results.append(obj)
        return results


class ScoreSheetReturnSerializer(serializers.ModelSerializer):
    subjectTeacherID = serializers.IntegerField(source="subject_teacher.id", read_only=True)
    subjectTeacherName = serializers.CharField(source='subject_teacher.teacher.full_name', read_only=True)
    subject = serializers.CharField(source='subject_teacher.subject.name', read_only=True)
    studentID = serializers.IntegerField(source="student.id", read_only=True)
    studentName = serializers.CharField(source='student.get_full_name', read_only=True)
    internalExam = serializers.IntegerField(source="internal_exam")
    externalExam = serializers.IntegerField(source="external_exam")

    class Meta:
        model = Scoresheet
        fields = [
            "id", "subjectTeacherID", "subjectTeacherName", "subject", "studentID", "studentName",
            "bot", "mid", "internalExam", "externalExam",
        ]


class StudentScoreSheetReturnSerializer(serializers.ModelSerializer):
    subject = serializers.CharField(source='subject_teacher.subject.name', read_only=True)
    internalExam = serializers.IntegerField(source="internal_exam")
    externalExam = serializers.IntegerField(source="external_exam")

    class Meta:
        model = Scoresheet
        fields = ["id", "subject", "bot", "mid", "internalExam", "externalExam"]


class AcademicStudentSerializer(serializers.ModelSerializer):
    studentID = serializers.IntegerField(source="id")
    studentAdmissionID = serializers.IntegerField(source="admission_id.id", read_only=True)
    studentName = serializers.SerializerMethodField()
    studentSpc = serializers.CharField(source="spc", read_only=True)
    studentRegNo = serializers.CharField(source="admission_id.application_code", read_only=True)
    studentClass = serializers.SerializerMethodField()
    studentScoreSheet = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = [
            "studentID", "studentAdmissionID", "studentName", 
            "studentSpc", "studentRegNo", "studentClass", "studentScoreSheet"
        ]
    
    def get_studentName(self, obj):
        return obj.get_full_name()
    
    def get_studentClass(self, obj):
        return f"{obj.class_applied.name} {obj.stream.name}"
    
    def get_studentScoreSheet(self, obj):
        score_sheets = getattr(obj, "filtered_scoresheet", [])
        results = []
        for data in score_sheets:
            score_sheet = StudentScoreSheetReturnSerializer(data).data
            results.append(score_sheet)
        return results  
    

