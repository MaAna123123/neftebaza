"""Расчётные функции: остатки, KPI, движение за период.

AI-EDIT: DeepSeek V4.1 Flash Free | 2026-12-01 | Агрегаты для отчётов и дашборда
"""
from datetime import timedelta
from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Operation, Product, Tank

ZERO = Decimal("0.00")
MONEY = DecimalField(max_digits=16, decimal_places=2)
VOLUME = DecimalField(max_digits=14, decimal_places=2)

AMOUNT = ExpressionWrapper(F("quantity") * F("price"), output_field=MONEY)


def _agg(qs, prefix=""):
    """Суммы по типам операций для набора операций."""
    return qs.aggregate(
        **{
            f"{prefix}income": Coalesce(
                Sum("quantity", filter=Q(kind=Operation.Kind.INCOME)),
                Value(ZERO), output_field=VOLUME,
            ),
            f"{prefix}outcome": Coalesce(
                Sum("quantity", filter=Q(kind=Operation.Kind.OUTCOME)),
                Value(ZERO), output_field=VOLUME,
            ),
            f"{prefix}writeoff": Coalesce(
                Sum("quantity", filter=Q(kind=Operation.Kind.WRITEOFF)),
                Value(ZERO), output_field=VOLUME,
            ),
        }
    )


def totals(queryset=None):
    """Итоги движения: приход / отпуск / списание (в литрах)."""
    qs = queryset if queryset is not None else Operation.objects.all()
    agg = _agg(qs)
    return {
        "income": agg["income"],
        "outcome": agg["outcome"],
        "writeoff": agg["writeoff"],
        "balance": agg["income"] - agg["outcome"] - agg["writeoff"],
    }


def stock_by_product():
    """Остатки по каждому нефтепродукту + стоимость + признак дефицита."""
    products = Product.objects.annotate(
        income=Coalesce(
            Sum("operations__quantity", filter=Q(operations__kind=Operation.Kind.INCOME)),
            Value(ZERO), output_field=VOLUME,
        ),
        outcome=Coalesce(
            Sum("operations__quantity", filter=Q(operations__kind=Operation.Kind.OUTCOME)),
            Value(ZERO), output_field=VOLUME,
        ),
        writeoff=Coalesce(
            Sum("operations__quantity", filter=Q(operations__kind=Operation.Kind.WRITEOFF)),
            Value(ZERO), output_field=VOLUME,
        ),
    ).order_by("name")

    rows = []
    for product in products:
        stock = product.income - product.outcome - product.writeoff
        rows.append(
            {
                "product": product,
                "income": product.income,
                "outcome": product.outcome,
                "writeoff": product.writeoff,
                "stock": stock,
                "value": stock * product.price,
                "below_min": stock < product.min_stock,
                "reserve_ratio": (
                    int(stock * 100 / product.min_stock) if product.min_stock else None
                ),
            }
        )
    return rows


def tanks_summary():
    """Заполнение резервуаров и суммарные показатели."""
    tanks = list(
        Tank.objects.select_related("product").order_by("number")
    )
    total_capacity = sum((t.capacity for t in tanks), ZERO)
    total_volume = sum((t.current_volume for t in tanks), ZERO)
    total_value = sum(
        (t.current_volume * t.product.price for t in tanks if t.product), ZERO
    )
    fill_percent = int(total_volume * 100 / total_capacity) if total_capacity else 0
    return {
        "tanks": tanks,
        "tanks_count": len(tanks),
        "active_count": sum(1 for t in tanks if t.status == Tank.Status.ACTIVE),
        "total_capacity": total_capacity,
        "total_volume": total_volume,
        "total_value": total_value,
        "fill_percent": fill_percent,
        "fill_level": "danger" if fill_percent >= 90 else (
            "warning" if fill_percent >= 70 else "normal"
        ),
    }


def daily_movement(days=7):
    """Движение по дням для столбчатой диаграммы."""
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    # operation_date — это DateField, поэтому группируем напрямую, без TruncDate:
    # приведение даты к дате через часовой пояс в SQLite даёт ошибку.
    data = (
        Operation.objects.filter(operation_date__gte=start)
        .values("operation_date", "kind")
        .annotate(total=Sum("quantity"))
    )
    bucket = {}
    for row in data:
        bucket.setdefault(row["operation_date"], {})[row["kind"]] = row["total"]

    result = []
    peak = ZERO
    for offset in range(days):
        day = start + timedelta(days=offset)
        row = bucket.get(day, {})
        income = row.get(Operation.Kind.INCOME, ZERO) or ZERO
        outcome = row.get(Operation.Kind.OUTCOME, ZERO) or ZERO
        peak = max(peak, income, outcome)
        result.append({"date": day, "income": income, "outcome": outcome})

    for row in result:
        row["income_h"] = int(row["income"] * 100 / peak) if peak else 0
        row["outcome_h"] = int(row["outcome"] * 100 / peak) if peak else 0
    return result


def movement_by_product(date_from, date_to, product=None):
    """Отчёт о движении: строки по продуктам с итогами."""
    qs = Operation.objects.filter(operation_date__range=(date_from, date_to))
    if product:
        qs = qs.filter(product=product)

    rows = []
    for row in qs.values("product__name", "product__price", "product__id").annotate(
        income=Coalesce(
            Sum("quantity", filter=Q(kind=Operation.Kind.INCOME)),
            Value(ZERO), output_field=VOLUME,
        ),
        outcome=Coalesce(
            Sum("quantity", filter=Q(kind=Operation.Kind.OUTCOME)),
            Value(ZERO), output_field=VOLUME,
        ),
        writeoff=Coalesce(
            Sum("quantity", filter=Q(kind=Operation.Kind.WRITEOFF)),
            Value(ZERO), output_field=VOLUME,
        ),
        amount=Coalesce(Sum(AMOUNT), Value(ZERO), output_field=MONEY),
    ).order_by("product__name"):
        row["delta"] = row["income"] - row["outcome"] - row["writeoff"]
        rows.append(row)

    summary = totals(qs)
    summary["amount"] = qs.aggregate(v=Coalesce(Sum(AMOUNT), Value(ZERO), output_field=MONEY))["v"]
    return rows, summary
