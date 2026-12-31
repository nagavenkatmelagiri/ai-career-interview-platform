from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers


class PointsField(serializers.FloatField):
    """A score as a number, or null when it was not assessed."""

    def __init__(self, **kwargs):
        super().__init__(allow_null=True, help_text="Null means not assessed.", **kwargs)

    def to_representation(self, value):
        return None if value == "not assessed" else float(value)


class PartSerializer(serializers.Serializer):
    points = PointsField()
    maximum = PointsField()
    explanation = serializers.CharField()


class PartsSerializer(serializers.Serializer):
    technical = PartSerializer()
    experience = PartSerializer()
    soft = PartSerializer()


class GapSerializer(serializers.Serializer):
    skill = serializers.CharField(help_text='A choice reads "PostgreSQL or MySQL" and counts once.')
    options = serializers.ListField(child=serializers.CharField(), help_text="Any one of these is enough.")
    category = serializers.CharField()
    is_required = serializers.BooleanField()
    assumed_required = serializers.BooleanField()
    job_source = serializers.CharField(allow_null=True)
    years = serializers.CharField(allow_null=True)


class MatchedSkillSerializer(GapSerializer):
    met_by = serializers.ListField(child=serializers.CharField())
    resume_source = serializers.CharField(allow_null=True)


class RelatedSkillSerializer(serializers.Serializer):
    skill = serializers.CharField()
    similarity = serializers.FloatField()


class RelatedGapSerializer(GapSerializer):
    related_skills_held = RelatedSkillSerializer(many=True)


class PrioritySerializer(serializers.Serializer):
    skill = serializers.CharField()
    is_required = serializers.BooleanField()
    related_skills_held = serializers.ListField(child=serializers.CharField())


class SimilaritySerializer(serializers.Serializer):
    value = serializers.FloatField(allow_null=True)
    note = serializers.CharField()


class MatchReportSerializer(serializers.Serializer):
    analysis_id = serializers.UUIDField()
    resume_id = serializers.UUIDField()
    job_id = serializers.UUIDField()
    compared_at = serializers.DateTimeField()
    overall_score = PointsField()
    parts = PartsSerializer()
    matched_skills = MatchedSkillSerializer(many=True)
    related_skills = RelatedGapSerializer(many=True, help_text="Gaps where a similar skill is held. No points.")
    missing_skills = GapSerializer(many=True)
    priorities = PrioritySerializer(many=True, help_text="All gaps, required ones first.")
    text_similarity = SimilaritySerializer()
    notes = serializers.ListField(child=serializers.CharField())


class SuggestedJobSerializer(serializers.Serializer):
    job_id = serializers.UUIDField()
    title = serializers.CharField()
    company = serializers.CharField(allow_null=True)
    location = serializers.CharField(allow_null=True)
    overall_score = serializers.FloatField(help_text="The same score as a full comparison.")
    experience = serializers.CharField(help_text="How the experience compares, in words.")
    matched_skills = serializers.ListField(child=serializers.CharField(), help_text="Skills in the resume.")
    missing_required = serializers.ListField(
        child=serializers.CharField(), help_text="Required by the job but not found in the resume.")


class SuggestedJobsSerializer(serializers.Serializer):
    open_jobs = serializers.IntegerField(help_text="How many open jobs were compared.")
    suitable_jobs = serializers.IntegerField(help_text="How many share a technical skill with the resume.")
    results = SuggestedJobSerializer(many=True, help_text="The best 10, highest score first.")


class MatchGapSerializer(serializers.Serializer):
    skill = serializers.CharField(help_text="A choice such as \"React or Angular\" is one gap.")
    options = serializers.ListField(child=serializers.CharField())
    category = serializers.CharField()
    is_required = serializers.BooleanField()
    related_skills_held = serializers.SerializerMethodField(help_text="Similar skills in the resume.")

    def get_related_skills_held(self, gap) -> list[str]:
        return [item["skill"] for item in gap.get("related_skills_held", [])]


class MatchListSerializer(serializers.Serializer):
    analysis_id = serializers.UUIDField(source="pk")
    resume_id = serializers.UUIDField()
    resume_name = serializers.CharField(source="resume.file_name")
    job_id = serializers.UUIDField(source="job_description_id")
    job_title = serializers.CharField(source="job_description.title")
    company = serializers.CharField(source="job_description.company", allow_null=True)
    compared_at = serializers.DateTimeField(source="updated_at")
    overall_score = PointsField(source="learning_roadmap.score_details.overall_score")
    parts = PartsSerializer(source="learning_roadmap.score_details.parts")
    gaps = serializers.SerializerMethodField(help_text="Required gaps first.")

    @extend_schema_field(MatchGapSerializer(many=True))
    def get_gaps(self, analysis):
        gaps = sorted(analysis.adjacent_skills + analysis.missing_skills, key=lambda gap: not gap["is_required"])
        return MatchGapSerializer(gaps, many=True).data
