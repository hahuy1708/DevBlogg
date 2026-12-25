from collections.abc import Mapping
from secrets import token_urlsafe
from time import time
from urllib.parse import urlencode

from allauth.socialaccount.providers.github.views import GitHubOAuth2Adapter
from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter
from allauth.socialaccount.providers.oauth2.client import OAuth2Error
from allauth.socialaccount.providers.oauth2.utils import generate_code_challenge
from django.conf import settings
from django.db import IntegrityError, transaction
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from dj_rest_auth.jwt_auth import get_refresh_view, set_jwt_refresh_cookie, unset_jwt_cookies
from dj_rest_auth.registration.views import RegisterView, SocialLoginView
from dj_rest_auth.views import LoginView
from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer
from requests import RequestException
from rest_framework import serializers
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .authentication import require_enabled
from .oauth_client import DjRestAuthOAuth2Client
from .serializers import OAuthSerializer, ProfileSerializer, RefreshSerializer


class SessionResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    user = ProfileSerializer()


class CsrfToken(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    @extend_schema(responses=inline_serializer('Csrf', {'token': serializers.CharField()}))
    @method_decorator(never_cache)
    def get(self, request):
        return Response({'token': get_token(request)})


class SessionEndpoint:
    # A stale bearer must not prevent login or refresh. Protect all cookie writes.
    authentication_classes = ()
    permission_classes = (AllowAny,)

    @method_decorator(csrf_protect)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)


@extend_schema_view(post=extend_schema(responses=SessionResponseSerializer))
class Login(SessionEndpoint, LoginView):
    def login(self):
        require_enabled(self.serializer.validated_data['user'])
        super().login()


@extend_schema_view(post=extend_schema(responses={201: (
    inline_serializer('VerificationSent', {'detail': serializers.CharField()})
    if settings.ACCOUNT_EMAIL_VERIFICATION == 'mandatory' else SessionResponseSerializer
)}))
class Signup(SessionEndpoint, RegisterView):
    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                response = super().create(request, *args, **kwargs)
        except IntegrityError as exc:
            raise ValidationError("Email or username already registered.") from exc
        refresh = response.data.pop('refresh', None)
        if refresh:
            set_jwt_refresh_cookie(response, refresh)
        return response


class Refresh(SessionEndpoint, get_refresh_view()):
    serializer_class = RefreshSerializer


class Logout(SessionEndpoint, APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        raw = request.COOKIES.get(settings.REST_AUTH['JWT_AUTH_REFRESH_COOKIE'])
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass  # Already expired or revoked. Clear the browser cookie anyway.
        request.session.pop('oauth', None)
        response = Response(status=204)
        unset_jwt_cookies(response)
        return response


PROVIDERS = {'google': GoogleOAuth2Adapter, 'github': GitHubOAuth2Adapter}
CALLBACK_URL = f"{settings.FRONTEND_URL}/auth/callback"


class OAuthStart(SessionEndpoint, APIView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request, provider):
        if provider not in PROVIDERS:
            raise NotFound()
        if request.headers.get('Origin', settings.FRONTEND_URL) != settings.FRONTEND_URL:
            return Response({'continue_at': f'{settings.FRONTEND_URL}/login'})
        config = settings.SOCIALACCOUNT_PROVIDERS[provider]
        if not config['APP']['client_id'] or not config['APP']['secret']:
            raise ValidationError("Sign-in provider is not configured.")
        challenge = generate_code_challenge()
        state = token_urlsafe(32)
        request.session['oauth'] = {
            'provider': provider, 'state': state, 'expires': time() + 600,
            'verifier': challenge.pop('code_verifier'),
        }
        params = urlencode({
            'client_id': config['APP']['client_id'], 'redirect_uri': CALLBACK_URL,
            'scope': ' '.join(config['SCOPE']), 'response_type': 'code',
            'state': state, **challenge,
        })
        return Response({'url': f'{PROVIDERS[provider].authorize_url}?{params}'})


class ProviderLogin(SessionEndpoint, SocialLoginView):
    """Exchange a code and single-use state from the matching provider's start endpoint."""
    serializer_class = OAuthSerializer
    callback_url = CALLBACK_URL
    client_class = DjRestAuthOAuth2Client

    @extend_schema(responses=SessionResponseSerializer)
    def post(self, request, *args, **kwargs):
        flow = request.session.get('oauth')
        if (not flow or not isinstance(request.data, Mapping)
                or flow['provider'] != self.adapter_class.provider_id
                or flow['state'] != request.data.get('state') or time() >= flow['expires']):
            raise ValidationError("This sign-in request is invalid or expired. Try again.")
        del request.session['oauth']
        request._request.pkce_verifier = flow['verifier']
        try:
            with transaction.atomic():
                return super().post(request, *args, **kwargs)
        except (OAuth2Error, RequestException) as exc:
            raise ValidationError("Unable to verify your provider account.") from exc
        except IntegrityError as exc:
            raise ValidationError("This account is already registered.") from exc


class GoogleLogin(ProviderLogin):
    adapter_class = GoogleOAuth2Adapter


class GitHubLogin(ProviderLogin):
    adapter_class = GitHubOAuth2Adapter
