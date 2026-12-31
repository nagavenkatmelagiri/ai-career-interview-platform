from django.db.models import BooleanField, ExpressionWrapper, Q
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from ai.parsing.errors import ResumeParseError
from apps.resumes.models import Resume
from apps.resumes.serializers import (
    ResumeDetailSerializer, ResumeListSerializer, ResumeStatusSerializer, ResumeUploadSerializer)
from apps.resumes.services import create_resume, retry_resume
from core.api import ApiError, ErrorSerializer, ThrottledPostMixin
from core.deletion import erase_resume


# Limits every resume view to the caller's own resumes, so others look like they don't exist.
class OwnResumesMixin:
    lookup_url_kwarg = "resume_id"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Resume.objects.none()
        return (
            Resume.objects.filter(user=self.request.user, is_deleted=False)
            .defer("embedding", "raw_text")
            .annotate(is_analyzed=ExpressionWrapper(
                Q(status="COMPLETED", embedding__isnull=False), output_field=BooleanField()))
            .order_by("-created_at", "pk")
        )


@extend_schema(tags=["resumes"])
@extend_schema_view(get=extend_schema(summary="List your resumes"))
class ResumeListView(ThrottledPostMixin, OwnResumesMixin, generics.ListAPIView):
    serializer_class = ResumeListSerializer
    parser_classes = [MultiPartParser]
    throttle_scope = "resume_upload"

    @extend_schema(
        summary="Upload a resume",
        description="Processing runs in the background. Poll the status endpoint until `ready_to_match` is true.",
        request=ResumeUploadSerializer, responses={201: ResumeListSerializer, 400: ErrorSerializer})
    def post(self, request):
        upload = ResumeUploadSerializer(data=request.data)
        upload.is_valid(raise_exception=True)
        try:
            resume = create_resume(request.user, upload.validated_data["file"])
        except ResumeParseError as exc:
            raise ApiError(exc.code, exc.message) from exc
        created = self.get_queryset().get(pk=resume.pk)
        return Response(self.get_serializer(created).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["resumes"])
@extend_schema_view(
    get=extend_schema(summary="Read a resume and its skills"),
    delete=extend_schema(
        summary="Delete a resume",
        description="Erases the resume, its file, skills, comparisons, interviews and applications. This cannot be undone."))
class ResumeDetailView(OwnResumesMixin, generics.RetrieveDestroyAPIView):
    serializer_class = ResumeDetailSerializer

    def perform_destroy(self, instance):
        erase_resume(instance)


@extend_schema(tags=["resumes"])
@extend_schema_view(get=extend_schema(summary="Check processing progress"))
class ResumeStatusView(OwnResumesMixin, generics.RetrieveAPIView):
    serializer_class = ResumeStatusSerializer


@extend_schema(tags=["resumes"])
class ResumeRetryView(ThrottledPostMixin, OwnResumesMixin, generics.GenericAPIView):
    serializer_class = ResumeStatusSerializer
    throttle_scope = "resume_upload"

    @extend_schema(
        summary="Try processing again",
        description="Repeats the step that failed. Does nothing unless `status` is `FAILED`.",
        request=None, responses={200: ResumeStatusSerializer, 404: ErrorSerializer, 409: ErrorSerializer})
    def post(self, request, resume_id):
        self.get_object()  # 404 for someone else's resume.
        try:
            retry_resume(resume_id)
        except ResumeParseError as exc:
            raise ApiError(exc.code, exc.message, status.HTTP_409_CONFLICT) from exc
        return Response(self.get_serializer(self.get_object()).data)  # Read again: queueing may have failed.
