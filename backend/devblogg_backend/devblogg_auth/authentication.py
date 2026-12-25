from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import User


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
        email = sociallogin.user.email
        if not email or not any(
            addr.verified and addr.email.lower() == email.lower()
            for addr in sociallogin.email_addresses
        ):
            raise ValidationError("A verified provider email is required.")
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Use the original sign-in method for this email.")
