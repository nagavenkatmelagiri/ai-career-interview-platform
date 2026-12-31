from rest_framework import serializers

from apps.applications.models import Application, ApplicationStatus
from apps.matching.models import MatchAnalysis
from apps.resumes.serializers import ResumeDetailSerializer


class ApplicationCreateSerializer(serializers.Serializer):
    resume_id = serializers.UUIDField()
    job_id = serializers.UUIDField()


class ApplicationSerializer(serializers.ModelSerializer):
    resume_id = serializers.UUIDField(read_only=True)
    resume_name = serializers.CharField(source="resume.file_name", read_only=True)
    job_id = serializers.UUIDField(source="job_description_id", read_only=True)
    job_title = serializers.CharField(source="job_description.title", read_only=True)
    company = serializers.CharField(source="job_description.company", allow_null=True, read_only=True)

    class Meta:
        model = Application
        fields = ["id", "status", "resume_id", "resume_name", "job_id", "job_title", "company", "created_at"]
        read_only_fields = ["status", "created_at"]


# --- Administrators -----------------------------------------------------------


class ApplicantFilterSerializer(serializers.Serializer):
    job = serializers.UUIDField(required=False, help_text="Only this job, best match first.")
    status = serializers.ChoiceField(choices=ApplicationStatus.choices, required=False)


class ApplicantListSerializer(ApplicationSerializer):
    name = serializers.SerializerMethodField(help_text="Empty if the person gave no name.")
    email = serializers.CharField(source="user.email", read_only=True)
    match_score = serializers.SerializerMethodField(help_text="From 0 to 100. Null means not assessed.")
    interview_score = serializers.FloatField(
        allow_null=True, read_only=True,
        help_text="The latest finished practice interview for this job. Null means none, or not scored.")
    interview_completed_at = serializers.DateTimeField(allow_null=True, read_only=True)

    class Meta(ApplicationSerializer.Meta):
        fields = [
            *ApplicationSerializer.Meta.fields, "name", "email", "match_score", "interview_score",
            "interview_completed_at"]

    def get_name(self, application) -> str:
        return application.user.get_full_name()

    def get_match_score(self, application) -> float | None:
        score = application.match_score
        return None if score is None or score < 0 else float(score)  # -1 is stored for "not assessed".


class ApplicantResumeSerializer(ResumeDetailSerializer):
    class Meta(ResumeDetailSerializer.Meta):
        fields = ["file_name", "parsed_data", "skills"]


class ApplicantDetailSerializer(ApplicantListSerializer):
    resume = ApplicantResumeSerializer(read_only=True)
    matched_skills = serializers.SerializerMethodField(help_text="What the job asks for and the resume has.")
    missing_required = serializers.SerializerMethodField(help_text="Required by the job but not in the resume.")

    class Meta(ApplicantListSerializer.Meta):
        fields = [*ApplicantListSerializer.Meta.fields, "resume", "matched_skills", "missing_required"]
        read_only_fields = ["created_at"]  # The status can be changed.

    def get_matched_skills(self, application) -> list[str]:
        return [item["skill"] for item in self._match(application).matched_skills]

    def get_missing_required(self, application) -> list[str]:
        match = self._match(application)
        return [item["skill"] for item in match.adjacent_skills + match.missing_skills if item["is_required"]]

    def _match(self, application) -> MatchAnalysis:
        if not hasattr(application, "_match"):
            application._match = MatchAnalysis.objects.filter(
                user=application.user_id, resume=application.resume_id,
                job_description=application.job_description_id, is_deleted=False,
            ).order_by("created_at").first() or MatchAnalysis()
        return application._match
