from django.db.models import F
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from apps.applications.models import Application
from apps.applications.serializers import (
    ApplicantDetailSerializer, ApplicantFilterSerializer, ApplicantListSerializer, ApplicationCreateSerializer,
    ApplicationSerializer)
from apps.applications.services import apply, with_results
from apps.matching.services import MatchError
from core.api import ApiError, ErrorSerializer, ThrottledPostMixin

_ROWS = Application.objects.select_related("resume", "job_description").defer(
    "resume__embedding", "resume__raw_text", "job_description__embedding", "job_description__raw_text")


# Limits every view to the caller's own applications, so others look like they don't exist.
class ApplicationsMixin:
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Application.objects.none()
        return _ROWS.filter(user=self.request.user).order_by("-created_at", "pk")


@extend_schema(tags=["applications"])
@extend_schema_view(get=extend_schema(summary="List your applications"))
class ApplicationListView(ThrottledPostMixin, ApplicationsMixin, generics.ListAPIView):
    throttle_scope = "job_apply"

    @extend_schema(
        summary="Apply for a job",
        description="Administrators can then see your name, email, this resume, its match score and the score of "
                    "your latest finished practice interview for the job, until you withdraw.",
        request=ApplicationCreateSerializer,
        responses={201: ApplicationSerializer, 404: ErrorSerializer, 409: ErrorSerializer})
    def post(self, request):
        serializer = ApplicationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            application = apply(request.user, **serializer.validated_data)
        except MatchError as exc:
            code = status.HTTP_404_NOT_FOUND if exc.code == "not_found" else status.HTTP_409_CONFLICT
            raise ApiError(exc.code, exc.message, code) from exc
        return Response(ApplicationSerializer(application).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["applications"])
@extend_schema_view(delete=extend_schema(
    summary="Withdraw an application", description="Administrators can no longer see it or its resume."))
class ApplicationDetailView(ApplicationsMixin, generics.DestroyAPIView):
    lookup_url_kwarg = "application_id"


# --- Administrators -----------------------------------------------------------


class ApplicantsMixin:
    permission_classes = [IsAdminUser]
    parser_classes = [JSONParser]

    def get_queryset(self):
        return with_results(_ROWS.select_related("user"))


@extend_schema(tags=["admin"])
@extend_schema_view(get=extend_schema(
    summary="List the applicants, newest first", parameters=[ApplicantFilterSerializer]))
class ApplicantListView(ApplicantsMixin, generics.ListAPIView):
    serializer_class = ApplicantListSerializer

    def get_queryset(self):
        filters = ApplicantFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        rows = super().get_queryset().order_by("-created_at", "pk")
        if job := filters.validated_data.get("job"):
            rows = rows.filter(job_description=job).order_by(F("match_score").desc(nulls_last=True), "created_at", "pk")
        if chosen := filters.validated_data.get("status"):
            rows = rows.filter(status=chosen)
        return rows


@extend_schema(tags=["admin"])
@extend_schema_view(
    get=extend_schema(summary="Read an application with its resume"),
    patch=extend_schema(summary="Shortlist or reject an applicant", description="Only `status` can be changed."))
class ApplicantDetailView(ApplicantsMixin, generics.RetrieveUpdateAPIView):
    serializer_class = ApplicantDetailSerializer
    lookup_url_kwarg = "application_id"
    http_method_names = ["get", "patch", "head", "options"]

    def perform_update(self, serializer):
        # Only this column, and nothing at all if the application was withdrawn a moment ago.
        instance = serializer.instance
        instance.status = serializer.validated_data.get("status", instance.status)
        if not Application.objects.filter(pk=instance.pk).update(status=instance.status):
            raise ApiError("not_found", "This application was withdrawn.", status.HTTP_404_NOT_FOUND)
