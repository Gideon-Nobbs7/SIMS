from django.db.models import Prefetch, F, Sum, IntegerField, ExpressionWrapper
from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import *
from academics.serializers import *
from enrollment.models import ADMISSION_STATUS, Student
from enrollment.serializers import StudentSerializer


class GradingSystemViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing grading systems
    """
    queryset = GradingSystem.objects.all()
    
    def get_serializer_class(self):
        if self.action  == 'create':
            return GradingSystemCreateSerializer
        elif self.action == 'add_grade':
            return GradeSerializer
        return GradingSystemSerializer


    @action(detail=True, methods=['post'])
    def add_grade(self, request, pk=None):
        """Add a new grade to an existing grading system"""
        grading_system = self.get_object()
        serializer = self.get_serializer(data=request.data)
        
        if serializer.is_valid():
            serializer.save(grading_system=grading_system)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


    @action(detail=True, methods=['get'])
    def calculate_grade(self, request, pk=None):
        """Calculate what grade a score would receive in this grading system"""
        grading_system = self.get_object()
        score = request.query_params.get('score')
        
        if not score:
            return Response(
                {'error': 'Score parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            score = int(score)
            if score < 0 or score > 100:
                return Response(
                    {'error': 'Score must be between 0 and 100'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except ValueError:
            return Response(
                {'error': 'Invalid score value'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        grade = grading_system.get_grade_for_score(score)
        
        if grade:
            return Response({
                'score': score,
                'numeric_grade': grade.numeric_grade,
                'letter_grade': grade.letter_grade,
                'remark': grade.remark
            })
        else:
            return Response(
                {'error': 'No grade found for this score'},
                status=status.HTTP_404_NOT_FOUND
            )


class GradeViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing individual grades
    """
    queryset = Grade.objects.all()
    serializer_class = GradeSerializer

    def get_queryset(self):
        queryset = Grade.objects.all()
        grading_system_id = self.request.query_params.get('grading_system')
        if grading_system_id:
            queryset = queryset.filter(grading_system__id=grading_system_id)
        return queryset


class AdmittedStudentsView(APIView):
    """List of admitted students"""
    def get(self, request):
        queryset = (
                Student.objects.select_related('class_applied').filter(
                admission_id__status=ADMISSION_STATUS.ADMITTED
            )
        )
        class_id = self.request.query_params.get('class_id')
        if class_id:
            queryset = queryset.filter(class_applied_id=class_id)
        
        serializer = StudentSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)



class ScoresheetAPIView(APIView):

    @swagger_auto_schema(
        operation_description="Score Sheet Bulk Create Docs",
        responses={
            200: "Success",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=ScoreSheetBulkCreateSerializer
    )
    def post(self, request):
        serializer = ScoreSheetBulkCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        results = serializer.save()
        response_serializer = ScoreSheetReturnSerializer(results, many=True)

        return Response(response_serializer.data, status=status.HTTP_201_CREATED)
    

class ScoreSheetDetailView(APIView):
    def get(self, request, *args, **kwargs):
        subject_teacher_id = kwargs.get("subjectTeacherID")
        if not subject_teacher_id:
            return Response({
                "error": "subjectTeacherID is required"
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            teacher_score_sheet = Scoresheet.objects.filter(
                subject_teacher_id=subject_teacher_id
            )
            serializer = ScoreSheetReturnSerializer(teacher_score_sheet, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Scoresheet.DoesNotExist:
            return Response({
                "detail": "Scoresheet not found"
            }, status=status.HTTP_404_NOT_FOUND)
        

class StudentScoreSheetDetailView(APIView):
    def get(self, request, *args, **kwargs):
        student_id = kwargs.get("studentID")
        acadyr_id = request.query_params.get("acadyr_id")
        term_id = request.query_params.get("term_id")

        if not student_id:
            return Response({
                "error": "studentID is required"
            }, status=status.HTTP_400_BAD_REQUEST)
        
        scoresheet_qs = Scoresheet.objects.select_related(
            "subject_teacher",
            "subject_teacher__academic_year",
            "subject_teacher__term"
        )

        if acadyr_id:
            scoresheet_qs = scoresheet_qs.filter(subject_teacher__academic_year__id=acadyr_id)
        if term_id:
            scoresheet_qs = scoresheet_qs.filter(subject_teacher__term__id=term_id)
        
        try:
            queryset = (
                    Student.objects
                    .prefetch_related(
                        Prefetch(
                            "student_score_sheet", queryset=scoresheet_qs,
                            to_attr="filtered_scoresheet"
                        )
                    ).annotate(
                        total_bot_score=Sum(F("student_score_sheet__bot")),
                        total_mid_score=Sum(F("student_score_sheet__mid")),
                        total_internal_exams_score=Sum(F("student_score_sheet__internal_exams")),
                        total_external_exams_score=Sum(F("student_score_sheet__external_exams")),
                    )
                    .filter(id=student_id).first()
                )

            serializer = AcademicStudentSerializer(queryset)
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        except Student.DoesNotExist:
            return Response({
                "detail": f"Student with ID {student_id} not found"
            }, status=status.HTTP_404_NOT_FOUND)

