from django.conf import settings
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView, TokenViewBase

from apps.accounts.serializers import (
    AccountDeleteSerializer, LoginSerializer, LogoutSerializer, PasswordChangeSerializer, ProfileSerializer,
    RefreshSerializer, RegisterSerializer, TokenPairSerializer, UserSerializer, new_tokens)
from apps.accounts.sessions import end_login
from core.api import ApiError, ErrorSerializer, FailedLoginThrottle, ThrottledPostMixin
from core.deletion import erase_account


@extend_schema(tags=["auth"])
class RegisterView(ThrottledPostMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "register"

    @extend_schema(summary="Create an account", request=RegisterSerializer, responses={201: UserSerializer})
    def post(self, request):
        if not settings.ALLOW_REGISTRATION:
            raise ApiError("registration_closed", "New accounts cannot be created here.", status.HTTP_403_FORBIDDEN)
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(UserSerializer(serializer.save()).data, status=status.HTTP_201_CREATED)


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
    throttle_scope = "login"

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
