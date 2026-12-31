from django.db.models import F
from django.http import Http404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.practice.models import PracticeArea, PracticeQuestion, PracticeTest
from apps.practice.serializers import (
    PracticeQuestionSerializer, TestDetailSerializer, TestListSerializer, TestStartSerializer, TestSubmitSerializer)
from apps.practice.services import PracticeError, start_test, submit_test
from core.api import ApiError, ErrorSerializer, ThrottledPostMixin


# Limits every test view to the caller's own tests, so others look like they don't exist.
class TestsMixin:
    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PracticeTest.objects.none()
        return PracticeTest.objects.filter(user=self.request.user)


@extend_schema(tags=["practice tests"])
@extend_schema_view(get=extend_schema(summary="List your practice tests, unfinished ones first"))
class TestListView(ThrottledPostMixin, TestsMixin, generics.ListAPIView):
    serializer_class = TestListSerializer
    throttle_scope = "practice_start"

    def get_queryset(self):
        return super().get_queryset().order_by(F("submitted_at").desc(nulls_first=True), "-created_at", "pk")

    @extend_schema(
        summary="Start a practice test",
        description="Picks 10 random questions. Answers 200 with the unfinished test of this area if there is one.",
        request=TestStartSerializer,
        responses={201: TestDetailSerializer, 200: TestDetailSerializer, 409: ErrorSerializer})
    def post(self, request):
        serializer = TestStartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            test, is_new = start_test(request.user, serializer.validated_data["area"])
        except PracticeError as exc:
            raise ApiError(exc.code, exc.message, status.HTTP_409_CONFLICT) from exc
        return Response(
            TestDetailSerializer(test).data, status=status.HTTP_201_CREATED if is_new else status.HTTP_200_OK)


@extend_schema(tags=["practice tests"])
@extend_schema_view(get=extend_schema(
    summary="Read a practice test", description="Solutions and explanations are null until it is submitted."))
class TestDetailView(TestsMixin, generics.RetrieveAPIView):
    serializer_class = TestDetailSerializer
    lookup_url_kwarg = "test_id"


class TestSubmitView(APIView):
    parser_classes = [JSONParser]  # A form cannot say null.

    @extend_schema(
        tags=["practice tests"], summary="Submit all answers and see the result",
        request=TestSubmitSerializer, responses={200: TestDetailSerializer, 400: ErrorSerializer, 409: ErrorSerializer})
    def post(self, request, test_id):
        serializer = TestSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            test = submit_test(request.user, test_id, serializer.validated_data["answers"])
        except PracticeTest.DoesNotExist as exc:
            raise Http404 from exc
        except PracticeError as exc:
            is_done = exc.code == "already_submitted"
            raise ApiError(
                exc.code, exc.message,
                status.HTTP_409_CONFLICT if is_done else status.HTTP_400_BAD_REQUEST) from exc
        return Response(TestDetailSerializer(test).data)


# --- Administrators -----------------------------------------------------------


class QuestionsMixin:
    permission_classes = [IsAdminUser]
    parser_classes = [JSONParser]  # A form cannot say "not sent" for a yes or no field.
    serializer_class = PracticeQuestionSerializer
    queryset = PracticeQuestion.objects.order_by("-created_at", "pk")


@extend_schema(tags=["admin"])
@extend_schema_view(
    get=extend_schema(
        summary="List the questions of the practice tests",
        parameters=[OpenApiParameter("area", enum=PracticeArea.values, description="Only this area.")]),
    post=extend_schema(summary="Add a question"))
class QuestionListView(QuestionsMixin, generics.ListCreateAPIView):
    def get_queryset(self):
        area = self.request.query_params.get("area")
        return self.queryset.filter(area=area) if area else self.queryset.all()


@extend_schema(tags=["admin"])
@extend_schema_view(
    get=extend_schema(summary="Read a question"),
    patch=extend_schema(
        summary="Change a question, or switch it on or off",
        description="Send only what changes. Tests that were already started stay as they are."))
class QuestionDetailView(QuestionsMixin, generics.RetrieveUpdateAPIView):
    lookup_url_kwarg = "question_id"
    http_method_names = ["get", "patch", "head", "options"]
