from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView, TokenViewBase

from apps.accounts.serializers import LoginSerializer, RegisterSerializer, TokenPairSerializer, UserSerializer
from core.api import ErrorSerializer, ThrottledPostMixin


@extend_schema(tags=["auth"])
class RegisterView(ThrottledPostMixin, APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "register"

    @extend_schema(summary="Create an account", request=RegisterSerializer, responses={201: UserSerializer})
    def post(self, request):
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
        return super().post(request, *args, **kwargs)


@extend_schema(tags=["auth"])
class RefreshView(ThrottledPostMixin, TokenRefreshView):
    throttle_scope = "login"

    @extend_schema(summary="Get a new access token")
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)
