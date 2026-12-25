from urllib.parse import urlencode

from allauth.account.adapter import DefaultAccountAdapter
from allauth.account.auth_backends import AuthenticationBackend
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.conf import settings
from django.contrib.auth.backends import ModelBackend
from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import User


class BanCheck:
    def user_can_authenticate(self, user):
        return not user.is_banned and super().user_can_authenticate(user)


class PasswordBackend(BanCheck, ModelBackend):
    pass


class AccountBackend(BanCheck, AuthenticationBackend):
    pass


def require_enabled(user):
    if user.is_banned or not user.is_active:
        raise AuthenticationFailed("This account is unavailable.")


class AccountAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        require_enabled(user)
        return user


class AccountScheme(SimpleJWTScheme):
    target_class = AccountAuthentication


class AccountAdapter(DefaultAccountAdapter):
    def get_email_confirmation_url(self, request, emailconfirmation):
        query = urlencode({'key': emailconfirmation.key})
        return f"{settings.FRONTEND_URL}/verify-email?{query}"

    def login(self, request, user):
        # allauth completes signup internally. Only dj-rest-auth issues API credentials.
        if request.path.startswith('/api/auth/'):
            request.user = user
        else:
            super().login(request, user)


class SocialAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        if sociallogin.is_existing:
            require_enabled(sociallogin.user)
            return
        email = sociallogin.user.email or ''
        verified = next((addr for addr in sociallogin.email_addresses
                         if addr.verified and addr.email.lower() == email.lower()), None)
        if not email or not verified:
            raise ValidationError("A verified provider email is required.")
        # Do not turn provider aliases into additional recovery addresses.
        verified.primary = True
        sociallogin.email_addresses = [verified]
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Use the original sign-in method for this email.")
