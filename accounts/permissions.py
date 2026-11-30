"""Проверка прав по роли пользователя."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import Profile


def get_role(user):
    """Роль пользователя или None для анонимов."""
    if not user.is_authenticated:
        return None
    profile, _ = Profile.objects.get_or_create(user=user)
    if user.is_superuser:
        return Profile.Role.ADMIN
    return profile.role


def can_edit(user) -> bool:
    return get_role(user) in (Profile.Role.ADMIN, Profile.Role.OPERATOR)


def can_delete(user) -> bool:
    return get_role(user) == Profile.Role.ADMIN


def role_required(*roles):
    """Декоратор: доступ только для указанных ролей (админ всегда допущен)."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            role = get_role(request.user)
            if role not in roles and role != Profile.Role.ADMIN:
                raise PermissionDenied("Недостаточно прав для этого действия.")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


editor_required = role_required(Profile.Role.ADMIN, Profile.Role.OPERATOR)
admin_required = role_required(Profile.Role.ADMIN)
