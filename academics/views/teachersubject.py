from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import *
from academics.serializers import *
from enrollment.models import ADMISSION_STATUS
from enrollment.serializers import StudentSerializer


class SubjectTeacherViewSet(viewsets.ModelViewSet):
    queryset = SubjectTeacher.objects.all()
    serializer_class = SubjectTeacherSerializer

    def get_serializer_class(self):
        if self.action == "bulk":
            return SubjectTeacherItemSerializer
        return self.serializer_class
    

    @action(detail=False, methods=['get'])
    def my_subjects(self, request):
        teacher_class = (
            SubjectTeacher.objects.select_related("school_class")
            .filter(teacher=request.user)
        )
        serializer = self.get_serializer(teacher_class, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

    @action(detail=False, methods=['get'])
    def class_subjects(self, request):
        try:
            my_class = SchoolClass.objects.select_related("teacher").get(
                teacher=request.user
            )
            subject_teachers = SubjectTeacher.objects.filter(school_class=my_class)
            serializer = self.get_serializer(subject_teachers, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except SchoolClass.DoesNotExist:
            return Response({
                "detail": "You have not been assigned to any class"
            }, status=status.HTTP_404_NOT_FOUND)
        except SubjectTeacher.DoesNotExist:
            return Response({
                "detail": "No subject teacher has been assigned to your class"
            }, status=status.HTTP_404_NOT_FOUND)
    

    @action(detail=False, methods=['post'])
    def bulk(self, request):
        data = request.data

        serializer = SubjectTeacherItemSerializer(
            data=data
        )
        serializer.is_valid(raise_exception=True)

        teacher = serializer.validated_data.get("teacher")
        class_ids = serializer.validated_data.get("classID", [])
        subject_ids = serializer.validated_data.get("subjectID", [])
        stream_ids = serializer.validated_data.get("streamID", [])
        academic_year = serializer.validated_data.get("academic_year")
        term = serializer.validated_data.get("term")

        assigments = []

        with transaction.atomic():
            # for class_id, subject_id, stream_id in zip(class_ids, subject_ids, stream_ids):
            #     assigned, _ = SubjectTeacher.objects.update_or_create(
            #         teacher=teacher,
            #         school_class=class_id,
            #         stream=stream_id,
            #         subject=subject_id,
            #         defaults={
            #             "term": term,
            #             "academic_year": academic_year
            #         }
            #     )
            #     assigments.append(assigned)
            for class_id in class_ids:
                for stream_id in stream_ids:
                    for subject_id in subject_ids:
                        assigned, _ = SubjectTeacher.objects.update_or_create(
                            teacher=teacher,
                            school_class=class_id,
                            stream=stream_id,
                            subject=subject_id,
                            defaults={
                                "academic_year": academic_year,
                                "term": term
                            }
                        )
                        assigments.append(assigned)
        
        response_serializer = SubjectTeacherSerializer(assigments, many=True)
        return Response(response_serializer.data, status=status.HTTP_200_OK)
    

class ClassStudentsView(APIView):
    """Get list of admitted students for a class and stream"""
    def get(self, request):
        queryset = (
                Student.objects.select_related('class_applied').filter(
                admission_id__status=ADMISSION_STATUS.ADMITTED
            )
        )
        class_id = self.request.query_params.get('class_id')
        stream_id = self.request.query_params.get('stream_id')
        if class_id:
            queryset = queryset.filter(class_applied_id=class_id)
        if stream_id:
            queryset = queryset.filter(stream_id=stream_id)
        count = queryset.count()
        serializer = StudentSerializer(queryset, many=True)
        response = {
            "count": count,
            "students": serializer.data
        }
        return Response(response, status=status.HTTP_200_OK)