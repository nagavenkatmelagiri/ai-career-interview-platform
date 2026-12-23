from django.urls import path

from apps.interviews.views import (
    AnswerRetryView, AnswerView, InterviewDetailView, InterviewFinishView, InterviewListView, InterviewRetryView)

urlpatterns = [
    path("interviews/", InterviewListView.as_view(), name="interview-list"),
    path("interviews/<uuid:interview_id>/", InterviewDetailView.as_view(), name="interview-detail"),
    path("interviews/<uuid:interview_id>/retry/", InterviewRetryView.as_view(), name="interview-retry"),
    path("interviews/<uuid:interview_id>/finish/", InterviewFinishView.as_view(), name="interview-finish"),
    path("interviews/<uuid:interview_id>/questions/<int:number>/answer/", AnswerView.as_view(),
         name="interview-answer"),
    path("interviews/<uuid:interview_id>/questions/<int:number>/retry/", AnswerRetryView.as_view(),
         name="interview-answer-retry"),
]
