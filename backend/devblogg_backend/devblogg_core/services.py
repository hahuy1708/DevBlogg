from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError, NotFound

from devblogg_auth.models import User, UserRole
from .models import ModerationAction, ModerationLog


@transaction.atomic
def ban_user(*, actor, user_id, reason):
    if actor.effective_role != UserRole.ADMIN or actor.is_banned or not actor.is_active:
        raise PermissionDenied()
    if actor.pk == user_id:
        raise ValidationError("You cannot ban yourself.")
    try:
        target = User.objects.select_for_update().get(pk=user_id)
    except User.DoesNotExist as exc:
        raise NotFound("Account not found.") from exc
    if target.is_superuser and not actor.is_superuser:
        raise PermissionDenied("Only a superuser can ban a superuser.")
    if not target.is_banned:
        target.is_banned = True
        target.is_active = False
        target.banned_at = timezone.now()
        target.save(update_fields=['is_banned', 'is_active', 'banned_at', 'updated_at'])
        ModerationLog.objects.create(
            action=ModerationAction.BAN_USER, actor=actor, target_user=target, reason=reason,
        )
    return target
