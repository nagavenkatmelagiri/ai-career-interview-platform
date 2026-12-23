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
