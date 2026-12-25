from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit
import re

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.conf import settings
from django.core import mail
from django.test import override_settings
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APIClient, APITestCase

from devblogg_core.models import ModerationAction, ModerationLog, Post, PostStatus
from devblogg_core.services import ban_user
from .models import User, UserRole
from .serializers import AccountPasswordForm


PASSWORD = 'Example-Pass-4567!'
COOKIE = settings.REST_AUTH['JWT_AUTH_REFRESH_COOKIE']
EMAIL = 'writer@example.org'


class AccountTests(APITestCase):
    def post(self, path, data=None):
        return self.client.post(f'/api/auth/{path}/', data or {}, format='json')

    def register(self, **extra):
        return self.post('register', {
            'username': 'writer', 'email': EMAIL, 'password1': PASSWORD,
            'password2': PASSWORD, **extra,
        })

    def login(self, password=PASSWORD):
        return self.post('login', {'email': EMAIL, 'password': password})

    def bearer(self, response):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + response.data['access'])

    def test_signup_duplicates_and_profile(self):
        response = self.register()
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.cookies[COOKIE]['httponly'])
        self.assertFalse(response.data.get('refresh'))
        self.assertEqual(response.data['user']['avatar_initials'], 'WR')
        self.assertEqual(response.data['user']['bio'], '')
        self.assertEqual(self.register(username='other', email=EMAIL.upper()).status_code, 400)
        self.assertEqual(self.register(email='other@example.org').status_code, 400)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(self.client.get('/api/auth/user/').status_code, 401)
        self.bearer(response)
        profile = {'bio': 'I write', 'display_name': 'An Nguyen',
                   'avatar_url': 'https://example.org/avatar.png'}
        updated = self.client.patch('/api/auth/user/', {
            **profile, 'role': 'ADMIN', 'email': 'new@example.org', 'is_staff': True,
        }, format='json')
        self.assertEqual(updated.status_code, 200)
        details = self.client.get('/api/auth/user/').data
        for key, value in profile.items():
            self.assertEqual(details[key], value)
        self.assertEqual(details['avatar_initials'], 'AN')
        self.assertEqual(details['role'], UserRole.USER)
        self.assertEqual(details['email'], EMAIL)
        self.assertFalse(User.objects.get().is_staff)

    def test_login_refresh_twice_logout_and_reuse(self):
        self.register()
        self.client.credentials(HTTP_AUTHORIZATION='Bearer stale')
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data.get('refresh'))
        tokens = [response.cookies[COOKIE].value]
        for _ in range(2):
            response = self.post('token/refresh')
            self.assertEqual(response.status_code, 200)
            self.assertNotIn('refresh', response.data)
            self.assertEqual(response.data['user_id'], str(User.objects.get().pk))
            tokens.append(response.cookies[COOKIE].value)
        self.assertEqual(len(set(tokens)), 3)
        self.assertEqual(self.post('logout').status_code, 204)
        self.assertFalse(self.client.cookies[COOKIE].value)
        for token in tokens:
            self.client.cookies[COOKIE] = token
            self.assertEqual(self.post('token/refresh').status_code, 401)
        self.assertEqual(self.post('logout').status_code, 204)

    def test_csrf_enforced_in_browser(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(self.register().status_code, 403)
        token = self.client.get('/api/auth/csrf/').json()['token']
        self.client.credentials(HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN=settings.FRONTEND_URL)
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.post('token/refresh').status_code, 200)
        self.client.credentials()
        self.assertEqual(self.post('token/refresh').status_code, 403)
        self.assertEqual(self.post('logout').status_code, 403)

    def test_password_reset_revokes_old_tokens(self):
        self.bearer(self.register())
        self.assertEqual(self.post('password/reset', {'email': EMAIL}).status_code, 200)
        link = re.search(r'http\S+/reset-password\?\S+', mail.outbox[-1].body).group()
        params = parse_qs(urlsplit(link).query)
        password = 'Updated!!password123'
        body = {'uid': params['uid'][0], 'token': params['token'][0],
                'new_password1': password, 'new_password2': password}
        self.assertEqual(self.post('password/reset/confirm', body).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/user/').status_code, 401)
        self.assertEqual(self.post('token/refresh').status_code, 401)
        self.client.credentials()
        self.assertEqual(self.post('password/reset/confirm', body).status_code, 400)
        self.assertEqual(self.login(password).status_code, 200)

    def test_change_requires_old_password_and_revokes_existing_session(self):
        self.bearer(self.register())
        password = 'Another!!password123'
        body = {'new_password1': password, 'new_password2': password}
        self.assertEqual(self.post('password/change', body).status_code, 400)
        self.assertEqual(self.post('password/change', {**body, 'old_password': PASSWORD}).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/user/').status_code, 401)
        self.assertEqual(self.post('token/refresh').status_code, 401)
        self.assertEqual(self.login(password).status_code, 200)

    def test_password_change_accepts_long_registered_passphrase(self):
        original = PASSWORD * 8
        updated = 'Changed-' + original
        self.bearer(self.register(password1=original, password2=original))
        response = self.post('password/change', {
            'old_password': original, 'new_password1': updated, 'new_password2': updated,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.login(updated).status_code, 200)

    def test_ban_permissions_audit_and_published_posts(self):
        self.bearer(self.register())
        author = User.objects.get()
        post = Post.objects.create(author=author, title='Demo', slug='demo',
                                   content='Post', status=PostStatus.PUBLISHED)
        url = f'/api/moderation/users/{author.pk}/ban/'
        moderator = User.objects.create_user('mod', 'mod@example.org', role=UserRole.MODERATOR)
        admin = User.objects.create_superuser('admin', 'admin@example.org', PASSWORD)
        self.assertEqual(admin.effective_role, UserRole.ADMIN)
        other = APIClient()
        self.assertEqual(other.post(url).status_code, 401)
        for actor in (author, moderator):
            other.force_authenticate(actor)
            self.assertEqual(other.post(url).status_code, 403)
        other.force_authenticate(admin)
        self.assertEqual(other.post(f'/api/moderation/users/{admin.pk}/ban/').status_code, 400)
        for _ in range(2):
            self.assertEqual(other.post(url, {'reason': 'spam'}).status_code, 204)
        log = ModerationLog.objects.get()
        self.assertEqual((log.action, log.actor, log.target_user, log.reason),
                         (ModerationAction.BAN_USER, admin, author, 'spam'))
        author.refresh_from_db()
        self.assertTrue(author.is_banned)
        self.assertIsNotNone(author.banned_at)
        self.assertTrue(Post.objects.filter(pk=post.pk, status=PostStatus.PUBLISHED,
                                            is_deleted=False).exists())
        self.assertEqual(self.client.get('/api/auth/user/').status_code, 401)
        self.assertEqual(self.post('token/refresh').status_code, 401)
        self.assertEqual(self.login().status_code, 400)

    def test_existing_ban_flag_blocks_all_tokens(self):
        self.bearer(self.register())
        User.objects.update(is_banned=True)
        self.assertEqual(self.client.get('/api/auth/user/').status_code, 401)
        self.assertEqual(self.post('token/refresh').status_code, 401)
        self.assertEqual(self.login().status_code, 400)

    @override_settings(ACCOUNT_EMAIL_VERIFICATION='mandatory')
    def test_email_confirmation(self):
        response = self.register()
        self.assertEqual(response.status_code, 201)
        self.assertNotIn('access', response.data)
        self.assertNotIn(COOKIE, response.cookies)
        self.assertEqual(self.login().status_code, 400)
        link = re.search(r'http\S+/verify-email\?\S+', mail.outbox[-1].body).group()
        key = parse_qs(urlsplit(link).query)['key'][0]
        self.assertEqual(self.post('registration/verify-email', {'key': key}).status_code, 200)
        self.assertEqual(self.login().status_code, 200)

    def test_ban_survives_pending_password_update(self):
        author = User.objects.create_user('writer', EMAIL, PASSWORD)
        admin = User.objects.create_superuser('admin', 'admin@example.org', PASSWORD)
        password = 'New-writer-password-314!'
        form = AccountPasswordForm(author, {'new_password1': password, 'new_password2': password})
        self.assertTrue(form.is_valid())
        ban_user(actor=admin, user_id=author.pk, reason='spam')
        form.save()
        author.refresh_from_db()
        self.assertTrue(author.is_banned)
        self.assertFalse(author.is_active)

    def test_banned_admin_cannot_reuse_session_or_stale_authority(self):
        admin = User.objects.create_superuser('admin', 'admin@example.org', PASSWORD)
        target = User.objects.create_user('writer', EMAIL, PASSWORD)
        credentials = {'email': admin.email, 'password': PASSWORD}
        self.assertTrue(self.client.login(**credentials))
        User.objects.filter(pk=admin.pk).update(is_banned=True)
        self.assertEqual(self.client.get('/admin/').status_code, 302)
        self.assertFalse(self.client.login(**credentials))
        with self.assertRaises(PermissionDenied):
            ban_user(actor=admin, user_id=target.pk, reason='stale')
        self.assertFalse(ModerationLog.objects.exists())

    def test_oauth_different_local_origin(self):
        response = self.client.post('/api/auth/oauth/google/start/',
                                    HTTP_ORIGIN='http://127.0.0.1:3000')
        self.assertEqual(response.data, {'continue_at': settings.FRONTEND_URL + '/login'})
        self.assertNotIn('oauth', self.client.session)

    def oauth(self, provider, email, uid):
        start = self.post(f'oauth/{provider}/start')
        params = parse_qs(urlsplit(start.data['url']).query)
        self.assertEqual(params['code_challenge_method'], ['S256'])
        self.assertNotIn('code_verifier', params)
        body = {'code': 'example', 'state': params['state'][0]}
        profile = dict(id=str(uid), login=provider, email=email, name='Test User', verified_email=True)
        emails = [dict(email=email, verified=True, primary=True),
                  dict(email='alias@example.org', verified=False, primary=False)]

        def provider_response(method, url, **kwargs):
            data = emails if url.endswith('/user/emails') else profile
            if method == 'POST':
                self.assertTrue(kwargs['data']['code_verifier'])
                data = {'access_token': 'example'}
            return Mock(ok=True, status_code=200, headers={'content-type': 'application/json'},
                        json=Mock(return_value=data))

        with patch('requests.sessions.Session.request', side_effect=provider_response):
            response = self.post(provider, body)
            self.assertEqual(self.post(provider, body).status_code, 400)
        return response

    def test_oauth_signup_repeat_conflict_and_ban(self):
        self.register()
        for provider in ('google', 'github'):
            email = provider + '@example.org'
            for _ in range(2):
                response = self.oauth(provider, email, 1)
                self.assertEqual(response.status_code, 200, response.data.keys())
                self.assertTrue(response.cookies[COOKIE]['httponly'])
                self.assertFalse(response.data.get('refresh'))
            self.assertEqual(self.oauth(provider, EMAIL, 2).status_code, 400)
            User.objects.filter(email=email).update(is_banned=True)
            self.assertIn(self.oauth(provider, email, 1).status_code, (401, 403))
        self.assertEqual(SocialAccount.objects.count(), 2)
        self.assertEqual(User.objects.count(), 3)

    def test_recovery_only_uses_registered_email(self):
        self.assertEqual(self.oauth('github', EMAIL, 1).status_code, 200)
        alias = 'alias@example.org'
        self.assertFalse(EmailAddress.objects.filter(email=alias).exists())
        # Legacy accounts may still have a secondary address from the provider.
        EmailAddress.objects.create(user=User.objects.get(), email=alias)
        mail.outbox.clear()
        self.assertEqual(self.post('password/reset', {'email': alias}).status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(self.post('password/reset', {'email': EMAIL}).status_code, 200)
        self.assertEqual(mail.outbox[0].to, [EMAIL])

    def test_oauth_missing_wrong_and_mismatched_state(self):
        start = self.post('oauth/google/start')
        state = parse_qs(urlsplit(start.data['url']).query)['state'][0]
        self.assertEqual(self.post('github', {'state': state, 'code': 'demo'}).status_code, 400)
        self.post('oauth/google/start')
        self.assertEqual(self.post('google', {'state': 'bad', 'code': 'demo'}).status_code, 400)
        self.assertEqual(self.post('google', {'access_token': 'bad'}).status_code, 400)

    def test_invalid_callbacks_preserve_latest_oauth_request(self):
        self.post('oauth/google/start')
        previous = self.client.session['oauth']['state']
        self.post('oauth/google/start')
        active = self.client.session['oauth']['state']
        self.assertEqual(self.post('google', ['incorrect body']).status_code, 400)
        self.assertEqual(self.post('google', {'code': 'a', 'state': previous}).status_code, 400)
        self.assertEqual(self.client.session['oauth']['state'], active)
