from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.practice.models import PracticeArea, PracticeQuestion, PracticeTest
from apps.practice.services import OPTION_COUNT


class TestStartSerializer(serializers.Serializer):
    area = serializers.ChoiceField(choices=PracticeArea.choices)


class TestSubmitSerializer(serializers.Serializer):
    answers = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=OPTION_COUNT - 1, allow_null=True), max_length=100,
        help_text="The position of the chosen option for each question, from 0, or null for an empty answer.")


class TestListSerializer(serializers.ModelSerializer):
    question_count = serializers.SerializerMethodField()

    class Meta:
        model = PracticeTest
        fields = ["id", "area", "question_count", "score", "created_at", "submitted_at"]

    def get_question_count(self, test) -> int:
        return len(test.questions)


class TestQuestionSerializer(serializers.Serializer):
    number = serializers.IntegerField()
    topic = serializers.CharField()
    text = serializers.CharField()
    options = serializers.ListField(child=serializers.CharField())
    chosen = serializers.IntegerField(allow_null=True, help_text="Your answer. Null when it was left empty.")
    correct = serializers.IntegerField(allow_null=True, help_text="Null until the test is submitted.")
    explanation = serializers.CharField(allow_null=True, help_text="Null until the test is submitted.")


class TestDetailSerializer(TestListSerializer):
    questions = serializers.SerializerMethodField()

    class Meta(TestListSerializer.Meta):
        fields = [*TestListSerializer.Meta.fields, "questions"]

    @extend_schema_field(TestQuestionSerializer(many=True))
    def get_questions(self, test):
        is_done = test.submitted_at is not None
        return [
            {
                "number": index + 1, "topic": question["topic"], "text": question["text"],
                "options": question["options"],
                # The solution must not reach the browser before the test is submitted.
                "chosen": test.answers[index] if is_done else None,
                "correct": question["correct"] if is_done else None,
                "explanation": question["explanation"] if is_done else None,
            }
            for index, question in enumerate(test.questions)
        ]


class PracticeQuestionSerializer(serializers.ModelSerializer):
    """What administrators read and write."""

    topic = serializers.CharField(max_length=60)
    text = serializers.CharField(max_length=1000)
    options = serializers.ListField(
        child=serializers.CharField(max_length=300), min_length=OPTION_COUNT, max_length=OPTION_COUNT)
    correct = serializers.IntegerField(
        min_value=0, max_value=OPTION_COUNT - 1, help_text="The position of the right option, from 0.")
    explanation = serializers.CharField(max_length=1000)

    class Meta:
        model = PracticeQuestion
        fields = ["id", "area", "topic", "text", "options", "correct", "explanation", "is_active", "created_at"]

    def validate_options(self, options):
        if len(set(options)) < len(options):
            raise serializers.ValidationError("Every option must be different.")
        return options
