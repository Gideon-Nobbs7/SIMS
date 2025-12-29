from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework import permissions

schema_view = get_schema_view(
    openapi.Info(
        title="Edutest Vincita API Docs",
        default_version="v1",
        description="API documentation for Edutest Vincita"
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    path('administrator/', admin.site.urls),

    # Apps urls
    path('academics/', include('academics.urls')),
    path('auth/', include('accounts.urls')),
    path('bot/', include('bot.urls')),
    path('bootstrap/', include("bootstrap.urls")),
    path('enrollment/', include('enrollment.urls')),
    path('finance/', include('finance.urls')),
    path('rbac/', include('rbac.urls')),
    path('transport/', include('transportation.urls')),
    

    # Documentation urls
    re_path(r'^swagger/$', schema_view.with_ui('swagger', cache_timeout=0), name='schema_swagger_ui'),
    re_path(r'^docs/$', schema_view.with_ui('swagger', cache_timeout=0), name='schema_swagger_ui'),
    re_path(r'redoc/$', schema_view.with_ui('redoc', cache_timeout=0), name='schema_redoc'),
    path('swagger<format>/', schema_view.without_ui(cache_timeout=0), name='schema_json'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# handler404 = "core.views.custom_404"
