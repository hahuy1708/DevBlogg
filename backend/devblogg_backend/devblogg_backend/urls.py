"""
URL configuration for devblogg_backend project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from devblogg_auth import views as auth
from devblogg_core.views import BanUserView
from dj_rest_auth import views as account
from rest_framework_simplejwt.views import TokenVerifyView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


urlpatterns = [
    path('admin/', admin.site.urls),

    path('api/auth/csrf/', auth.CsrfToken.as_view()),
    path('api/auth/register/', auth.Signup.as_view(), name='rest_register'),
    path('api/auth/registration/', auth.Signup.as_view()),
    path('api/auth/registration/', include('dj_rest_auth.registration.urls')),
    path('api/auth/login/', auth.Login.as_view(), name='rest_login'),
    path('api/auth/logout/', auth.Logout.as_view(), name='rest_logout'),
    path('api/auth/token/refresh/', auth.Refresh.as_view(), name='token_refresh'),
    path('api/auth/token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    path('api/auth/user/', account.UserDetailsView.as_view(), name='rest_user_details'),
    path('api/auth/password/change/', account.PasswordChangeView.as_view()),
    path('api/auth/password/reset/', account.PasswordResetView.as_view()),
    path('api/auth/password/reset/confirm/', account.PasswordResetConfirmView.as_view()),
    path('api/auth/oauth/<str:provider>/start/', auth.OAuthStart.as_view()),
    path('api/auth/google/', auth.GoogleLogin.as_view(), name='google_login'),
    path('api/auth/github/', auth.GitHubLogin.as_view(), name='github_login'),
    path('api/moderation/users/<uuid:user_id>/ban/', BanUserView.as_view(), name='ban_user'),
    path('api/', include('devblogg_core.urls')),

    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),

]
