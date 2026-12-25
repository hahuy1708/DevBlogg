# devblogg_auth/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _
from devblogg_common.models import BaseModel

class UserRole(models.TextChoices):
    USER = 'USER', _('User')
    MODERATOR = 'MODERATOR', _('Moderator')
    ADMIN = 'ADMIN', _('Admin')

class User(AbstractUser, BaseModel):
    """
    Custom User Model.
    Mapping Rule 1.A:
    - Email & Username unique.
    - Default Role = USER.
    """
    email = models.EmailField(_('email address'), unique=True)
    display_name = models.CharField(max_length=100, blank=True, default='')
    
    bio = models.TextField(max_length=500, blank=True, default='')
    
    # Avatar logic sinh tự động sẽ nằm ở Service, trường này chỉ lưu URL
    avatar_url = models.URLField(max_length=1024, blank=True, null=True)

    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.USER,
        db_index=True
    )

    is_banned = models.BooleanField(default=False, db_index=True)
    banned_at = models.DateTimeField(null=True, blank=True)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    @property
    def effective_role(self):
        return UserRole.ADMIN if self.is_superuser else self.role

    @property
    def avatar_initials(self) -> str:
        parts = (self.display_name.strip() or self.get_full_name() or self.username).split()
        if len(parts) > 1:
            return (parts[0][0] + parts[-1][0]).upper()
        return parts[0][:2].upper() if parts else '?'

    class Meta:
        db_table = 'users'
        indexes = [
            models.Index(fields=['email', 'username']),
        ]

    def __str__(self):
        return self.email
