"""Формы авторизации, регистрации и профиля."""
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Profile


class StyledFormMixin:
    """Проставляет CSS-классы виджетам, чтобы шаблоны оставались простыми."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")
            if isinstance(widget, forms.DateInput):
                widget.input_type = "date"
                widget.format = "%Y-%m-%d"
            if isinstance(widget, forms.Textarea):
                widget.attrs.setdefault("rows", 3)
            if field.required:
                widget.attrs.setdefault("required", "required")


class LoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(
        label="Логин",
        widget=forms.TextInput(attrs={"autofocus": True, "placeholder": "operator"}),
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"placeholder": "••••••••"}),
    )
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Неверный логин или пароль. Проверьте раскладку и Caps Lock.",
    }


class RegisterForm(StyledFormMixin, UserCreationForm):
    """Регистрация. Роль «Администратор» может назначить только админ в панели."""

    ROLE_CHOICES = (
        (Profile.Role.OPERATOR, "Оператор — приход/расход и справочники"),
        (Profile.Role.AUDITOR, "Наблюдатель — только просмотр отчётов"),
    )

    first_name = forms.CharField(label="Имя", max_length=60)
    last_name = forms.CharField(label="Фамилия", max_length=60)
    email = forms.EmailField(label="E-mail")
    role = forms.ChoiceField(
        label="Роль", choices=ROLE_CHOICES, initial=Profile.Role.OPERATOR
    )
    position = forms.CharField(label="Должность", max_length=120, required=False)

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email")
        labels = {"username": "Логин"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].help_text = "Латиница, цифры и символы @/./+/-/_"
        self.fields["password1"].help_text = "Не менее 6 символов, не только цифры"

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        if commit:
            user.save()
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.role = self.cleaned_data["role"]
            profile.position = self.cleaned_data["position"]
            profile.save()
        return user


class ProfileForm(StyledFormMixin, forms.ModelForm):
    """Редактирование собственных данных (роль меняет только администратор)."""

    email = forms.EmailField(label="E-mail", required=False)

    class Meta:
        model = Profile
        fields = ("position", "phone")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user or (self.instance.user if self.instance.pk else None)
        if self.user:
            self.fields["email"].initial = self.user.email

    def save(self, commit=True):
        profile = super().save(commit=commit)
        if commit and self.user and "email" in self.cleaned_data:
            self.user.email = self.cleaned_data["email"]
            self.user.save(update_fields=["email"])
        return profile
