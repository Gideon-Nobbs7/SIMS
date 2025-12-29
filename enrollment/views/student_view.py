from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django_filters import rest_framework as filters
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.filters import StudentApplicationFilter
from enrollment.models import ADMISSION_STATUS, Admission, Student
from enrollment.serializers import StudentSerializer
from rbac.models import UserRole


class StudentViewSet(viewsets.ModelViewSet):
    queryset = Student.objects.select_related("admission_id")
    serializer_class = StudentSerializer
    filter_backends = [filters.DjangoFilterBackend]
    filterset_class = StudentApplicationFilter 
    # permission_classes = [] # Update when I add authentication

    # def get_queryset(self):
    #     user = self.request.user
    #     role_names = UserRole.objects.filter(user=user).values_list("role__name", flat=True)
    #     status = self.request.query_params.get("status")

    #     if status and "Admin" not in role_names:
    #         raise PermissionDenied(
    #             "Permission Denied"
    #         )
        
    #     if "Admin" in role_names:
    #         qs = Student.objects.all()
    #         if status:
    #             qs = qs.filter(admission_id__status=status)
    #         return qs
        

    @swagger_auto_schema(
        operation_description="Student Creation Docs",
        responses={
            200: "Success",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=StudentSerializer
    )
    def create(self, request, *args, **kwargs):
        user = request.user
        admission_id = request.data.get("admissionID")
        # if not admission_id:
        #     return Response(
        #         {"error": "admissionID is required"},
        #         status=status.HTTP_400_BAD_REQUEST
        #     )
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
            validated_data = serializer.validated_data
        except Exception as e:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        with transaction.atomic():
            if not admission_id or admission_id == 0:
                # admission = Admission.objects.select_related("user").get(id=admission_id, user=user)
                admission = Admission.objects.create(user=user)
            else:
                try:
                    admission = Admission.objects.select_related("user").get(id=admission_id, user=user)
                except Admission.DoesNotExist:
                    return Response(
                        {"error": f"No admission found fouund for this user"},
                        status=status.HTTP_401_UNAUTHORIZED
                    )
                
            try:
                instance, created = Student.objects.update_or_create(
                    admission_id=admission,
                    defaults=validated_data
                )
                response_serializer = self.get_serializer(instance)

                if created:
                    message = "Student information created successfully"
                    status_code = status.HTTP_201_CREATED
                else:
                    message = "Student information updated successfully"
                    status_code = status.HTTP_200_OK
                    
                return Response(
                    {
                        "userID": user.id,
                        "admissionID": admission.id,
                        "message": message,
                        "data": response_serializer.data,
                    },
                    status=status_code
                )
            except IntegrityError:
                return Response(
                    {"error": "A record with these unique fields already exists."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            except Exception as e:
                return Response(
                    {"error": f"An unexpected error occured: {str(e)}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        
    @swagger_auto_schema(
        operation_description="Student Update Docs",
        responses={
            200: "Success",
            400: "Bad Request"
        },
        request_body=StudentSerializer
    )
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        partial = kwargs.pop("partial", False)

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid() 
        self.perform_update(serializer)
        return Response(
            {
                "message": "Student data updated successfully",
                "data": serializer.data
            },
            status=status.HTTP_200_OK
        )
    



class StudentAPIView(APIView):


    def get(self, request, *args, **kwargs):
        user = request.user
        admission_id = kwargs.get("admissionID")
        print(admission_id)

        if not admission_id:
            return Response(
                {"error": "admissionID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        cache_key = f"student_{user.id}_{admission_id}"
        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data, status=status.HTTP_200_OK)
        
        try:        
            admission = Admission.objects.prefetch_related(
                Prefetch("student", queryset=Student.objects.all())
            ).get(id=admission_id)

            if not admission:
                return Response(
                        {"error": f"Admission with ID {admission_id} not found"},
                        status=status.HTTP_404_NOT_FOUND
                    )
            
            # if admission.user != user:
            #     return Response(
            #         {"error": "You do not have permission to access information about this admission."},
            #         status=status.HTTP_403_FORBIDDEN
            #     )

            student = admission.student
            serializer = StudentSerializer(student)
            # cache.set(cache_key, serializer.data, 60 * 60)
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        except Admission.DoesNotExist:
            return Response(
                {"error": f"Admission with ID {admission_id} not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        except Student.DoesNotExist:
            return Response(
                {"error": f"Student information not found with this admission"},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {"error": f"An error occured at: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        

class UserAdmittedStudentsView(APIView):
    """List of admitted students for a user"""
    def get(self, request):
        user = request.user

        student = Student.objects.filter(
            admission_id__user=user, admission_id__status=ADMISSION_STATUS.ADMITTED
        ).all()
        
        serializer = StudentSerializer(student, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

class AdmittedStudentsView(APIView):
    """List of admitted students"""
    def get(self, request):
        user = request.user

        student = Student.objects.filter(
            admission_id__status=ADMISSION_STATUS.ADMITTED
        ).all()
        
        serializer = StudentSerializer(student, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


