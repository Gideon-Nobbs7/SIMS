from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is None:
        return Response({
            'error': 'Not Found',
            'message': 'The requested resource was not found.',
            'status': 404
        }, status=status.HTTP_404_NOT_FOUND)
    
    return response