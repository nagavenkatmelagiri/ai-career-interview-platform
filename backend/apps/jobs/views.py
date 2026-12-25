from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.response import Response

from apps.jobs.models import JobDescription
from apps.jobs.serializers import JobCreateSerializer, JobDetailSerializer, JobListSerializer, JobStatusSerializer
from apps.jobs.services import JobError, create_job
from core.api import ApiError, ErrorSerializer, ThrottledPostMixin
from core.deletion import erase_job


# Limits every job view to the caller's own jobs, so others look like they don't exist.
class OwnJobsMixin:
    lookup_url_kwarg = "job_id"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return JobDescription.objects.none()
        return (
            JobDescription.objects.filter(user=self.request.user, is_deleted=False)
            .defer("embedding").order_by("-created_at", "pk")
        )


@extend_schema(tags=["jobs"])
@extend_schema_view(get=extend_schema(summary="List your jobs"))
class JobListView(ThrottledPostMixin, OwnJobsMixin, generics.ListAPIView):
    serializer_class = JobListSerializer
    throttle_scope = "job_submit"

    def get_queryset(self):
        return super().get_queryset().defer("embedding", "raw_text")

    @extend_schema(
        summary="Submit a job description",
        description="Paste the text; links are not opened. Analysis runs in the background: poll the status "
                    "endpoint until `ready_to_match` is true.",
        request=JobCreateSerializer, responses={201: JobListSerializer, 400: ErrorSerializer})
    def post(self, request):
        serializer = JobCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            job = create_job(request.user, **serializer.validated_data)
        except JobError as exc:
            raise ApiError(exc.code, exc.message) from exc
        job.refresh_from_db()  # Shows a failure to queue the analysis.
        return Response(self.get_serializer(job).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["jobs"])
@extend_schema_view(
    get=extend_schema(summary="Read a job and its requirements"),
    delete=extend_schema(
        summary="Delete a job",
        description="Erases the job, its requirements, comparisons and interviews. This cannot be undone."))
class JobDetailView(OwnJobsMixin, generics.RetrieveDestroyAPIView):
    serializer_class = JobDetailSerializer

    def perform_destroy(self, instance):
        erase_job(instance)


@extend_schema(tags=["jobs"])
@extend_schema_view(get=extend_schema(summary="Check analysis progress"))
class JobStatusView(OwnJobsMixin, generics.RetrieveAPIView):
    serializer_class = JobStatusSerializer
