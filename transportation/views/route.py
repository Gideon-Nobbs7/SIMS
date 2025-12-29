from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from rbac.decorators import require_role
from transportation.models import Route
from transportation.serializers import RouteSerializer

# class RouteViewSet(viewsets.ModelViewSet):
#     queryset = Route.objects.all()
#     serializer_class = RouteSerializer
#     permission_classes = [IsAuthenticatedOrReadOnly]

#     def get_queryset(self):
#         return Route.objects.prefetch_related(
#         Prefetch("stop", queryset=BusStop.objects.all())
#     ).all()

#     @action(detail=True, methods=["get"])
#     def stops(self, request, *args, **kwargs):
#         route_id = kwargs.get("pk")
#         search = request.GET.get("search")

#         qs = BusStop.objects.filter(
#             route__id=route_id
#         )
        
#         if search:
#             qs = qs.filter(name__icontains=search)
            
#         serializer = BusStopSerializer(qs, many=True)
#         return Response(serializer.data, status=status.HTTP_200_OK)





# @method_decorator(require_role("Admin"), name="dispatch")
class RouteViewSet(viewsets.ModelViewSet):
    queryset = Route.objects.all()
    serializer_class = RouteSerializer
    # permission_classes = [IsAuthenticatedOrReadOnly]

    # def initial(self, request, *args, **kwargs):
    #     check = require_role("Admin")(lambda req, *a, **kw: None)
    #     resp = check(request)

    #     if resp is not None:
    #         # If decorator returned a response, block access
    #         if isinstance(resp, JsonResponse):
    #             raise PermissionDenied(resp.content)
        
    #     return super().initial(request, *args, **kwargs)

    @action(detail=False, methods=["get"])
    def name(self, request, *args, **kwargs):
        search = request.GET.get("search")
        
        if search:
            qs = self.get_queryset().filter(name__icontains=search)
            
        serializer = RouteSerializer(qs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)