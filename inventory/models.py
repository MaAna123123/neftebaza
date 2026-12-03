"""Модели складского учёта и правила пересчёта остатков.

Менять при изменении набора таблиц, полей или проверок объёма.
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum
from django.urls import reverse
from django.utils import timezone

# Модель описывает таблицу inventory_product в базе данных.
class Product(models.Model):
    """Нефтепродукт: бензин, дизтопливо, масло и т.п."""

    class Category(models.TextChoices):
        PETROL = "petrol", "Бензин"
        DIESEL = "diesel", "Дизельное топливо"
        GAS = "gas", "СУГ (газ)"
        OIL = "oil", "Масло"
        OTHER = "other", "Прочее"

    name = models.CharField("Наименование", max_length=120, unique=True)
    code = models.CharField("Код", max_length=20, unique=True)
    category = models.CharField(
        "Категория", max_length=20, choices=Category.choices, default=Category.PETROL
    )
    density = models.DecimalField(
        "Плотность, кг/м³",
        max_digits=7,
        decimal_places=2,
        default=Decimal("750.00"),
        validators=[MinValueValidator(Decimal("1"))],
    )
    price = models.DecimalField(
        "Цена, ₽/л",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    min_stock = models.DecimalField(
        "Неснижаемый запас, л",
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    is_active = models.BooleanField("Активен", default=True)
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "Нефтепродукт"
        verbose_name_plural = "Нефтепродукты"
        ordering = ("name",)

    def __str__(self):
        return f"{self.name} ({self.code})"

    def get_absolute_url(self):
        return reverse("inventory:product_list")

    @property
    def badge_class(self) -> str:
        """CSS-класс бейджа для категории продукта."""
        return {
            self.Category.PETROL: "badge-blue",
            self.Category.DIESEL: "badge-amber",
            self.Category.GAS: "badge-green",
            self.Category.OIL: "badge",
            self.Category.OTHER: "badge",
        }.get(self.category, "badge")

    @property
    def stock(self) -> Decimal:
        """Суммарный остаток по всем резервуарам."""
        agg = self.tanks.aggregate(
            income=Sum("operations__quantity", filter=Q(operations__kind=Operation.Kind.INCOME)),
            outcome=Sum("operations__quantity", filter=Q(operations__kind=Operation.Kind.OUTCOME)),
            writeoff=Sum("operations__quantity", filter=Q(operations__kind=Operation.Kind.WRITEOFF)),
        )
        return _balance(agg)

    @property
    def is_below_min(self) -> bool:
        return self.stock < self.min_stock


class Tank(models.Model):
    """Резервуар (ёмкость) для хранения нефтепродукта."""

    class Status(models.TextChoices):
        ACTIVE = "active", "В работе"
        REPAIR = "repair", "Ремонт"
        RESERVE = "reserve", "Резерв"

    number = models.CharField("Номер резервуара", max_length=20, unique=True)
    name = models.CharField("Наименование", max_length=120, blank=True)
    # Один продукт может храниться в нескольких резервуарах. PROTECT не даёт
    # удалить продукт, пока к нему привязан хотя бы один резервуар.
    product = models.ForeignKey(
        Product,
        verbose_name="Нефтепродукт",
        on_delete=models.PROTECT,
        related_name="tanks",
        null=True,
        blank=True,
    )
    capacity = models.DecimalField(
        "Объём, л",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("1"))],
    )
    # Производное значение: пересчитывается по операциям в recalculate(),
    # поэтому ручная правка будет перезаписана при следующей операции.
    current_volume = models.DecimalField(
        "Текущий объём, л", max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    location = models.CharField("Расположение", max_length=150, blank=True)
    status = models.CharField(
        "Статус", max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "Резервуар"
        verbose_name_plural = "Резервуары"
        ordering = ("number",)

    def __str__(self):
        return f"Резервуар №{self.number}"

    def get_absolute_url(self):
        return reverse("inventory:tank_list")

    def recalculate(self, save=True) -> Decimal:
        """Считает остаток по журналу: приход − отпуск − списание.

        Вызывается после сохранения и удаления операции, чтобы current_volume
        совпадал с суммой операций.
        """
        agg = self.operations.aggregate(
            income=Sum("quantity", filter=Q(kind=Operation.Kind.INCOME)),
            outcome=Sum("quantity", filter=Q(kind=Operation.Kind.OUTCOME)),
            writeoff=Sum("quantity", filter=Q(kind=Operation.Kind.WRITEOFF)),
        )
        volume = _balance(agg)
        if volume < 0:
            volume = Decimal("0.00")
        if save and self.pk:
            self.current_volume = volume
            type(self).objects.filter(pk=self.pk).update(current_volume=volume)
        return volume

    @property
    def free_space(self) -> Decimal:
        return max(self.capacity - self.current_volume, Decimal("0.00"))

    @property
    def fill_percent(self) -> int:
        if not self.capacity:
            return 0
        return min(int(self.current_volume * 100 / self.capacity), 100)

    @property
    def fill_level(self) -> str:
        """Класс для полосы заполнения: normal / warning / danger."""
        if self.fill_percent >= 90:
            return "danger"
        if self.fill_percent >= 70:
            return "warning"
        return "normal"


def _balance(agg: dict) -> Decimal:
    """Приход − отпуск − списание."""
    zero = Decimal("0.00")
    income = agg.get("income") or zero
    outcome = agg.get("outcome") or zero
    writeoff = agg.get("writeoff") or zero
    return income - outcome - writeoff


class Counterparty(models.Model):
    """Контрагент: поставщик топлива или покупатель."""

    class Kind(models.TextChoices):
        SUPPLIER = "supplier", "Поставщик"
        CUSTOMER = "customer", "Покупатель"
        BOTH = "both", "Поставщик и покупатель"

    name = models.CharField("Наименование", max_length=200, unique=True)
    kind = models.CharField(
        "Тип", max_length=20, choices=Kind.choices, default=Kind.SUPPLIER
    )
    inn = models.CharField("ИНН", max_length=12, blank=True)
    contact_person = models.CharField("Контактное лицо", max_length=120, blank=True)
    phone = models.CharField("Телефон", max_length=30, blank=True)
    is_active = models.BooleanField("Активен", default=True)
    created_at = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "Контрагент"
        verbose_name_plural = "Контрагенты"
        ordering = ("name",)

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("inventory:counterparty_list")


class Operation(models.Model):
    """Движение нефтепродукта: приход, отпуск или списание."""

    class Kind(models.TextChoices):
        INCOME = "income", "Приход"
        OUTCOME = "outcome", "Отпуск"
        WRITEOFF = "writeoff", "Списание"

    PREFIXES = {
        "income": "ПРХ",
        "outcome": "ОТП",
        "writeoff": "СПС",
    }

    number = models.CharField("Номер документа", max_length=40, blank=True)
    kind = models.CharField(
        "Тип операции", max_length=20, choices=Kind.choices, default=Kind.INCOME
    )
    # Операция относится к одному резервуару. PROTECT сохраняет журнал:
    # резервуар с операциями удалить нельзя, пока операции не удалены.
    tank = models.ForeignKey(
        Tank, verbose_name="Резервуар", on_delete=models.PROTECT, related_name="operations"
    )
    # Продукт хранится в операции для отчётов и должен совпадать с продуктом
    # резервуара. PROTECT защищает историю от удаления продукта.
    product = models.ForeignKey(
        Product,
        verbose_name="Нефтепродукт",
        on_delete=models.PROTECT,
        related_name="operations",
    )
    # Контрагент необязателен. SET_NULL сохраняет операцию, если контрагента
    # удалили из справочника.
    counterparty = models.ForeignKey(
        Counterparty,
        verbose_name="Контрагент",
        on_delete=models.SET_NULL,
        related_name="operations",
        null=True,
        blank=True,
    )
    quantity = models.DecimalField(
        "Количество, л",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    price = models.DecimalField(
        "Цена, ₽/л",
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    operation_date = models.DateField("Дата операции", default=timezone.localdate)
    comment = models.TextField("Примечание", blank=True)
    # Пользователь может быть удалён без потери операций: SET_NULL оставляет
    # запись в журнале с пустым автором.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Создал",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="operations",
    )
    created_at = models.DateTimeField("Создана", auto_now_add=True)

    class Meta:
        verbose_name = "Операция"
        verbose_name_plural = "Операции"
        ordering = ("-operation_date", "-id")
        indexes = [models.Index(fields=["operation_date", "kind"])]

    def __str__(self):
        return f"{self.get_kind_display()} №{self.number or self.pk}"

    def get_absolute_url(self):
        return reverse("inventory:operation_list")

    # --- Бизнес-логика -----------------------------------------------------
    @property
    def amount(self) -> Decimal:
        return (self.quantity or Decimal("0")) * (self.price or Decimal("0"))

    @property
    def is_income(self) -> bool:
        return self.kind == self.Kind.INCOME

    def _stock_excluding_self(self) -> Decimal:
        """Остаток в резервуаре без учёта этой операции (для корректного edit)."""
        ops = self.tank.operations.all()
        if self.pk:
            ops = ops.exclude(pk=self.pk)
        return _balance(
            ops.aggregate(
                income=Sum("quantity", filter=Q(kind=self.Kind.INCOME)),
                outcome=Sum("quantity", filter=Q(kind=self.Kind.OUTCOME)),
                writeoff=Sum("quantity", filter=Q(kind=self.Kind.WRITEOFF)),
            )
        )

    def clean(self):
        """Проверки объёма: приход — по свободному месту, расход — по остатку."""
        super().clean()
        # Продукт операции берётся из резервуара, иначе отчёты разойдутся с
        # фактическим содержимым резервуара.
        if self.tank_id and not self.product_id:
            self.product = self.tank.product
        if not self.product_id:
            raise ValidationError(
                {"tank": "Резервуару не назначен нефтепродукт — сначала укажите его в карточке резервуара."}
            )
        if self.tank_id and self.tank.product_id and self.tank.product_id != self.product_id:
            raise ValidationError({"tank": "В резервуаре хранится другой нефтепродукт."})
        if not self.quantity:
            return
        # Приход ограничен свободной ёмкостью, отпуск и списание — остатком.
        if self.kind == self.Kind.INCOME:
            free = self.tank.capacity - self._stock_excluding_self()
            if self.quantity > free:
                raise ValidationError(
                    {"quantity": f"Не хватает места: свободно {free:.2f} л, "
                                 f"а вводится {self.quantity:.2f} л."}
                )
        else:
            stock = self._stock_excluding_self()
            if self.quantity > stock:
                raise ValidationError(
                    {"quantity": f"Недостаточно топлива: в резервуаре {stock:.2f} л."}
                )

    def _generate_number(self) -> str:
        """Номер документа: префикс типа, дата и сквозной номер за день."""
        prefix = self.PREFIXES.get(self.kind, "ОПР")
        date = self.operation_date or timezone.localdate()
        pattern = f"{prefix}-{date:%Y%m%d}-"
        last = (
            Operation.objects.filter(number__startswith=pattern)
            .order_by("-number")
            .values_list("number", flat=True)
            .first()
        )
        seq = 1
        if last:
            try:
                seq = int(last.rsplit("-", 1)[1]) + 1
            except (IndexError, ValueError):
                seq = Operation.objects.filter(number__startswith=pattern).count() + 1
        return f"{pattern}{seq:04d}"

    def save(self, *args, **kwargs):
        # Продукт и номер не вводятся вручную: первый берётся из резервуара,
        # второй формируется по типу и дате операции.
        if self.tank_id:
            self.product = self.tank.product
        if not self.number:
            self.number = self._generate_number()
        super().save(*args, **kwargs)
        # Остаток резервуара зависит от журнала, поэтому пересчитывается сразу.
        self.tank.recalculate()

    def delete(self, *args, **kwargs):
        tank = self.tank
        result = super().delete(*args, **kwargs)
        # Удаление операции тоже меняет остаток резервуара.
        tank.recalculate()
        return result
