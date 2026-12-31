from django.urls import path

from apps.jobs.views import AdminJobDetailView, AdminJobListView, JobDetailView, JobListView, JobStatusView

urlpatterns = [
    path("jobs/", JobListView.as_view(), name="job-list"),
    path("jobs/<uuid:job_id>/", JobDetailView.as_view(), name="job-detail"),
    path("jobs/<uuid:job_id>/status/", JobStatusView.as_view(), name="job-status"),
    path("admin/jobs/", AdminJobListView.as_view(), name="admin-job-list"),
    path("admin/jobs/<uuid:job_id>/", AdminJobDetailView.as_view(), name="admin-job-detail"),
]
