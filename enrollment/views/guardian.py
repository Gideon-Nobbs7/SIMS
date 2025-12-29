from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from drf_yasg.utils import swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from enrollment.models import Admission, ParentGuardian
# from enrollment.schema import SwaggerDocs
from enrollment.serializers import ParentGuardianSerializer


class ParentGuradianViewSet(viewsets.ModelViewSet):
    queryset = ParentGuardian.objects.select_related("admission_id")
    serializer_class = ParentGuardianSerializer
    # I will add permission class in the future

    @swagger_auto_schema(
        operation_description="Parent/Guardian Creation Docs",
        responses={
            200: "Success",
            201: "Created",
            400: "Bad Request",
            401: "Unauthorised"
        },
        request_body=ParentGuardianSerializer,
    )
    def create(self, request, *args, **kwargs):
        user = request.user

        admission_id = request.data.get("admissionID")
 
        try:
            serializer = self.get_serializer(data=request.data)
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
                instance, created = ParentGuardian.objects.update_or_create(
                    admission_id=admission,
                    defaults=validated_data
                )
                response_serializer = self.get_serializer(instance)

                if created:
                    message = "Emergency contact information created successfully"
                    status_code = status.HTTP_201_CREATED
                else:
                    message = "Emergency contact information updated successfully"
                    status_code = status.HTTP_200_OK
                    
                return Response(
                    {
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
        operation_description="Parent/Guardian Update Docs",
        responses={
            200: "Success",
            400: "Bad Request"
        },
        request_body=ParentGuardianSerializer
    )
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        partial = kwargs.pop("partial", False)

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid() 
        self.perform_update(serializer)
        return Response(
            {
                "message": "Parent or Guardian information updated successfully",
                "data": serializer.data,
                "admissionID": admission.id
            },
            status=status.HTTP_200_OK
        )
    

class ParentGuardianAPIView(APIView):

    def get(self, request, *args, **kwargs):
        user = request.user
        admission_id = kwargs.get("admissionID")
        print(admission_id)

        if not admission_id:
            return Response(
                {"error": "admissionID is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        cache_key = f"parent_{user.id}_{admission_id}"
        cached_data = cache.get(cache_key)
        if cached_data:
            return Response(cached_data, status=status.HTTP_200_OK)
        
        try:        
            admission = Admission.objects.prefetch_related(
                Prefetch("parent", queryset=ParentGuardian.objects.all())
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

            parent = admission.parent
            serializer = ParentGuardianSerializer(parent)
            # cache.set(cache_key, serializer.data, 60 * 60)
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        except Admission.DoesNotExist:
            return Response(
                {"error": f"Admission with ID {admission_id} not found."},
                status=status.HTTP_404_NOT_FOUND
            )
        except ParentGuardian.DoesNotExist:
            return Response(
                {"error": f"Parent or Guardian information not found with this admission"},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {"error": f"An error occured at: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )