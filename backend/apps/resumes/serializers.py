from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.resumes.models import ParsingStatus, Resume, ResumeSkill
from apps.resumes.services import ANALYSIS_ERROR, can_retry, resume_error


class ProcessingErrorSerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()


class ResumeUploadSerializer(serializers.Serializer):
    file = serializers.FileField(help_text="PDF or DOCX, up to 5 MB.", allow_empty_file=True)


class ResumeStatusSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    error = serializers.SerializerMethodField(help_text="Why processing failed, otherwise null.")
    ready_to_match = serializers.BooleanField(
        source="is_analyzed", help_text="True once skills are found and the resume can be compared with a job.")
    can_retry = serializers.SerializerMethodField(help_text="True when it failed and trying again may help.")

    class Meta:
        model = Resume
        fields = ["id", "status", "error", "ready_to_match", "can_retry"]

    @extend_schema_field(ProcessingErrorSerializer(allow_null=True))
    def get_error(self, resume):
        return resume_error(resume, resume.is_analyzed)

    def get_can_retry(self, resume) -> bool:
        return can_retry(self.get_error(resume))

    @extend_schema_field(serializers.ChoiceField(choices=ParsingStatus.choices))
    def get_status(self, resume):
        return ParsingStatus.FAILED.value if self.get_error(resume) else resume.status


class ResumeListSerializer(ResumeStatusSerializer):
    class Meta(ResumeStatusSerializer.Meta):
        fields = [*ResumeStatusSerializer.Meta.fields, "file_name", "mime_type", "file_size_bytes", "created_at"]


class ResumeSkillSerializer(serializers.ModelSerializer):
    skill = serializers.CharField(source="skill.name")
    category = serializers.CharField(source="skill.category")
    source = serializers.CharField(source="source_context", help_text="The line the skill was found in.")

    class Meta:
        model = ResumeSkill
        fields = ["skill", "category", "source", "years_of_experience", "proficiency_level"]


class ResumeDetailSerializer(ResumeListSerializer):
    parsed_data = serializers.SerializerMethodField(help_text="Contact, experience, education and more, or null.")
    skills = serializers.SerializerMethodField()

    class Meta(ResumeListSerializer.Meta):
        fields = [*ResumeListSerializer.Meta.fields, "parsed_data", "skills"]

    @extend_schema_field(serializers.DictField(allow_null=True))
    def get_parsed_data(self, resume):
        if resume.status != ParsingStatus.COMPLETED or resume.parsed_json is None:
            return None
        return {key: value for key, value in resume.parsed_json.items() if key != ANALYSIS_ERROR}

    @extend_schema_field(ResumeSkillSerializer(many=True))
    def get_skills(self, resume):
        rows = resume.resume_skills.filter(is_deleted=False, skill__is_deleted=False)
        return ResumeSkillSerializer(rows.select_related("skill").order_by("skill__name"), many=True).data
