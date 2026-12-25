from rest_framework.permissions import BasePermission

from devblogg_auth.models import UserRole


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.effective_role == UserRole.ADMIN


class IsModeratorOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.effective_role in (
            UserRole.MODERATOR, UserRole.ADMIN,
        )
