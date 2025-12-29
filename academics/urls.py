from django.urls import include, path
from rest_framework.routers import DefaultRouter

from academics.views import scoresheet, teachersubject, update_status

router = DefaultRouter(trailing_slash=False)

router.register("subject-assignment", teachersubject.SubjectTeacherViewSet, basename="subject_teacher")


urlpatterns = [
    path("", include(router.urls)),
    path("scoresheet/bulk", scoresheet.ScoresheetAPIView.as_view(), name="bulk_create_score_sheet"),
    path(
        "scoresheet/bulk/<int:subjectTeacherID>", 
        scoresheet.ScoreSheetDetailView.as_view(), 
        name="score_sheet_detail"
    ),
    path(
        "scoresheet/<int:studentID>", 
        scoresheet.StudentScoreSheetDetailView.as_view(), 
        name="student_score_sheet_detail"
    ),
    path("students", teachersubject.ClassStudentsView.as_view(), name="class_students"),
    path("submit", update_status.SubmitAPIView.as_view(), name="submit_scoresheet"),
    path("update_status", update_status.UpdateStatusView.as_view(), name="update_status"),
]