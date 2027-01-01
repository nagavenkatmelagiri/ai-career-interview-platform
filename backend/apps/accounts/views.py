import logging

from django.conf import settings
from drf_spectacular.utils import extend_schema, extend_schema_view
from kombu.exceptions import OperationalError
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView, TokenViewBase

from apps.accounts.serializers import (
    AccountDeleteSerializer, EmailConfirmSerializer, LoginSerializer, LogoutSerializer, PasswordChangeSerializer,
    PasswordForgotSerializer, PasswordResetSerializer, ProfileSerializer, RefreshSerializer, RegisterSerializer,
    TokenPairSerializer, UserSerializer, new_tokens)
from apps.accounts.sessions import end_login
from apps.accounts.tasks import send_confirm_link_task, send_reset_link_task
from core.api import ApiError, ErrorSerializer, FailedLoginThrottle, ThrottledPostMixin
from core.deletion import erase_account

logger = logging.getLogger(__name__)


def _queue_email(task, user) -> None:
    try:
        task.delay(str(user.pk) if user else None)
    except OperationalError as exc:
        logger.exception("Could not queue an email")
        raise ApiError(
            "email_unavailable", "Emails cannot be sent at the moment. Please try again later.",
            status.HTTP_503_SERVICE_UNAVAILABLE) from exc


@extend_schema(tags=["auth"])
class RegisterView(ThrottledPostMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "register"

    @extend_schema(
        summary="Create an account", description="Also sends an email with a link that confirms the address.",
        request=RegisterSerializer, responses={201: UserSerializer})
    def post(self, request):
        if not settings.ALLOW_REGISTRATION:
            raise ApiError("registration_closed", "New accounts cannot be created here.", status.HTTP_403_FORBIDDEN)
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        try:
            _queue_email(send_confirm_link_task, user)
        except ApiError:
            pass  # The account exists, and the person can ask for the email again.
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["auth"])
class LoginView(ThrottledPostMixin, TokenViewBase):
    serializer_class = LoginSerializer
    throttle_scope = "login"

    @extend_schema(
        summary="Log in", request=LoginSerializer, responses={200: TokenPairSerializer, 401: ErrorSerializer})
    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except AuthenticationFailed:
            FailedLoginThrottle().record(request, self)
            raise

    def get_throttles(self):
        throttles = super().get_throttles()
        return [*throttles, FailedLoginThrottle()] if self.request.method == "POST" else throttles


@extend_schema(tags=["auth"])
class RefreshView(ThrottledPostMixin, TokenRefreshView):
    serializer_class = RefreshSerializer
    # Not counted as a login: every page reload renews once, and a whole office may share one address.
    throttle_scope = "token_refresh"

    @extend_schema(summary="Get a new access token")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


@extend_schema(tags=["auth"])
class LogoutView(APIView):
    # The access token may have expired by now. Knowing the refresh token is enough to cancel it.
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Log out",
        description="Cancels the refresh token. Access tokens made from it work until they expire, at most 30 minutes.",
        request=LogoutSerializer, responses={204: None})
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        end_login(serializer.validated_data["refresh"])
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["profile"])
@extend_schema_view(
    get=extend_schema(summary="Read your profile"),
    patch=extend_schema(summary="Update your profile", description="The email cannot be changed."))
class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


@extend_schema(tags=["profile"])
class PasswordChangeView(ThrottledPostMixin, APIView):
    throttle_scope = "password_change"

    @extend_schema(
        summary="Change your password",
        description="Ends every earlier session. Use the returned tokens to stay logged in.",
        request=PasswordChangeSerializer, responses={200: TokenPairSerializer})
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        return Response(new_tokens(serializer.save()))


@extend_schema(tags=["auth"])
class PasswordForgotView(ThrottledPostMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "password_forgot"

    @extend_schema(
        summary="Ask for a link to choose a new password",
        description="The answer is the same whether or not the address has an account. "
                    "One account gets at most one such email in five minutes.",
        request=PasswordForgotSerializer, responses={204: None, 503: ErrorSerializer})
    def post(self, request):
        serializer = PasswordForgotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        _queue_email(send_reset_link_task, serializer.find_user())
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["auth"])
class PasswordResetView(ThrottledPostMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "email_link"

    @extend_schema(
        summary="Choose a new password with the link from the email",
        description="The link works once and for one hour. Ends every earlier session and confirms the address.",
        request=PasswordResetSerializer, responses={204: None, 400: ErrorSerializer})
    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        FailedLoginThrottle().forget(user.username)  # Otherwise the new password might have to wait an hour.
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["auth"])
class EmailConfirmView(ThrottledPostMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "email_link"

    @extend_schema(
        summary="Confirm an email address with the link from the email",
        request=EmailConfirmSerializer, responses={204: None, 400: ErrorSerializer})
    def post(self, request):
        serializer = EmailConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["profile"])
class EmailResendView(ThrottledPostMixin, APIView):
    throttle_scope = "email_resend"

    @extend_schema(
        summary="Send the link that confirms your address again",
        description="Does nothing if the address is confirmed already.",
        request=None, responses={204: None, 503: ErrorSerializer})
    def post(self, request):
        if not request.user.email_confirmed:
            _queue_email(send_confirm_link_task, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["profile"])
class AccountDeleteView(ThrottledPostMixin, APIView):
    throttle_scope = "account_delete"

    @extend_schema(
        summary="Delete your account",
        description="Erases the account, resumes with their files, jobs, comparisons and interviews. "
                    "This cannot be undone.",
        request=AccountDeleteSerializer, responses={204: None})
    def post(self, request):
        AccountDeleteSerializer(data=request.data, context={"user": request.user}).is_valid(raise_exception=True)
        erase_account(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
