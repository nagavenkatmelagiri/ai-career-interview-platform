from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import get_md5_hash_password

from apps.accounts.emails import user_for_reset, user_to_confirm
from apps.accounts.models import User
from apps.accounts.sessions import has_ended
from apps.jobs.models import InterviewDifficulty
from core.api import ApiError


def normalize_email(email: str) -> str:
    return email.strip().lower()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name"]


class RegisterSerializer(serializers.Serializer):
    """Only these fields are read, so a caller cannot make themselves staff."""

    # The username column holds the email: it is unique in the database, which the email column is not.
    email = serializers.EmailField(max_length=User._meta.get_field("username").max_length)
    password = serializers.CharField(
        write_only=True, max_length=128, trim_whitespace=False, style={"input_type": "password"})
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def validate_email(self, value):
        email = normalize_email(value)
        if User.objects.filter(Q(username__iexact=email) | Q(email__iexact=email)).exists():
            raise self._taken()
        return email

    def validate(self, attrs):
        details = {name: value for name, value in attrs.items() if name != "password"}
        try:
            validate_password(attrs["password"], User(username=attrs["email"], **details))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return User.objects.create_user(username=validated_data["email"], **validated_data)
        except IntegrityError as exc:  # Two registrations at the same moment.
            raise serializers.ValidationError({"email": self._taken().detail}) from exc

    @staticmethod
    def _taken():
        return serializers.ValidationError("An account with this email already exists.", code="email_taken")


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(write_only=True)
    password = serializers.CharField(
        write_only=True, max_length=128, trim_whitespace=False, style={"input_type": "password"})

    def validate(self, attrs):
        user = authenticate(
            self.context.get("request"), username=normalize_email(attrs["email"]), password=attrs["password"])
        if user is None:  # The same answer for an unknown email, a wrong password and a disabled account.
            raise AuthenticationFailed("The email or password is incorrect.", "invalid_credentials")
        return new_tokens(user)


def new_tokens(user) -> dict:
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class RefreshSerializer(TokenRefreshSerializer):
    """Also refuses ended logins. The library checks for a changed password only when an access token is used."""

    def validate(self, attrs):
        refresh = self.token_class(attrs["refresh"])
        user = User.objects.filter(pk=refresh.get(api_settings.USER_ID_CLAIM)).first()
        password_changed = (
            user is None or refresh.get(api_settings.REVOKE_TOKEN_CLAIM) != get_md5_hash_password(user.password))
        if password_changed or has_ended(refresh):
            raise AuthenticationFailed("Please log in again.", "session_ended")
        return super().validate(attrs)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True, max_length=2000)


class ProfileSerializer(serializers.ModelSerializer):
    experience_level = serializers.ChoiceField(choices=InterviewDifficulty.choices, required=False)
    is_admin = serializers.BooleanField(
        source="is_staff", read_only=True, help_text="Whether this account may use the admin endpoints.")
    email_confirmed = serializers.BooleanField(read_only=True, help_text="Needed before applying for a job.")

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "target_title", "experience_level", "date_joined",
                  "is_admin", "email_confirmed"]
        read_only_fields = ["email", "date_joined"]


class PasswordChangeSerializer(serializers.Serializer):
    """Needs context["user"]."""

    current_password = serializers.CharField(
        write_only=True, max_length=128, trim_whitespace=False, style={"input_type": "password"})
    new_password = serializers.CharField(
        write_only=True, max_length=128, trim_whitespace=False, style={"input_type": "password"})

    def validate_current_password(self, value):
        if not self.context["user"].check_password(value):
            raise serializers.ValidationError("The current password is incorrect.", code="wrong_password")
        return value

    def validate_new_password(self, value):
        try:
            validate_password(value, self.context["user"])
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return value

    def save(self):
        user = self.context["user"]
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password", "updated_at"])
        return user


class PasswordForgotSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def find_user(self) -> User | None:
        return User.objects.filter(username=normalize_email(self.validated_data["email"]), is_active=True).first()


class PasswordResetSerializer(serializers.Serializer):
    token = serializers.CharField(write_only=True, max_length=200, help_text="The part of the link after the #.")
    new_password = serializers.CharField(
        write_only=True, max_length=128, trim_whitespace=False, style={"input_type": "password"})

    def save(self) -> User:
        with transaction.atomic():
            # Locks the account, so two requests at once cannot both use the link.
            user = user_for_reset(self.validated_data["token"], User.objects.select_for_update())
            if user is None:
                raise ApiError("invalid_link", "This link has expired or was already used. Please ask for a new one.")
            try:
                validate_password(self.validated_data["new_password"], user)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"new_password": exc.messages}) from exc
            user.set_password(self.validated_data["new_password"])
            user.email_verified_at = user.email_verified_at or timezone.now()  # The link came to this address.
            user.save(update_fields=["password", "email_verified_at", "updated_at"])
        return user


class EmailConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(write_only=True, max_length=1000, help_text="The part of the link after the #.")

    def save(self) -> None:
        user = user_to_confirm(self.validated_data["token"])
        if user is None:
            raise ApiError("invalid_link", "This link has expired or is incomplete. Please ask for a new one.")
        User.objects.filter(pk=user.pk, email_verified_at=None).update(email_verified_at=timezone.now())


class AccountDeleteSerializer(serializers.Serializer):
    """Needs context["user"]."""

    password = serializers.CharField(
        write_only=True, max_length=128, trim_whitespace=False, style={"input_type": "password"})

    def validate_password(self, value):
        if not self.context["user"].check_password(value):
            raise serializers.ValidationError("The password is incorrect.", code="wrong_password")
        return value


class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField(help_text="Send as `Authorization: Bearer <access>`. Lasts 30 minutes.")
    refresh = serializers.CharField(help_text="Exchange for a new access token. Lasts one day.")
