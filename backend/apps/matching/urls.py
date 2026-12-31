from django.urls import path

from apps.matching.views import MatchListView, MatchView, SuggestedJobsView

urlpatterns = [
    path("matches/", MatchListView.as_view(), name="match-list"),
    path("jobs/<uuid:job_id>/match/<uuid:resume_id>/", MatchView.as_view(), name="match"),
    path("resumes/<uuid:resume_id>/suggested-jobs/", SuggestedJobsView.as_view(), name="suggested-jobs"),
]
