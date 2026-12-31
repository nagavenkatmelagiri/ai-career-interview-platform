from django.http import Http404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from apps.jobs.models import JobDescription, JobVisibility
from apps.jobs.serializers import (
    AdminJobWriteSerializer, JobDetailSerializer, JobListSerializer, JobStatusSerializer)
from apps.jobs.services import (
    JobError, create_job, delete_shared_job, listed_jobs, readable_jobs, shared_jobs, update_shared_job)
from core.api import ApiError, ErrorSerializer, ThrottledPostMixin
from core.deletion import erase_job


# Limits every job view to jobs the caller may see, so others look like they don't exist.
class JobsMixin:
    lookup_url_kwarg = "job_id"

    def find_jobs(self):
        return readable_jobs(self.request.user)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return JobDescription.objects.none()
        return self.find_jobs().defer("embedding").order_by("-created_at", "pk")


@extend_schema(tags=["jobs"])
@extend_schema_view(get=extend_schema(
    summary="List the open jobs", description="Also lists jobs that you added yourself in earlier versions."))
class JobListView(JobsMixin, generics.ListAPIView):
    serializer_class = JobListSerializer

    def find_jobs(self):
        return listed_jobs(self.request.user).defer("raw_text")


@extend_schema(tags=["jobs"])
@extend_schema_view(
    get=extend_schema(
        summary="Read a job and its requirements",
        description="A closed job can be read only by people who have compared or practised with it."),
    delete=extend_schema(
        summary="Delete a job that you added yourself",
        description="Erases the job, its requirements, comparisons and interviews. This cannot be undone. "
                    "Shared jobs cannot be deleted here."))
class JobDetailView(JobsMixin, generics.RetrieveDestroyAPIView):
    serializer_class = JobDetailSerializer

    def find_jobs(self):
        jobs = super().find_jobs()
        return jobs.filter(visibility=JobVisibility.PRIVATE) if self.request.method == "DELETE" else jobs

    def perform_destroy(self, instance):
        erase_job(instance)


@extend_schema(tags=["jobs"])
@extend_schema_view(get=extend_schema(summary="Check analysis progress"))
class JobStatusView(JobsMixin, generics.RetrieveAPIView):
    serializer_class = JobStatusSerializer


# --- Administrators -----------------------------------------------------------


# Only the jobs that administrators share. The private jobs of users stay private.
class AdminJobsMixin(JobsMixin):
    permission_classes = [IsAdminUser]
    parser_classes = [JSONParser]  # A form cannot say "not sent" for a yes or no field.

    def find_jobs(self):
        return shared_jobs()

    def run(self, service, *args, **values):
        try:
            return service(*args, **values)
        except JobDescription.DoesNotExist as exc:
            raise Http404 from exc
        except JobError as exc:
            in_use = exc.code == "job_in_use"
            raise ApiError(
                exc.code, exc.message,
                status.HTTP_409_CONFLICT if in_use else status.HTTP_400_BAD_REQUEST) from exc


@extend_schema(tags=["admin"])
@extend_schema_view(get=extend_schema(summary="List the shared jobs, open and closed"))
class AdminJobListView(ThrottledPostMixin, AdminJobsMixin, generics.ListAPIView):
    serializer_class = JobListSerializer
    throttle_scope = "job_submit"

    def get_queryset(self):
        return super().get_queryset().defer("embedding", "raw_text")

    @extend_schema(
        summary="Add a shared job",
        description="Paste the text; links are not opened. Analysis runs in the background: poll the job until "
                    "`ready_to_match` is true.",
        request=AdminJobWriteSerializer, responses={201: JobListSerializer, 400: ErrorSerializer})
    def post(self, request):
        serializer = AdminJobWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        visibility = JobVisibility.OPEN if values.pop("is_open", True) else JobVisibility.CLOSED
        job = self.run(create_job, request.user, visibility=visibility, **values)
        job.refresh_from_db()  # Shows a failure to queue the analysis.
        return Response(self.get_serializer(job).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["admin"])
@extend_schema_view(get=extend_schema(summary="Read a shared job and its requirements"))
class AdminJobDetailView(AdminJobsMixin, generics.RetrieveAPIView):
    serializer_class = JobDetailSerializer

    @extend_schema(
        summary="Change, open or close a shared job",
        description="Send only what changes. A new title or text is analyzed again, and so is a job whose last "
                    "analysis failed. Saved comparisons and interviews stay as they are.",
        request=AdminJobWriteSerializer(partial=True), responses={200: JobDetailSerializer, 400: ErrorSerializer})
    def patch(self, request, job_id):
        serializer = AdminJobWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.run(update_shared_job, job_id, **serializer.validated_data)
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(
        summary="Delete a shared job", description="Only while nobody has used it. Close it otherwise.",
        responses={204: None, 409: ErrorSerializer})
    def delete(self, request, job_id):
        self.run(delete_shared_job, job_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
