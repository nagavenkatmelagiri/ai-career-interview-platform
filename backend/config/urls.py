from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from core.views import HealthView

urlpatterns = [
    path('api/health/', HealthView.as_view(), name='health'),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/', include('apps.resumes.urls')),
    path('api/v1/', include('apps.jobs.urls')),
    path('api/v1/', include('apps.matching.urls')),
    path('api/v1/', include('apps.interviews.urls')),
    path('api/v1/', include('apps.practice.urls')),
    path('api/v1/', include('apps.applications.urls')),
]
if settings.ENABLE_ADMIN:
    urlpatterns.append(path('admin/', admin.site.urls))
if settings.ENABLE_API_DOCS:
    urlpatterns += [
        path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
        path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    ]
