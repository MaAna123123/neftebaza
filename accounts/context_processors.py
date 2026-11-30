"""Контекст-процессор: роль текущего пользователя доступна во всех шаблонах."""
from .models import Profile


def current_profile(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"role": None, "can_edit": False, "can_delete": False}

    profile, _ = Profile.objects.get_or_create(user=user)
    role = Profile.Role.ADMIN if user.is_superuser else profile.role
    return {
        "role": role,
        "role_display": dict(Profile.Role.choices).get(role, ""),
        "profile": profile,
        "can_edit": role in (Profile.Role.ADMIN, Profile.Role.OPERATOR),
        "can_delete": role == Profile.Role.ADMIN,
    }
