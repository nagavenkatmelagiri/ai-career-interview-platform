from django.urls import path

from apps.practice.views import QuestionDetailView, QuestionListView, TestDetailView, TestListView, TestSubmitView

urlpatterns = [
    path("practice-tests/", TestListView.as_view(), name="practice-test-list"),
    path("practice-tests/<uuid:test_id>/", TestDetailView.as_view(), name="practice-test-detail"),
    path("practice-tests/<uuid:test_id>/submit/", TestSubmitView.as_view(), name="practice-test-submit"),
    path("admin/questions/", QuestionListView.as_view(), name="admin-question-list"),
    path("admin/questions/<uuid:question_id>/", QuestionDetailView.as_view(), name="admin-question-detail"),
]
