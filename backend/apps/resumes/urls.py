from django.urls import path

from apps.resumes.views import ResumeDetailView, ResumeListView, ResumeRetryView, ResumeStatusView

urlpatterns = [
    path("resumes/", ResumeListView.as_view(), name="resume-list"),
    path("resumes/<uuid:resume_id>/", ResumeDetailView.as_view(), name="resume-detail"),
    path("resumes/<uuid:resume_id>/status/", ResumeStatusView.as_view(), name="resume-status"),
    path("resumes/<uuid:resume_id>/retry/", ResumeRetryView.as_view(), name="resume-retry"),
]
