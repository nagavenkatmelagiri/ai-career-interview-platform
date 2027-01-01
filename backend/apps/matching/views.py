from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.matching.serializers import MatchListSerializer, MatchReportSerializer, SuggestedJobsSerializer
from apps.matching.models import MatchAnalysis
from apps.matching.services import MatchError, get_match, list_matches, match_resume_to_job
from apps.matching.suggestions import suggest_jobs
from core.api import ApiError, ErrorSerializer, ThrottledPostMixin

_NOT_FOUND = {"not_found", "match_not_found"}


@extend_schema(tags=["matching"])
@extend_schema_view(get=extend_schema(summary="List your comparisons"))
class MatchListView(generics.ListAPIView):
    serializer_class = MatchListSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return MatchAnalysis.objects.none()
        return list_matches(self.request.user)


@extend_schema(tags=["matching"])
class MatchView(ThrottledPostMixin, APIView):
    throttle_scope = "match_create"

    @extend_schema(
        summary="Read the last comparison",
        description="Returns the saved report. POST again after changing the resume or job.",
        responses={200: MatchReportSerializer, 404: ErrorSerializer})
    def get(self, request, job_id, resume_id):
        return self._respond(get_match, request, resume_id, job_id)

    @extend_schema(
        summary="Compare a resume with a job",
        description="Creates the report, or refreshes it if this pair was compared before.",
        request=None, responses={200: MatchReportSerializer, 404: ErrorSerializer, 409: ErrorSerializer})
    def post(self, request, job_id, resume_id):
        return self._respond(match_resume_to_job, request, resume_id, job_id)

    def _respond(self, service, request, resume_id, job_id):
        try:
            report = service(request.user, resume_id, job_id)
        except MatchError as exc:
            raise _api_error(exc) from exc
        return Response(MatchReportSerializer(report).data)


@extend_schema(tags=["matching"])
class SuggestedJobsView(APIView):
    @extend_schema(
        summary="Suggest jobs for a resume",
        description="Ranks the open jobs that share a technical skill with the resume. Nothing is saved.",
        responses={200: SuggestedJobsSerializer, 404: ErrorSerializer, 409: ErrorSerializer})
    def get(self, request, resume_id):
        try:
            suggestions = suggest_jobs(request.user, resume_id)
        except MatchError as exc:
            raise _api_error(exc) from exc
        return Response(SuggestedJobsSerializer(suggestions).data)


def _api_error(exc: MatchError) -> ApiError:
    code = status.HTTP_404_NOT_FOUND if exc.code in _NOT_FOUND else status.HTTP_409_CONFLICT
    return ApiError(exc.code, exc.message, code)
