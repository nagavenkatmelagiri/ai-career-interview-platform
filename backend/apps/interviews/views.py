from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.interviews.models import InterviewSession, JobQuestion
from apps.interviews.serializers import (
    AnswerSerializer, InterviewCreateSerializer, InterviewListSerializer, InterviewSerializer, JobQuestionSerializer)
from apps.interviews.services import (
    InterviewError, add_job_question, finish_interview, own_interviews, retry_check, retry_questions, start_interview,
    submit_answer)
from apps.jobs.models import JobDescription
from apps.jobs.services import shared_jobs
from core.api import ApiError, ErrorSerializer, ThrottledPostMixin

_BAD_INPUT = {"bad_type", "bad_count", "too_long", "empty_answer"}
_ERRORS = {404: ErrorSerializer, 409: ErrorSerializer}


def _interviews(user):
    return (
        own_interviews(user).select_related("resume", "job_description")
        .defer("resume__embedding", "resume__raw_text", "resume__parsed_json",
               "job_description__embedding", "job_description__raw_text")
        .annotate(answered_count=Count("turns", filter=Q(turns__candidate_transcript__isnull=False)))
        .order_by("-created_at", "pk")
    )


def _respond(user, service, *args, code=status.HTTP_200_OK) -> Response:
    try:
        session = service(user, *args)
    except InterviewError as exc:
        if exc.code == "not_found":
            problem = status.HTTP_404_NOT_FOUND
        else:
            problem = status.HTTP_400_BAD_REQUEST if exc.code in _BAD_INPUT else status.HTTP_409_CONFLICT
        raise ApiError(exc.code, exc.message, problem) from exc
    return Response(InterviewSerializer(_interviews(user).get(pk=session.pk)).data, status=code)


@extend_schema(tags=["interviews"])
@extend_schema_view(get=extend_schema(summary="List your interviews"))
class InterviewListView(ThrottledPostMixin, generics.ListAPIView):
    serializer_class = InterviewListSerializer
    throttle_scope = "interview_start"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return InterviewSession.objects.none()
        return _interviews(self.request.user)

    @extend_schema(
        summary="Start an interview",
        description="The questions are written in the background: poll the interview until `status` is "
                    "`IN_PROGRESS`. Sending the same request again meanwhile returns the same interview.",
        request=InterviewCreateSerializer, responses={201: InterviewSerializer, 400: ErrorSerializer, **_ERRORS})
    def post(self, request):
        serializer = InterviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return _respond(
            request.user, lambda user: start_interview(user, **serializer.validated_data)[0],
            code=status.HTTP_201_CREATED)


@extend_schema(tags=["interviews"])
@extend_schema_view(
    get=extend_schema(
        summary="Read an interview",
        description="Shows progress, feedback and, once finished, the report. Expected points appear only after "
                    "their question is answered and checked."),
    delete=extend_schema(
        summary="Delete an interview",
        description="Erases the questions, answers and feedback. This cannot be undone."))
class InterviewDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = InterviewSerializer
    lookup_url_kwarg = "interview_id"

    def perform_destroy(self, instance):
        InterviewSession.objects.filter(pk=instance.pk).delete()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return InterviewSession.objects.none()
        return _interviews(self.request.user).prefetch_related("turns")


@extend_schema(tags=["interviews"])
class InterviewRetryView(ThrottledPostMixin, APIView):
    throttle_scope = "interview_start"

    @extend_schema(
        summary="Try writing the questions again", description="Does nothing unless `status` is `FAILED`.",
        request=None, responses={200: InterviewSerializer, **_ERRORS})
    def post(self, request, interview_id):
        return _respond(request.user, retry_questions, interview_id)


@extend_schema(tags=["interviews"])
class AnswerView(ThrottledPostMixin, APIView):
    throttle_scope = "interview_answer"

    @extend_schema(
        summary="Answer a question",
        description="Questions are answered in order and once only. The answer is saved, then checked in the "
                    "background: poll the interview until the question's `status` is `CHECKED`.",
        request=AnswerSerializer, responses={200: InterviewSerializer, 400: ErrorSerializer, **_ERRORS})
    def post(self, request, interview_id, number):
        serializer = AnswerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return _respond(request.user, submit_answer, interview_id, number, serializer.validated_data["answer"])


@extend_schema(tags=["interviews"])
class AnswerRetryView(ThrottledPostMixin, APIView):
    throttle_scope = "interview_answer"

    @extend_schema(
        summary="Check a saved answer again",
        description="Does nothing unless the question's `status` is `FAILED`.",
        request=None, responses={200: InterviewSerializer, **_ERRORS})
    def post(self, request, interview_id, number):
        return _respond(request.user, retry_check, interview_id, number)


@extend_schema(tags=["interviews"])
class InterviewFinishView(APIView):
    @extend_schema(
        summary="Finish an interview",
        description="Works early too. Technical questions without an answer then count as missed.",
        request=None, responses={200: InterviewSerializer, **_ERRORS})
    def post(self, request, interview_id):
        return _respond(request.user, finish_interview, interview_id)


# --- Administrators -----------------------------------------------------------


# Questions exist only for shared jobs, so no private job of a user can be reached here.
class JobQuestionsMixin:
    permission_classes = [IsAdminUser]
    parser_classes = [JSONParser]  # A form cannot send an empty list.
    serializer_class = JobQuestionSerializer
    queryset = JobQuestion.objects.order_by("created_at", "pk")


@extend_schema(tags=["admin"])
@extend_schema_view(get=extend_schema(summary="List your own interview questions for a shared job, oldest first"))
class JobQuestionListView(JobQuestionsMixin, generics.ListAPIView):
    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return JobQuestion.objects.none()
        return self.queryset.filter(job_description=get_object_or_404(shared_jobs(), pk=self.kwargs["job_id"]))

    @extend_schema(
        summary="Add an interview question to a shared job",
        description="New practice interviews for this job ask these questions first, word for word.",
        responses={201: JobQuestionSerializer, 400: ErrorSerializer, **_ERRORS})
    def post(self, request, job_id):
        self.get_queryset()  # An unknown job is 404, whatever was sent.
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            question = add_job_question(job_id, **serializer.validated_data)
        except JobDescription.DoesNotExist as exc:
            raise Http404 from exc
        except InterviewError as exc:
            raise ApiError(exc.code, exc.message, status.HTTP_409_CONFLICT) from exc
        return Response(self.get_serializer(question).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["admin"])
@extend_schema_view(
    get=extend_schema(summary="Read an interview question"),
    patch=extend_schema(
        summary="Change an interview question",
        description="Send only what changes. Interviews that were already started keep the old question."),
    delete=extend_schema(
        summary="Delete an interview question", description="Interviews that were already started keep it."))
class JobQuestionDetailView(JobQuestionsMixin, generics.RetrieveUpdateDestroyAPIView):
    lookup_url_kwarg = "question_id"
    http_method_names = ["get", "patch", "delete", "head", "options"]
