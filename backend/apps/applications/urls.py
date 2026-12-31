from django.urls import path

from apps.applications.views import (
    ApplicantDetailView, ApplicantListView, ApplicationDetailView, ApplicationListView)

urlpatterns = [
    path("applications/", ApplicationListView.as_view(), name="application-list"),
    path("applications/<uuid:application_id>/", ApplicationDetailView.as_view(), name="application-detail"),
    path("admin/applications/", ApplicantListView.as_view(), name="admin-application-list"),
    path(
        "admin/applications/<uuid:application_id>/", ApplicantDetailView.as_view(), name="admin-application-detail"),
]
