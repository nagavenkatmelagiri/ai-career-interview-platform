from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.jobs.models import JobDescription, JobVisibility
from apps.jobs.requirements import job_requirements
from apps.jobs.services import JobStatus, job_status
from apps.resumes.serializers import ProcessingErrorSerializer
from core.api import stalled_error


class JobCreateSerializer(serializers.Serializer):
    # create_job() checks the lengths, so every limit has one home and one error format.
    title = serializers.CharField()
    text = serializers.CharField(
        help_text="The pasted job description, up to 20,000 characters.", style={"base_template": "textarea.html"})
    company = serializers.CharField(required=False, allow_blank=True)
    location = serializers.CharField(required=False, allow_blank=True)


class AdminJobWriteSerializer(JobCreateSerializer):
    is_open = serializers.BooleanField(
        required=False, help_text="Open jobs are shown to every user. The default for a new job is true.")


class JobStatusSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    error = serializers.SerializerMethodField(help_text="Why the analysis failed, otherwise null.")
    ready_to_match = serializers.SerializerMethodField()

    class Meta:
        model = JobDescription
        fields = ["id", "status", "error", "ready_to_match"]

    @extend_schema_field(serializers.ChoiceField(choices=[status.value for status in JobStatus]))
    def get_status(self, job):
        return JobStatus.FAILED.value if self.get_error(job) else job_status(job).value

    @extend_schema_field(ProcessingErrorSerializer(allow_null=True))
    def get_error(self, job):
        if job_status(job) is JobStatus.PENDING:
            if job.visibility == JobVisibility.PRIVATE:
                return stalled_error(job.updated_at)
            return stalled_error(job.updated_at, "Processing stopped before it was finished.")
        return job.parsed_requirements.get("error")

    def get_ready_to_match(self, job) -> bool:
        return job_status(job) is JobStatus.COMPLETED


class JobListSerializer(JobStatusSerializer):
    is_shared = serializers.SerializerMethodField(help_text="False for a job that only you can see.")
    is_open = serializers.SerializerMethodField(help_text="False when nothing new can be started with the job.")

    class Meta(JobStatusSerializer.Meta):
        fields = [
            *JobStatusSerializer.Meta.fields, "title", "company", "location", "created_at", "is_shared", "is_open"]

    def get_is_shared(self, job) -> bool:
        return job.visibility != JobVisibility.PRIVATE

    def get_is_open(self, job) -> bool:
        return job.visibility != JobVisibility.CLOSED


class RequirementSerializer(serializers.Serializer):
    name = serializers.CharField()
    options = serializers.SerializerMethodField(help_text="Any one of these skills meets the requirement.")
    is_required = serializers.BooleanField(help_text="False when the skill is only preferred.")
    assumed_required = serializers.SerializerMethodField(help_text="True when the text does not say so clearly.")
    source = serializers.CharField(allow_null=True, help_text="The sentence it came from.")

    def get_options(self, requirement) -> list[str]:
        return [row.skill.name for row in requirement.rows]

    def get_assumed_required(self, requirement) -> bool:
        return requirement.is_required and requirement.assumed


class JobDetailSerializer(JobListSerializer):
    text = serializers.CharField(source="raw_text")
    minimum_years = serializers.SerializerMethodField(help_text="Null when the job does not state a minimum.")
    requirements = serializers.SerializerMethodField()

    class Meta(JobListSerializer.Meta):
        fields = [*JobListSerializer.Meta.fields, "text", "minimum_years", "requirements"]

    def get_minimum_years(self, job) -> float | None:
        return float(job.min_years_experience) or None

    @extend_schema_field(RequirementSerializer(many=True))
    def get_requirements(self, job):
        if job_status(job) is not JobStatus.COMPLETED:
            return []
        return RequirementSerializer(job_requirements(job), many=True).data
