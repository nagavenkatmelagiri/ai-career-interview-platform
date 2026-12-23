from django.urls import path

from apps.matching.views import MatchView

urlpatterns = [
    path("jobs/<uuid:job_id>/match/<uuid:resume_id>/", MatchView.as_view(), name="match"),
]
