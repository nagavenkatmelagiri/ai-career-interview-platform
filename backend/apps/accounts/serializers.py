from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User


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
    password = serializers.CharField(write_only=True, trim_whitespace=False, style={"input_type": "password"})

    def validate(self, attrs):
        user = authenticate(
            self.context.get("request"), username=normalize_email(attrs["email"]), password=attrs["password"])
        if user is None:  # The same answer for an unknown email, a wrong password and a disabled account.
            raise AuthenticationFailed("The email or password is incorrect.", "invalid_credentials")
        refresh = RefreshToken.for_user(user)
        return {"access": str(refresh.access_token), "refresh": str(refresh)}


class TokenPairSerializer(serializers.Serializer):
    access = serializers.CharField(help_text="Send as `Authorization: Bearer <access>`. Lasts 30 minutes.")
    refresh = serializers.CharField(help_text="Exchange for a new access token. Lasts one day.")
