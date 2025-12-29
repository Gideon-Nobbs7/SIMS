from django.http import JsonResponse
from django.shortcuts import render


def custom_404(request, exception):
    """"Custom 404 error handler"""
    is_api_request = (
        request.path.startswith('/api/') or
        "application/json" in request.META.get('HTTP_ACCEPT', '') or
        "application/json" in request.META.get('CONTENT_TYPE', '')
    )
    if is_api_request:
        return JsonResponse({
            "error": "Not found",
            "message": "The requested resource was not found",
            "status": 404
        }, status=404)
    return render(request, "core/404.html", status=404)