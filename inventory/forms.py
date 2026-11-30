"""Формы приложения: справочники, операции, фильтры отчётов."""
from datetime import timedelta

from django import forms
from django.utils import timezone

from accounts.forms import StyledFormMixin

from .models import Counterparty, Operation, Product, Tank


class ProductForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = ("name", "code", "category", "density", "price", "min_stock", "is_active")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Бензин АИ-95"}),
            "code": forms.TextInput(attrs={"placeholder": "AI95"}),
        }


class TankForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Tank
        fields = ("number", "name", "product", "capacity", "location", "status")
        widgets = {
            "number": forms.TextInput(attrs={"placeholder": "12"}),
            "name": forms.TextInput(attrs={"placeholder": "РВС-12"}),
            "location": forms.TextInput(attrs={"placeholder": "Площадка №2"}),
        }

    def clean(self):
        cleaned = super().clean()
        product = cleaned.get("product")
        # Нельзя сменить продукт в заполненном резервуаре — сначала слить остаток.
        if (
            self.instance.pk
            and product
            and self.instance.product_id
            and product.pk != self.instance.product_id
            and self.instance.current_volume > 0
        ):
            raise forms.ValidationError(
                "В резервуаре есть остаток — сменить нефтепродукт нельзя. "
                "Сначала оформите отпуск или списание."
            )
        return cleaned


class CounterpartyForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Counterparty
        fields = ("name", "kind", "inn", "contact_person", "phone", "is_active")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "ООО «Нефтесбыт»"}),
            "inn": forms.TextInput(attrs={"placeholder": "7701234567", "maxlength": 12}),
        }


class OperationForm(StyledFormMixin, forms.ModelForm):
    """Операция движения топлива. Нефтепродукт определяется резервуаром."""

    class Meta:
        model = Operation
        fields = ("kind", "tank", "counterparty", "quantity", "price",
                  "operation_date", "comment")
        widgets = {
            "quantity": forms.NumberInput(attrs={"step": "0.01", "min": "0.01",
                                                 "placeholder": "0.00"}),
            "price": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
            "comment": forms.Textarea(attrs={"rows": 2,
                                             "placeholder": "Основание: ТТН, договор…"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tank"].queryset = (
            Tank.objects.filter(status=Tank.Status.ACTIVE, product__isnull=False)
            .select_related("product")
        )
        self.fields["tank"].empty_label = "— выберите резервуар —"
        self.fields["operation_date"].initial = timezone.localdate()
        self.fields["counterparty"].queryset = Counterparty.objects.filter(is_active=True)
        self.fields["counterparty"].empty_label = "— без контрагента —"
        self.fields["counterparty"].help_text = (
            "Приход — поставщик, отпуск — покупатель. Поле необязательное."
        )

    def save(self, commit=True):
        operation = super().save(commit=False)
        if operation.tank_id:
            operation.product = operation.tank.product
        if commit:
            operation.save()
        return operation


class OperationFilterForm(StyledFormMixin, forms.Form):
    """Фильтр журнала операций (GET-форма)."""

    q = forms.CharField(label="Поиск", required=False,
                        widget=forms.TextInput(attrs={"placeholder": "номер, контрагент, примечание"}))
    kind = forms.ChoiceField(label="Тип", required=False,
                             choices=[("", "Все типы"), *Operation.Kind.choices])
    product = forms.ModelChoiceField(label="Нефтепродукт", required=False,
                                     queryset=Product.objects.all(), empty_label="Все продукты")
    date_from = forms.DateField(label="С даты", required=False,
                                widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(label="По дату", required=False,
                              widget=forms.DateInput(attrs={"type": "date"}))


class PeriodForm(StyledFormMixin, forms.Form):
    """Период для отчёта о движении."""

    date_from = forms.DateField(label="С даты", required=False,
                                widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(label="По дату", required=False,
                              widget=forms.DateInput(attrs={"type": "date"}))
    product = forms.ModelChoiceField(label="Нефтепродукт", required=False,
                                     queryset=Product.objects.all(),
                                     empty_label="Все продукты")

    def clean(self):
        cleaned = super().clean()
        date_from = cleaned.get("date_from")
        date_to = cleaned.get("date_to")
        if date_from and date_to and date_from > date_to:
            raise forms.ValidationError("Дата начала не может быть позже даты окончания.")
        return cleaned

    def period(self):
        """Возвращает (начало, конец) с подстановкой значений по умолчанию."""
        today = timezone.localdate()
        date_from = self.cleaned_data.get("date_from") or today - timedelta(days=29)
        date_to = self.cleaned_data.get("date_to") or today
        return date_from, date_to
