from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.forms import SetPasswordForm
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from django.db import transaction
from dj_rest_auth.forms import AllAuthPasswordResetForm
from dj_rest_auth.registration.serializers import RegisterSerializer, SocialLoginSerializer
from dj_rest_auth.serializers import (
    PasswordChangeSerializer, PasswordResetSerializer, PasswordResetConfirmSerializer,
)
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from .authentication import AccountAuthentication
from .models import User


class ProfileSerializer(serializers.ModelSerializer):
    role = serializers.CharField(source='effective_role', read_only=True)
    avatar_url = serializers.URLField(
        validators=[URLValidator(schemes=['https', 'http'])],
        max_length=1024, allow_null=True, allow_blank=True, required=False,
    )

    class Meta:
        model = User
        fields = ('pk', 'email', 'username', 'first_name', 'last_name', 'display_name',
                  'bio', 'avatar_url', 'avatar_initials', 'role')
        read_only_fields = ('pk', 'email', 'username', 'avatar_initials')

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        # A concurrent ban, password or role change must survive a profile edit.
        instance.save(update_fields=[*validated_data, 'updated_at'])
        return instance


class SignupSerializer(RegisterSerializer):
    def validate_email(self, value):
        email = super().validate_email(value).lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("This email is already registered.")
        return email


class OAuthSerializer(SocialLoginSerializer):
    code = serializers.CharField()
    state = serializers.CharField()
    access_token = None
    id_token = None


class RefreshSerializer(TokenRefreshSerializer):
    refresh = None
    user_id = serializers.UUIDField(read_only=True)
    access_expiration = serializers.DateTimeField(read_only=True)

    @transaction.atomic
    def validate(self, attrs):
        raw = self.context['request'].COOKIES.get(settings.REST_AUTH['JWT_AUTH_REFRESH_COOKIE'])
        if not raw:
            raise InvalidToken("Sign in again.")
        token = self.token_class(raw)
        # Serialize rotations. SimpleJWT checks the blacklist again inside validate().
        OutstandingToken.objects.select_for_update().filter(jti=token['jti']).first()
        user = AccountAuthentication().get_user(token)
        return {**super().validate({'refresh': raw}), 'user_id': str(user.pk)}


def reset_url(request, user, token):
    query = urlencode({'uid': user.pk, 'token': token})
    return f"{settings.FRONTEND_URL}/reset-password?{query}"


class PrimaryEmailResetForm(AllAuthPasswordResetForm):
    def clean_email(self):
        email = super().clean_email()
        self.users = [user for user in self.users if not user.is_banned
                      and user.email.casefold() == email.casefold()]
        return email


class ResetSerializer(PasswordResetSerializer):
    password_reset_form_class = PrimaryEmailResetForm

    def get_email_options(self):
        return {'url_generator': reset_url}


class AccountPasswordForm(SetPasswordForm):
    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save(update_fields=['password', 'updated_at'])
        return user


class NewPasswordFields(serializers.Serializer):
    # Match registration and login even when the passphrase exceeds 128 characters.
    new_password1 = serializers.CharField(write_only=True)
    new_password2 = serializers.CharField(write_only=True)
    set_password_form_class = AccountPasswordForm


class ChangeSerializer(NewPasswordFields, PasswordChangeSerializer):
    old_password = serializers.CharField(write_only=True)


class ResetConfirmSerializer(NewPasswordFields, PasswordResetConfirmSerializer):

    def validate(self, attrs):
        try:
            return super().validate(attrs)
        except DjangoValidationError as exc:
            raise serializers.ValidationError("Invalid reset link.") from exc


class BanSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, default='')
