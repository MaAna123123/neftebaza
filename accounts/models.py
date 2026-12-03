"""Профиль пользователя: роль, должность, телефон и права из роли.

Менять при изменении набора ролей или правил доступа.
"""
from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

# Таблица accounts_profile.
# Хранит дополнительные данные и роль пользователя.
class Profile(models.Model):
    """Дополнительные данные пользователя: роль, должность, телефон."""
# Разрешённые роли пользователя
    class Role(models.TextChoices):
        ADMIN = "admin", "Администратор"
        OPERATOR = "operator", "Оператор"
        AUDITOR = "auditor", "Наблюдатель"

    # У одного пользователя один профиль. CASCADE удаляет профиль вместе с
    # учётной записью: без пользователя роль не имеет смысла.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="Пользователь",
    )
    role = models.CharField(
        "Роль", max_length=20, choices=Role.choices, default=Role.AUDITOR
    )
    position = models.CharField("Должность", max_length=120, blank=True)
    phone = models.CharField("Телефон", max_length=30, blank=True)
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "Профиль"
        verbose_name_plural = "Профили"

    def __str__(self):
        return f"{self.user.get_username()} ({self.get_role_display()})"

    # Права, вычисляемые из роли 
    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN or self.user.is_superuser

    @property
    def can_edit(self) -> bool:
        """Может создавать и изменять записи (приход/расход, справочники)."""
        return self.is_admin_role or self.role == self.Role.OPERATOR

    @property
    def can_delete(self) -> bool:
        """Удаление доступно только администратору."""
        return self.is_admin_role


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_profile(sender, instance, created, **kwargs):
    """Каждому пользователю — профиль; суперпользователь сразу администратор."""
    profile, _ = Profile.objects.get_or_create(user=instance)
    if instance.is_superuser and profile.role != Profile.Role.ADMIN:
        profile.role = Profile.Role.ADMIN
        profile.save(update_fields=["role"])
