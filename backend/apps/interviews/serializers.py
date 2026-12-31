from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from ai.interviews.answers import STAR
from apps.interviews.models import InterviewSession, InterviewStatus, InterviewType, JobQuestion
from apps.interviews.report import build_report
from apps.interviews.services import DEFAULT_QUESTIONS, MAX_ANSWER_CHARS, MAX_QUESTIONS, MIN_QUESTIONS
from apps.interviews.state import (
    InterviewState, QuestionState, interview_error, interview_state, is_technical, question_error, question_state)
from apps.resumes.serializers import ProcessingErrorSerializer


class InterviewCreateSerializer(serializers.Serializer):
    resume_id = serializers.UUIDField()
    job_id = serializers.UUIDField()
    interview_type = serializers.ChoiceField(
        choices=["TECHNICAL", "BEHAVIORAL", "MIXED"], default=InterviewType.MIXED.value)
    question_count = serializers.IntegerField(
        min_value=MIN_QUESTIONS, max_value=MAX_QUESTIONS, default=DEFAULT_QUESTIONS)


class AnswerSerializer(serializers.Serializer):
    # submit_answer() checks the length, so the limit has one home and one error format.
    answer = serializers.CharField(
        help_text=f"Up to {MAX_ANSWER_CHARS:,} characters.", allow_blank=True, trim_whitespace=False)


class InterviewListSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    error = serializers.SerializerMethodField(help_text="Why the questions could not be written, otherwise null.")
    resume_name = serializers.CharField(source="resume.file_name")
    job_id = serializers.UUIDField(source="job_description_id")
    job_title = serializers.CharField(source="job_description.title")
    company = serializers.CharField(source="job_description.company", allow_null=True)
    question_count = serializers.SerializerMethodField()
    answered_count = serializers.IntegerField()
    technical_score = serializers.FloatField(
        allow_null=True, help_text="From 0 to 100. Null means not scored, which is not zero.")

    class Meta:
        model = InterviewSession
        fields = [
            "id", "status", "error", "interview_type", "difficulty", "resume_id", "resume_name", "job_id",
            "job_title", "company", "question_count", "answered_count", "technical_score", "created_at",
            "completed_at"]

    @extend_schema_field(serializers.ChoiceField(choices=InterviewState.choices))
    def get_status(self, session):
        return interview_state(session).value

    @extend_schema_field(ProcessingErrorSerializer(allow_null=True))
    def get_error(self, session):
        return interview_error(session)

    def get_question_count(self, session) -> int:
        plan = session.detailed_report["plan"]
        return len(plan["technical"]) + len(plan["behavioural"])


class PointResultSerializer(serializers.Serializer):
    point = serializers.CharField()
    covered = serializers.BooleanField()
    quote = serializers.CharField(allow_null=True, help_text="The person's own words that cover the point.")


class StarPartSerializer(serializers.Serializer):
    part = serializers.ChoiceField(choices=STAR)
    quote = serializers.CharField(allow_null=True, help_text="Null when the part is missing.")


class QuestionSerializer(serializers.Serializer):
    number = serializers.IntegerField(source="turn_order")
    kind = serializers.SerializerMethodField()
    topic = serializers.CharField(source="target_competency")
    question = serializers.CharField(source="question_text")
    status = serializers.SerializerMethodField()
    error = serializers.SerializerMethodField(help_text="Why the answer could not be checked, otherwise null.")
    answer = serializers.CharField(source="candidate_transcript", allow_null=True)
    points = serializers.SerializerMethodField(
        help_text="Expected points of a technical question. Null until the answer is checked.")
    star = serializers.SerializerMethodField(help_text="Null until a behavioural answer is checked.")
    tips = serializers.SerializerMethodField(help_text="Null until a behavioural answer is checked.")

    @extend_schema_field(serializers.ChoiceField(choices=["technical", "behavioural"]))
    def get_kind(self, turn):
        return turn.expected_rubric["kind"]

    @extend_schema_field(serializers.ChoiceField(choices=QuestionState.choices))
    def get_status(self, turn):
        return question_state(self.context["session"], turn).value

    @extend_schema_field(ProcessingErrorSerializer(allow_null=True))
    def get_error(self, turn):
        return question_error(turn)

    @extend_schema_field(PointResultSerializer(many=True, allow_null=True))
    def get_points(self, turn):
        return turn.feedback_json.get("points")

    @extend_schema_field(StarPartSerializer(many=True, allow_null=True))
    def get_star(self, turn):
        if is_technical(turn) or "tips" not in turn.feedback_json:
            return None
        return [{"part": part, "quote": turn.star_breakdown.get(part)} for part in STAR]

    @extend_schema_field(serializers.ListField(child=serializers.CharField(), allow_null=True))
    def get_tips(self, turn):
        return turn.feedback_json.get("tips")


class MissedPointsSerializer(serializers.Serializer):
    topic = serializers.CharField()
    points = serializers.ListField(child=serializers.CharField())


class SkillGapSerializer(serializers.Serializer):
    skill = serializers.CharField()
    is_required = serializers.BooleanField()


class InterviewReportSerializer(serializers.Serializer):
    is_final = serializers.BooleanField(help_text="False while an answer is unchecked.")
    technical_score = serializers.FloatField(allow_null=True)
    calculation = serializers.CharField(allow_null=True)
    notes = serializers.ListField(child=serializers.CharField())
    strong_areas = serializers.ListField(child=serializers.CharField(), help_text="Two thirds covered or more.")
    weak_areas = serializers.ListField(child=serializers.CharField())
    missed_points = MissedPointsSerializer(many=True)
    skill_gaps = SkillGapSerializer(many=True, help_text="From comparing the resume and job at the start.")


class InterviewSerializer(InterviewListSerializer):
    questions = serializers.SerializerMethodField(
        help_text="Answered questions and the next one. All questions once the interview is finished.")
    report = serializers.SerializerMethodField(help_text="Null until the interview is finished.")

    class Meta(InterviewListSerializer.Meta):
        fields = [*InterviewListSerializer.Meta.fields, "questions", "report"]

    @extend_schema_field(QuestionSerializer(many=True))
    def get_questions(self, session):
        turns = self._turns(session)
        if session.status != InterviewStatus.COMPLETED:
            answered = sum(turn.candidate_transcript is not None for turn in turns)
            turns = turns[:answered + 1]
        return QuestionSerializer(turns, many=True, context={"session": session}).data

    @extend_schema_field(InterviewReportSerializer(allow_null=True))
    def get_report(self, session):
        if session.status != InterviewStatus.COMPLETED:
            return None
        return InterviewReportSerializer(build_report(session, self._turns(session))).data

    def _turns(self, session):
        return sorted(session.turns.all(), key=lambda turn: turn.turn_order)


class JobQuestionSerializer(serializers.ModelSerializer):
    """What administrators read and write."""

    topic = serializers.CharField(max_length=60)
    text = serializers.CharField(max_length=500)
    points = serializers.ListField(
        child=serializers.CharField(max_length=200), max_length=5, required=False,
        help_text="What a good technical answer says: 2 to 5 different points. Empty for a behavioural question.")

    class Meta:
        model = JobQuestion
        fields = ["id", "kind", "topic", "text", "points", "created_at"]

    def validate(self, values):
        def current(name):
            return values[name] if name in values else getattr(self.instance, name, None)

        if current("kind") == InterviewType.BEHAVIORAL:
            values["points"] = []  # Stories are checked for their parts, not against points.
        else:
            points = current("points") or []
            if len(points) < 2 or len(set(points)) < len(points):
                raise serializers.ValidationError({"points": ["Give 2 to 5 different points."]})
        return values
