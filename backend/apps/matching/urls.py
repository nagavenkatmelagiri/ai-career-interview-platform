from django.urls import path

from apps.matching.views import MatchListView, MatchView

urlpatterns = [
    path("matches/", MatchListView.as_view(), name="match-list"),
    path("jobs/<uuid:job_id>/match/<uuid:resume_id>/", MatchView.as_view(), name="match"),
]
