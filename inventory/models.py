"""Модели складского учёта и правила пересчёта остатков.

Здесь описаны таблицы базы данных, связи между ними и правила работы
с остатками нефтепродуктов.
"""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum
from django.urls import reverse
from django.utils import timezone


# Таблица inventory_product.
# Хранит виды нефтепродуктов, их цены и минимальные остатки.
class Product(models.Model):
    """Нефтепродукт: бензин, дизтопливо, масло и другое."""

    class Category(models.TextChoices):
        PETROL = "petrol", "Бензин"
        DIESEL = "diesel", "Дизельное топливо"
        GAS = "gas", "СУГ (газ)"
        OIL = "oil", "Масло"
        OTHER = "other", "Прочее"

    # Поля модели становятся столбцами таблицы inventory_product
    # после выполнения миграций.
    name = models.CharField(
        "Наименование",
        max_length=120,
        unique=True,
    )
    code = models.CharField(
        "Код",
        max_length=20,
        unique=True,
    )
    category = models.CharField(
        "Категория",
        max_length=20,
        choices=Category.choices,
        default=Category.PETROL,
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
    is_active = models.BooleanField(
        "Активен",
        default=True,
    )
    created_at = models.DateTimeField(
        "Создан",
        auto_now_add=True,
    )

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
        """Возвращает CSS-класс категории продукта."""

        return {
            self.Category.PETROL: "badge-blue",
            self.Category.DIESEL: "badge-amber",
            self.Category.GAS: "badge-green",
            self.Category.OIL: "badge",
            self.Category.OTHER: "badge",
        }.get(self.category, "badge")

    @property
    def stock(self) -> Decimal:
        """Возвращает общий остаток продукта во всех резервуарах."""

        # Чтение из БД. Общий остаток продукта
        # Django находит все резервуары этого продукта, затем связанные
        # с ними операции и считает суммы прихода, отпуска и списания.
        agg = self.tanks.aggregate(
            income=Sum(
                "operations__quantity",
                filter=Q(operations__kind=Operation.Kind.INCOME),
            ),
            outcome=Sum(
                "operations__quantity",
                filter=Q(operations__kind=Operation.Kind.OUTCOME),
            ),
            writeoff=Sum(
                "operations__quantity",
                filter=Q(operations__kind=Operation.Kind.WRITEOFF),
            ),
        )

        return _balance(agg)

    @property
    def is_below_min(self) -> bool:
        """Проверяет, находится ли остаток ниже установленного минимума."""

        return self.stock < self.min_stock


# Таблица inventory_tank.
# Хранит резервуары, их вместимость и текущий остаток.
class Tank(models.Model):
    """Резервуар для хранения нефтепродукта."""

    class Status(models.TextChoices):
        ACTIVE = "active", "В работе"
        REPAIR = "repair", "Ремонт"
        RESERVE = "reserve", "Резерв"

    number = models.CharField(
        "Номер резервуара",
        max_length=20,
        unique=True,
    )
    name = models.CharField(
        "Наименование",
        max_length=120,
        blank=True,
    )

    # Связь таблиц:
    # Product 1 ─────── * Tank
    #
    # В таблице inventory_tank создаётся столбец product_id.
    # В нём хранится ID продукта из таблицы inventory_product.
    # Один нефтепродукт может храниться в нескольких резервуарах, но каждый резервуар связан только с одним нефтепродуктом.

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

    # Это поле не вводится вручную.
    # Оно пересчитывается по журналу операций.
    current_volume = models.DecimalField(
        "Текущий объём, л",
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    location = models.CharField(
        "Расположение",
        max_length=150,
        blank=True,
    )
    status = models.CharField(
        "Статус",
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(
        "Создан",
        auto_now_add=True,
    )

    class Meta:
        verbose_name = "Резервуар"
        verbose_name_plural = "Резервуары"
        ordering = ("number",)

    def __str__(self):
        return f"Резервуар №{self.number}"

    def get_absolute_url(self):
        return reverse("inventory:tank_list")

    def recalculate(self, save=True) -> Decimal:
        """Пересчитывает остаток по журналу операций."""

        # Чтение из БД.
        # self.operations содержит все операции, связанные с резервуаром
        # через поле Operation.tank.
        agg = self.operations.aggregate(
            income=Sum(
                "quantity",
                filter=Q(kind=Operation.Kind.INCOME),
            ),
            outcome=Sum(
                "quantity",
                filter=Q(kind=Operation.Kind.OUTCOME),
            ),
            writeoff=Sum(
                "quantity",
                filter=Q(kind=Operation.Kind.WRITEOFF),
            ),
        )

        # Остаток = приход − отпуск − списание.
        volume = _balance(agg)

        # Отрицательный остаток в резервуаре не допускается.
        if volume < 0:
            volume = Decimal("0.00")

        if save and self.pk:
            self.current_volume = volume

            # Обновление записи в БД.
            # filter(pk=self.pk) находит резервуар по его ID.
            # update изменяет столбец current_volume.
            type(self).objects.filter(pk=self.pk).update(
                current_volume=volume
            )

        return volume

    @property
    def free_space(self) -> Decimal:
        """Возвращает свободный объём резервуара."""

        return max(
            self.capacity - self.current_volume,
            Decimal("0.00"),
        )

    @property
    def fill_percent(self) -> int:
        """Возвращает процент заполнения резервуара."""

        if not self.capacity:
            return 0

        return min(
            int(self.current_volume * 100 / self.capacity),
            100,
        )

    @property
    def fill_level(self) -> str:
        """Возвращает уровень заполнения для оформления интерфейса."""

        if self.fill_percent >= 90:
            return "danger"

        if self.fill_percent >= 70:
            return "warning"

        return "normal"


def _balance(agg: dict) -> Decimal:
    """Рассчитывает остаток: приход − отпуск − списание."""

    zero = Decimal("0.00")

    income = agg.get("income") or zero
    outcome = agg.get("outcome") or zero
    writeoff = agg.get("writeoff") or zero

    return income - outcome - writeoff


# Таблица inventory_counterparty.
# Хранит поставщиков и покупателей нефтепродуктов.
class Counterparty(models.Model):
    """Поставщик, покупатель или организация обоих типов."""

    class Kind(models.TextChoices):
        SUPPLIER = "supplier", "Поставщик"
        CUSTOMER = "customer", "Покупатель"
        BOTH = "both", "Поставщик и покупатель"

    name = models.CharField(
        "Наименование",
        max_length=200,
        unique=True,
    )
    kind = models.CharField(
        "Тип",
        max_length=20,
        choices=Kind.choices,
        default=Kind.SUPPLIER,
    )
    inn = models.CharField(
        "ИНН",
        max_length=12,
        blank=True,
    )
    contact_person = models.CharField(
        "Контактное лицо",
        max_length=120,
        blank=True,
    )
    phone = models.CharField(
        "Телефон",
        max_length=30,
        blank=True,
    )
    is_active = models.BooleanField(
        "Активен",
        default=True,
    )
    created_at = models.DateTimeField(
        "Создан",
        auto_now_add=True,
    )

    class Meta:
        verbose_name = "Контрагент"
        verbose_name_plural = "Контрагенты"
        ordering = ("name",)

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("inventory:counterparty_list")


# Таблица inventory_operation.
# Хранит приход, отпуск и списание нефтепродуктов.
class Operation(models.Model):
    """Операция движения нефтепродукта."""

    class Kind(models.TextChoices):
        INCOME = "income", "Приход"
        OUTCOME = "outcome", "Отпуск"
        WRITEOFF = "writeoff", "Списание"

    PREFIXES = {
        "income": "ПРХ",
        "outcome": "ОТП",
        "writeoff": "СПС",
    }

    number = models.CharField(
        "Номер документа",
        max_length=40,
        blank=True,
    )
    kind = models.CharField(
        "Тип операции",
        max_length=20,
        choices=Kind.choices,
        default=Kind.INCOME,
    )

    # Связь таблиц:
    # Tank 1 ─────── * Operation
    #
    # В inventory_operation создаётся столбец tank_id.
    # Один резервуар может иметь много операций, но каждая операция относится только к одному резервуару
    tank = models.ForeignKey(
        Tank,
        verbose_name="Резервуар",
        on_delete=models.PROTECT,
        related_name="operations",
    )

    # Связь таблиц:
    # Product 1 ─────── * Operation
    #
    # Один нефтепродукт может участвовать во многих операциях
    # Каждая операция относится только к одному нефтепродукту
    product = models.ForeignKey(
        Product,
        verbose_name="Нефтепродукт",
        on_delete=models.PROTECT,
        related_name="operations",
    )

    # Связь таблиц:
    # Counterparty 1 ─────── * Operation
    #
    # В inventory_operation создаётся столбец counterparty_id.
    # Один контрагент может участвовать во многих операциях
    # Каждая операция связана максимум с одним контрагентом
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
    operation_date = models.DateField(
        "Дата операции",
        default=timezone.localdate,
    )
    comment = models.TextField(
        "Примечание",
        blank=True,
    )

    # Связь со стандартной таблицей пользователей Django.
    # В inventory_operation создаётся столбец created_by_id.
    #
    # SET_NULL позволяет сохранить операцию после удаления пользователя.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Создал",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="operations",
    )

    created_at = models.DateTimeField(
        "Создана",
        auto_now_add=True,
    )

    class Meta:
        verbose_name = "Операция"
        verbose_name_plural = "Операции"
        ordering = ("-operation_date", "-id")

        # Индекс ускоряет поиск операций по дате и типу.
        indexes = [
            models.Index(fields=["operation_date", "kind"]),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} №{self.number or self.pk}"

    def get_absolute_url(self):
        return reverse("inventory:operation_list")

    @property
    def amount(self) -> Decimal:
        """Возвращает стоимость операции."""

        return (
            (self.quantity or Decimal("0"))
            * (self.price or Decimal("0"))
        )

    @property
    def is_income(self) -> bool:
        """Проверяет, является ли операция приходом."""

        return self.kind == self.Kind.INCOME

    def _stock_excluding_self(self) -> Decimal:
        """Считает остаток без учёта редактируемой операции."""

        # Формирование запроса к БД.
        # Получаем все операции выбранного резервуара.
        ops = self.tank.operations.all()

        if self.pk:
            # Если операция уже существует, исключаем её из запроса.
            # Это нужно, чтобы при редактировании количество не учитывалось
            # одновременно в старом и новом значении.
            ops = ops.exclude(pk=self.pk)

        # Выполнение запроса к БД.
        # aggregate возвращает суммы прихода, отпуска и списания.
        agg = ops.aggregate(
            income=Sum(
                "quantity",
                filter=Q(kind=self.Kind.INCOME),
            ),
            outcome=Sum(
                "quantity",
                filter=Q(kind=self.Kind.OUTCOME),
            ),
            writeoff=Sum(
                "quantity",
                filter=Q(kind=self.Kind.WRITEOFF),
            ),
        )

        return _balance(agg)

    def clean(self):
        """Проверяет продукт, вместимость и доступный остаток."""

        super().clean()

        # Продукт операции берётся из резервуара.
        # Это не позволяет записать в операцию другой нефтепродукт.
        if self.tank_id and not self.product_id:
            self.product = self.tank.product

        if not self.product_id:
            raise ValidationError(
                {
                    "tank": (
                        "Резервуару не назначен нефтепродукт — "
                        "сначала укажите его в карточке резервуара."
                    )
                }
            )

        if (
            self.tank_id
            and self.tank.product_id
            and self.tank.product_id != self.product_id
        ):
            raise ValidationError(
                {
                    "tank": (
                        "В резервуаре хранится другой нефтепродукт."
                    )
                }
            )

        if not self.quantity:
            return

        if self.kind == self.Kind.INCOME:
            # Читаем текущий остаток и рассчитываем свободное место.
            free = (
                self.tank.capacity
                - self._stock_excluding_self()
            )

            # Приход не может превышать вместимость резервуара.
            if self.quantity > free:
                raise ValidationError(
                    {
                        "quantity": (
                            f"Не хватает места: свободно {free:.2f} л, "
                            f"а вводится {self.quantity:.2f} л."
                        )
                    }
                )
        else:
            # Читаем текущий остаток резервуара из журнала операций.
            stock = self._stock_excluding_self()

            # Отпуск и списание не могут превышать остаток.
            if self.quantity > stock:
                raise ValidationError(
                    {
                        "quantity": (
                            f"Недостаточно топлива: "
                            f"в резервуаре {stock:.2f} л."
                        )
                    }
                )

    def _generate_number(self) -> str:
        """Формирует номер документа по типу операции и дате."""

        prefix = self.PREFIXES.get(self.kind, "ОПР")
        date = self.operation_date or timezone.localdate
        pattern = f"{prefix}-{date:%Y%m%d}-"

        # Чтение из БД.
        # Ищем последний документ нужного типа за выбранный день.
        last = (
            Operation.objects
            .filter(number__startswith=pattern)
            .order_by("-number")
            .values_list("number", flat=True)
            .first()
        )

        seq = 1

        if last:
            try:
                seq = int(last.rsplit("-", 1)[1]) + 1
            except (IndexError, ValueError):
                # Дополнительный запрос к БД.
                # Считаем количество документов, если предыдущий номер
                # имеет неправильный формат.
                seq = (
                    Operation.objects
                    .filter(number__startswith=pattern)
                    .count()
                    + 1
                )

        return f"{pattern}{seq:04d}"

    def save(self, *args, **kwargs):
        """Сохраняет операцию и пересчитывает остаток резервуара."""

        # Продукт автоматически берётся из выбранного резервуара.
        if self.tank_id:
            self.product = self.tank.product

        # Если номера ещё нет, он формируется автоматически.
        if not self.number:
            self.number = self._generate_number()

        # Запись в БД.
        #
        # Для нового объекта Django выполняет INSERT.
        # Для существующего объекта Django выполняет UPDATE.
        super().save(*args, **kwargs)

        # После записи операции пересчитывается остаток резервуара.
        # Внутри recalculate выполняются SELECT и UPDATE.
        self.tank.recalculate()

    def delete(self, *args, **kwargs):
        """Удаляет операцию и пересчитывает остаток резервуара."""

        # Сохраняем резервуар до удаления операции.
        tank = self.tank

        # Удаление из БД.
        # Django выполняет DELETE для строки inventory_operation.
        result = super().delete(*args, **kwargs)

        # После удаления журнал изменился, поэтому остаток нужно пересчитать.
        tank.recalculate()

        return result
