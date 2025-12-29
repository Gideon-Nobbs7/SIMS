from django.urls import include, path
from rest_framework.routers import DefaultRouter

from enrollment.views import (academic_year_view, accomodation, adm_package,
                              application_view, emergency, guardian,
                              interview_view, remarks_view, student_view,
                              submit_view, term_view, update_status,
                              upload_view)

router = DefaultRouter(trailing_slash=False)
router.register(r"accomodation", accomodation.AccomodationViewSet, basename="accomodation")
router.register(r"emergency", emergency.EmergencyContactViewSet, basename="emergency")
router.register(r"guardian", guardian.ParentGuradianViewSet, basename="guardian")
router.register(r"interview", interview_view.InterviewScoreViewSet, basename="interview")
router.register(r"student", student_view.StudentViewSet, basename="student")
router.register(r"terms", term_view.TermViewSet, basename="terms")
router.register(r"academic-years", academic_year_view.AcademicYearViewSet, basename="academic_years")
router.register(
    r"student-accomodation", accomodation.StudentAccomodationViewSet, basename="student_accomodation"
)


urlpatterns = [
    path("", include(router.urls)),
    path("adm/package", adm_package.AdmissionPackageViewSet.as_view(), name="adm_package"),
    path("admission", application_view.AdmissionListAPIView.as_view(), name="user_admission_list"),
    path("admission/admitted", student_view.UserAdmittedStudentsView.as_view(), name="admitted"),
    path("remark/", remarks_view.RemarkView.as_view(), name="all_remarks"),
    path("submit", submit_view.SubmitAPIView.as_view(), name="submit"),
    path("update_status", update_status.UpdateStatusView.as_view(), name="update_status"),
    path("uploads", upload_view.FileUploadView.as_view(), name="upload"),
    
    
    path("admissions/me", application_view.UserAdmissionAPIView.as_view(), name="user_admissions"),
    path("get_application/<int:admissionID>", application_view.AdmissionAPIView.as_view(), name="admission_admissionID"),
    path("admission/<int:admissionID>/payment", application_view.AdmissionPaymentDetailAPIView.as_view(), name="admission_payment_detail"),
    path("student/adm/<int:admissionID>", student_view.StudentAPIView.as_view(), name="student_admissionID"),
    path("emergency/adm/<int:admissionID>", emergency.EmergencyContactAPIView.as_view(), name="emergency_admissionID"),
    path("guardian/adm/<int:admissionID>", guardian.ParentGuardianAPIView.as_view(), name="emergency_admissionID"),
    path("interview/adm/<int:admissionID>", interview_view.InterviewAPIView.as_view(), name="interview_admissionID"),
    path("remark/<int:admissionID>", remarks_view.RemarkView.as_view(), name="related_remarks"),
    path("uploads/adm/<int:admissionID>", upload_view.FileUploadView.as_view(), name="file_list_create_delete"),
    path("uploads/<int:id>", upload_view.FileUploadDeleteView.as_view(), name="file_delete_by_id"),
    
    # path("interview/<int:admissionID>/delete", interview_view.DeleteInterviewAPIView.as_view(), name="delete-interview"),
    
]