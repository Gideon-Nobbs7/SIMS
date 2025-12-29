from django.db import transaction
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from bootstrap.models import StatusModel
from enrollment.models import (ADMISSION_STATUS, Accomodation, Admission,
                               InterviewScore, Remark, Student,
                               StudentAccomodation)
from enrollment.serializers import InterviewScoreSerializer
from rbac.models import Role, UserRole
from tasks.email import send_admission_update_email_task


class UpdateStatusView(APIView):

    @swagger_auto_schema(
        operation_description="Updating Application Status Docs",
        responses={
            200: "Success",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "admissionID": openapi.Schema(
                    type=openapi.TYPE_INTEGER, description="Admission ID for an application"),
                "status": openapi.Schema(
                    type=openapi.TYPE_STRING, description="Status of application (Eg: INTERVIEW, SUBMITTED, " \
                    "REVIEWED, ADMITTED, ADMITTED_WITH_BOARDING)"),
                "remarks": openapi.Schema(
                type=openapi.TYPE_STRING, description="Remarks for processing an application"),
            },
            required=["admissionID", "status"]
        )
    )
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        admission_id = request.data.get("admissionID")
        new_status = request.data.get("status")
        remarks = request.data.get("remarks", None)

        if not admission_id:
            return Response(
                {"error": "admissionID is required in payload"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not new_status:
            return Response(
                {"error": "status is required in payload"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # print(ADMISSION_STATUS.choices)
        # ideal = [choices[0] for choices in ADMISSION_STATUS.choices]
        # print("Ideal>>>", ideal)
        valid_statuses = [choices[0] for choices in ADMISSION_STATUS.choices]
        if new_status not in valid_statuses:
            return Response(
                {"error": f"Invalid status. Admission status must be one of {', '.join(valid_statuses)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Get user's admission and student information
            admission = Admission.objects.get(id=admission_id)
            student = Student.objects.get(admission_id=admission_id)
            status_model = StatusModel.objects.get(status=new_status)
            # print("Student: >>>", student.__repr__)

            old_status = admission.status
            admission.status = new_status
            admission.locked = status_model.lock_form

            if new_status == ADMISSION_STATUS.ADMITTED:
                student_role = Role.objects.get(name="Student")
                user_role = UserRole.objects.filter(user=admission.user).first()
                user_role.role = student_role
                user_role.save()

                # Register student to SchoolPay if not already registered
                if not student.schoolpay_registered and not student.spc:
                    try:
                        from django.utils import timezone

                        from finance.utils.schoolpay import (SchoolPayError,
                                                             schoolpay_api)

                        # Register to SchoolPay
                        response = schoolpay_api.register_student(student)

                        # Update student with SchoolPay data
                        student.spc = response['paymentCode']
                        student.schoolpay_registered = True
                        student.schoolpay_registered_at = timezone.now()
                        student.schoolpay_external_code = student.admission_id.application_code
                        student.schoolpay_registration_error = None
                        student.save()

                        print(f"Student {student.id} registered to SchoolPay: SPC={student.spc}")
                    except SchoolPayError as e:
                        # Save error but don't block admission
                        student.schoolpay_registered = False
                        student.schoolpay_registration_error = str(e)
                        student.save()
                        print(f"SchoolPay registration failed for student {student.id}: {str(e)}")

            remark = Remark.objects.create(
                admission_id=admission,
                admin_id=request.user,
                status_from=old_status,
                status_to=status_model.status,
                remarks=remarks
            )
            admission.save()
            send_admission_update_email_task.delay(
                user_id=admission.user.pk,
                student_id=student.id,
                admission_status=new_status
            )

            return Response(
                {
                    "message": f"Status updated to {new_status} successfully",
                    "admissionID": admission.id,
                    "status": admission.status,
                    "remark": remark.remarks
                },
                status=status.HTTP_200_OK
            )
            
        except Admission.DoesNotExist:
            return Response(
                {"error": f"Admission with ID {admission_id} not found."},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Student.DoesNotExist:
            return Response(
                {"error": f"Student with Admission ID {admission_id} not found."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Admission status from database
        # current_status = admission.status
        
        # Status change: INTERVIEW/ADMITTED/BOARDING -----> DRAFT/SUBMITTED
        # if new_status in [ADMISSION_STATUS.DRAFT, ADMISSION_STATUS.SUBMITTED]:
        #     if current_status in [
        #         ADMISSION_STATUS.VERIFIED, ADMISSION_STATUS.ADMITTED
        #     ]:
        #         try:
        #             interview = InterviewScore.objects.filter(admission_id=admission_id).all()
        #             interview_serializer = InterviewScoreSerializer(interview, many=True)

        #             # True/False to delete interview (Optional)
        #             delete_interview = request.data.get("deleteInterview")

        #             # if delete_interview is not in payload, prompt user \
        #             # if they want to delete interview scores
        #             if delete_interview is None:
        #                 return Response(
        #                     {
        #                         "message": "Interview scores exist for this admission",
        #                         "prompt": "Do you want to delete interview scores and update status, or only update status?",
        #                         "interviewData": interview_serializer.data,
        #                     }, 
        #                     status=status.HTTP_200_OK
        #                 )
                    
        #             # if delete_interview = True in payload, go ahead and delete interview
        #             if delete_interview is True:
        #                 interview.delete()
        #                 admission.status = new_status
        #                 admission.save()
        #                 return Response(
        #                     {
        #                         "message": f"Interview scores deleted and status updated to {new_status}",
        #                         "admissionID": admission.id,
        #                         "status": admission.status,
        #                         "interviewDeleted": True
        #                     },
        #                     status=status.HTTP_200_OK
        #                 )
                    
        #             # if delete_interview = False, update status and keep interview scores
        #             elif delete_interview is False:
        #                 admission.status = new_status
        #                 admission.save()
        #                 return Response(
        #                     {
        #                         "message": f"Admission status updated to {new_status} with interview scores",
        #                         "admissionID": admission.id,
        #                         "status": admission.status,
        #                         "interviewData": interview_serializer.data
        #                     },
        #                     status=status.HTTP_200_OK
        #                 )
                    
        #             else:
        #                 return Response(
        #                     {"error": "Select whether to delete interview or not"},
        #                     status=status.HTTP_400_BAD_REQUEST
        #                 )
                
        #         # No existence of interview score, go ahead and update status
        #         except InterviewScore.DoesNotExist:
        #             admission.status = new_status
        #             admission.save()
        #             return Response(
        #                 {
        #                     "message": f"Status updated to {new_status}",
        #                     "admissionID": admission.id,
        #                     "status": admission.status
        #                 },
        #                 status=status.HTTP_200_OK
        #             )
        #     # Current admission status is not in INTERVIEW, ADMITTED, ADMITTED WITH BOARDING \
        #     # Save the admission status with what was provided
        #     admission.status = new_status
        #     admission.save()
        #     return Response(
        #         {
        #             "message": f"Status updated to {new_status} successfully",
        #             "admissionID": admission.id,
        #             "status": admission.status
        #         },
        #         status=status.HTTP_200_OK
        #     )
        
        # elif new_status == ADMISSION_STATUS.APPROVED:
        #     # create an interview or get one
        #     interview, created = InterviewScore.objects.get_or_create(admission_id=admission)
        #     if created:
        #         admission.status = ADMISSION_STATUS.APPROVED
        #         admission.save()
        #         return Response(
        #             {
        #                 "message": f"Student with ID {student.id} moved to interview successfully",
        #                 "admissionID": admission_id,
        #                 "status": admission.status
        #             },
        #             status=status.HTTP_200_OK
        #         )
        #     else:
        #         admission.status = ADMISSION_STATUS.VERIFIED
        #         admission.save()
        #         return Response(
        #             {
        #                 "message": f"Interview record already exists",
        #                 "admissionID": admission_id,
        #                 "interviewID": interview.id
        #             },
        #             status=status.HTTP_200_OK
        #         )
            
        # elif new_status == ADMISSION_STATUS.ADMITTED:
        #     try:
        #         interview = InterviewScore.objects.filter(admission_id=admission_id)
        #         if not interview.exists():
        #             return Response(
        #                 {
        #                     "error": "Cannot admit student without an interview.",
        #                     "message": "Please add an interview and score before admitting student."
        #                 },
        #                 status=status.HTTP_400_BAD_REQUEST
        #             )
        #         admission.status = ADMISSION_STATUS.ADMITTED
        #         admission.save()
        #         return Response(
        #             {
        #                 "message": "Student admitted successfully",
        #                 "admissionID": admission.id,
        #                 "studentID": student.id,
        #                 "status": admission.status,
        #             },
        #             status=status.HTTP_200_OK
        #         )
        #     except InterviewScore.DoesNotExist:
        #         return Response(
        #             {
        #                 "error": "No interview record found for this student",
        #                 "message": "Student must go through interview process first"
        #             },
        #             status=status.HTTP_400_BAD_REQUEST
        #         )
        
        # Will fix later when we move to accomodation
        # elif new_status == ADMISSION_STATUS.ADMITTED_WITH_BOARDING:
        #     try:
        #         interview = InterviewScore.objects.filter(admission_id=admission_id)
        #         if not interview.exists():
        #             return Response(
        #                 {
        #                     "error": "Cannot admit student without an interview.",
        #                     "message": "Please add an interview score before admitting student."
        #                 },
        #                 status=status.HTTP_400_BAD_REQUEST
        #             )
        #         # waiting_for_boarding_confirmation -> is_default?
        #         try:
        #             # waiting_for_accomodation is an entry in Accomodations table
        #             waiting_for_accomodation = Accomodation.objects.get(name="waiting_for_accomodation")
        #         except Accomodation.DoesNotExist:
        #             return Response(
        #                 {
        #                     "error": "Default accomodation not found.",
        #                     "message": "Please provide a default accomodation first."
        #                 },
        #                 status=status.HTTP_400_BAD_REQUEST
        #             )
        #         # all student admitted_with_boarding will have accomodation 'waiting_for_accomodation'
        #         student_accomodation, created = StudentAccomodation.objects.update_or_create(
        #             student_id=student, defaults={"accomodation_id": waiting_for_accomodation}
        #         )
        #         # print("Name of hostel:>>>>", student_accomodation.accomodation_id.name)
        #         # if not created:
        #         #     student_accomodation.accomodation_id = accomodation
        #         #     student_accomodation.student_id = student
        #         #     student_accomodation.save()
        #         admission.status = ADMISSION_STATUS.ADMITTED_WITH_BOARDING
        #         admission.save()
        #         return Response(
        #             {
        #                 "message": "Student admitted with boarding successfully",
        #                 "admissionID": admission.id,
        #                 "status": admission.status,
        #                 "studentAccommodationID": student_accomodation.id,
        #                 "accommodationName": waiting_for_accomodation.name,
        #                 "note": "Student assigned to waiting for boarding confirmation"
        #             },
        #             status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        #         )
        #     except InterviewScore.DoesNotExist:
        #         return Response(
        #             {
        #                 "error": "No interview record found for this student",
        #                 "message": "Student must go through interview process first"
        #             },
        #             status=status.HTTP_400_BAD_REQUEST
        #         )
        # else:
        #     admission.status = new_status
        #     admission.save()
        #     return Response(
        #         {
        #             "message": f"Status updated to {new_status} successfully",
        #             "admissionID": admission.id,
        #             "status": admission.status
        #         },
        #         status=status.HTTP_200_OK
        #     )
