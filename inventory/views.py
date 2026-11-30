"""Представления: дашборд, справочники, журнал операций, отчёты."""
import csv
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.permissions import admin_required, editor_required

from . import services
from .forms import (
    CounterpartyForm,
    OperationFilterForm,
    OperationForm,
    PeriodForm,
    ProductForm,
    TankForm,
)
from .models import Counterparty, Operation, Product, Tank

ZERO = Decimal("0.00")


# --------------------------------------------------------------------------
# Дашборд
# --------------------------------------------------------------------------
@login_required
def dashboard(request):
    stock_rows = services.stock_by_product()
    tanks = services.tanks_summary()
    movement = services.totals()
    today = timezone.localdate()

    context = {
        "stock_rows": stock_rows,
        "low_stock": [r for r in stock_rows if r["below_min"] and r["product"].is_active],
        "tanks_info": tanks,
        "tanks": tanks["tanks"],
        "movement": movement,
        "chart": services.daily_movement(7),
        "recent": Operation.objects.select_related(
            "product", "tank", "counterparty", "created_by"
        )[:8],
        "today_count": Operation.objects.filter(operation_date=today).count(),
        "today": today,
        "total_products": Product.objects.filter(is_active=True).count(),
        "total_counterparties": Counterparty.objects.filter(is_active=True).count(),
    }
    return render(request, "inventory/dashboard.html", context)


# --------------------------------------------------------------------------
# Справочник: нефтепродукты
# --------------------------------------------------------------------------
def _paginate(request, queryset, per_page=12):
    return Paginator(queryset, per_page).get_page(request.GET.get("page"))


@login_required
def product_list(request):
    qs = Product.objects.all()
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(code__icontains=query))
    if category:
        qs = qs.filter(category=category)

    return render(
        request,
        "inventory/product_list.html",
        {
            "page_obj": _paginate(request, qs),
            "query": query,
            "category": category,
            "categories": Product.Category.choices,
        },
    )


@editor_required
def product_create(request):
    form = ProductForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, f"Нефтепродукт «{product.name}» добавлен.")
        return redirect("inventory:product_list")
    return render(request, "inventory/product_form.html",
                  {"form": form, "title": "Новый нефтепродукт"})


@editor_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, instance=product)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Карточка нефтепродукта обновлена.")
        return redirect("inventory:product_list")
    return render(request, "inventory/product_form.html",
                  {"form": form, "object": product, "title": f"Изменение: {product.name}"})


@admin_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        try:
            name = product.name
            product.delete()
            messages.success(request, f"Нефтепродукт «{name}» удалён.")
            return redirect("inventory:product_list")
        except ProtectedError:
            messages.error(
                request,
                "Удаление невозможно: по продукту есть резервуары или операции.",
            )
            return redirect("inventory:product_list")
    return render(request, "inventory/confirm_delete.html", {
        "object": product,
        "title": "Удаление нефтепродукта",
        "cancel_url": "inventory:product_list",
        "warning": "Продукт нельзя удалить, если он используется в резервуарах или операциях.",
    })


# --------------------------------------------------------------------------
# Справочник: резервуары
# --------------------------------------------------------------------------
@login_required
def tank_list(request):
    qs = Tank.objects.select_related("product")
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    if query:
        qs = qs.filter(Q(number__icontains=query) | Q(name__icontains=query)
                       | Q(location__icontains=query))
    if status:
        qs = qs.filter(status=status)

    return render(request, "inventory/tank_list.html", {
        "page_obj": _paginate(request, qs, 12),
        "query": query,
        "status": status,
        "statuses": Tank.Status.choices,
    })


@editor_required
def tank_create(request):
    form = TankForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        tank = form.save()
        messages.success(request, f"Резервуар №{tank.number} создан.")
        return redirect("inventory:tank_list")
    return render(request, "inventory/tank_form.html",
                  {"form": form, "title": "Новый резервуар"})


@editor_required
def tank_update(request, pk):
    tank = get_object_or_404(Tank, pk=pk)
    form = TankForm(request.POST or None, instance=tank)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Резервуар обновлён.")
        return redirect("inventory:tank_list")
    return render(request, "inventory/tank_form.html",
                  {"form": form, "object": tank,
                   "title": f"Резервуар №{tank.number}"})


@admin_required
def tank_delete(request, pk):
    tank = get_object_or_404(Tank, pk=pk)
    if request.method == "POST":
        try:
            number = tank.number
            tank.delete()
            messages.success(request, f"Резервуар №{number} удалён.")
            return redirect("inventory:tank_list")
        except ProtectedError:
            messages.error(request, "Удаление невозможно: по резервуару есть операции.")
            return redirect("inventory:tank_list")
    return render(request, "inventory/confirm_delete.html", {
        "object": tank,
        "title": "Удаление резервуара",
        "cancel_url": "inventory:tank_list",
        "warning": "Резервуар с операциями удалить нельзя — используйте статус «Резерв».",
    })


# --------------------------------------------------------------------------
# Справочник: контрагенты
# --------------------------------------------------------------------------
@login_required
def counterparty_list(request):
    qs = Counterparty.objects.all()
    query = request.GET.get("q", "").strip()
    kind = request.GET.get("kind", "")
    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(inn__icontains=query)
                       | Q(contact_person__icontains=query))
    if kind:
        qs = qs.filter(kind=kind)

    return render(request, "inventory/counterparty_list.html", {
        "page_obj": _paginate(request, qs, 12),
        "query": query,
        "kind": kind,
        "kinds": Counterparty.Kind.choices,
    })


@editor_required
def counterparty_create(request):
    form = CounterpartyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        counterparty = form.save()
        messages.success(request, f"Контрагент «{counterparty.name}» добавлен.")
        return redirect("inventory:counterparty_list")
    return render(request, "inventory/counterparty_form.html",
                  {"form": form, "title": "Новый контрагент"})


@editor_required
def counterparty_update(request, pk):
    counterparty = get_object_or_404(Counterparty, pk=pk)
    form = CounterpartyForm(request.POST or None, instance=counterparty)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Контрагент обновлён.")
        return redirect("inventory:counterparty_list")
    return render(request, "inventory/counterparty_form.html",
                  {"form": form, "object": counterparty,
                   "title": f"Изменение: {counterparty.name}"})


@admin_required
def counterparty_delete(request, pk):
    counterparty = get_object_or_404(Counterparty, pk=pk)
    if request.method == "POST":
        name = counterparty.name
        counterparty.delete()
        messages.success(request, f"Контрагент «{name}» удалён.")
        return redirect("inventory:counterparty_list")
    return render(request, "inventory/confirm_delete.html", {
        "object": counterparty,
        "title": "Удаление контрагента",
        "cancel_url": "inventory:counterparty_list",
        "warning": "Операции контрагента останутся в журнале без привязки.",
    })


# --------------------------------------------------------------------------
# Журнал операций
# --------------------------------------------------------------------------
def _filtered_operations(request):
    """Применяет GET-фильтры и возвращает (queryset, form)."""
    form = OperationFilterForm(request.GET or None)
    qs = Operation.objects.select_related("product", "tank", "counterparty", "created_by")
    if form.is_valid():
        data = form.cleaned_data
        if data.get("q"):
            term = data["q"]
            qs = qs.filter(
                Q(number__icontains=term)
                | Q(comment__icontains=term)
                | Q(counterparty__name__icontains=term)
                | Q(tank__number__icontains=term)
            )
        if data.get("kind"):
            qs = qs.filter(kind=data["kind"])
        if data.get("product"):
            qs = qs.filter(product=data["product"])
        if data.get("date_from"):
            qs = qs.filter(operation_date__gte=data["date_from"])
        if data.get("date_to"):
            qs = qs.filter(operation_date__lte=data["date_to"])
    return qs, form


@login_required
def operation_list(request):
    qs, form = _filtered_operations(request)
    return render(request, "inventory/operation_list.html", {
        "page_obj": _paginate(request, qs, 15),
        "filter_form": form,
        "summary": services.totals(qs),
        "total_count": qs.count(),
        "can_add": True,
    })


@editor_required
def operation_create(request):
    initial = {}
    kind = request.GET.get("kind")
    if kind in dict(Operation.Kind.choices):
        initial["kind"] = kind

    form = OperationForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        operation = form.save(commit=False)
        operation.created_by = request.user
        operation.save()
        messages.success(
            request,
            f"{operation.get_kind_display()} №{operation.number} на "
            f"{operation.quantity:.2f} л — операция проведена.",
        )
        return redirect("inventory:operation_list")

    return render(request, "inventory/operation_form.html", {
        "form": form,
        "title": "Новая операция",
        "tanks": Tank.objects.select_related("product").filter(
            status=Tank.Status.ACTIVE, product__isnull=False),
    })


@editor_required
def operation_update(request, pk):
    operation = get_object_or_404(Operation, pk=pk)
    form = OperationForm(request.POST or None, instance=operation)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Операция №{operation.number} обновлена.")
        return redirect("inventory:operation_list")
    return render(request, "inventory/operation_form.html", {
        "form": form,
        "object": operation,
        "title": f"Операция №{operation.number}",
        "tanks": Tank.objects.select_related("product").filter(
            status=Tank.Status.ACTIVE, product__isnull=False),
    })


@admin_required
def operation_delete(request, pk):
    operation = get_object_or_404(Operation, pk=pk)
    if request.method == "POST":
        number = operation.number
        operation.delete()
        messages.success(request, f"Операция №{number} удалена, остаток пересчитан.")
        return redirect("inventory:operation_list")
    return render(request, "inventory/confirm_delete.html", {
        "object": operation,
        "title": "Удаление операции",
        "cancel_url": "inventory:operation_list",
        "warning": "Остаток в резервуаре будет пересчитан автоматически.",
    })


@login_required
def operation_export(request):
    """Выгрузка отфильтрованного журнала в CSV (Excel-совместимый)."""
    qs, _ = _filtered_operations(request)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="operations.csv"'
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["Номер", "Дата", "Тип", "Резервуар", "Нефтепродукт",
                     "Контрагент", "Количество, л", "Цена, ₽", "Сумма, ₽", "Примечание"])
    for op in qs:
        writer.writerow([
            op.number,
            op.operation_date.strftime("%d.%m.%Y"),
            op.get_kind_display(),
            op.tank.number,
            op.product.name,
            op.counterparty.name if op.counterparty else "",
            f"{op.quantity:.2f}",
            f"{op.price:.2f}",
            f"{op.amount:.2f}",
            op.comment,
        ])
    return response


# --------------------------------------------------------------------------
# Отчёты
# --------------------------------------------------------------------------
@login_required
def report_stock(request):
    rows = services.stock_by_product()
    total_value = sum((r["value"] for r in rows), ZERO)
    total_volume = sum((r["stock"] for r in rows), ZERO)
    return render(request, "inventory/report_stock.html", {
        "rows": rows,
        "total_value": total_value,
        "total_volume": total_volume,
        "tanks": Tank.objects.select_related("product").order_by("number"),
        "generated_at": timezone.now(),
    })


@login_required
def report_movement(request):
    form = PeriodForm(request.GET or None)
    rows, summary = [], {"income": ZERO, "outcome": ZERO, "writeoff": ZERO,
                         "balance": ZERO, "amount": ZERO}
    date_from = timezone.localdate() - timedelta(days=29)
    date_to = timezone.localdate()
    if form.is_valid():
        date_from, date_to = form.period()
        rows, summary = services.movement_by_product(
            date_from, date_to, form.cleaned_data.get("product")
        )
    else:
        form = PeriodForm(initial={"date_from": date_from, "date_to": date_to})
        rows, summary = services.movement_by_product(date_from, date_to)

    return render(request, "inventory/report_movement.html", {
        "form": form,
        "rows": rows,
        "summary": summary,
        "date_from": date_from,
        "date_to": date_to,
        "operations": Operation.objects.filter(
            operation_date__range=(date_from, date_to)
        ).select_related("product", "tank", "counterparty")[:50],
    })


# --------------------------------------------------------------------------
# Учебное руководство
# --------------------------------------------------------------------------
@login_required
def guide(request):
    """Короткая инструкция: как дополнить базу и где появятся записи."""
    return render(request, "inventory/guide.html", {
        "product_count": Product.objects.count(),
        "tank_count": Tank.objects.count(),
        "operation_count": Operation.objects.count(),
        "counterparty_count": Counterparty.objects.count(),
    })


# --------------------------------------------------------------------------
# Страницы ошибок
# --------------------------------------------------------------------------
def error_403(request, exception=None):
    return render(request, "403.html", status=403)


def error_404(request, exception=None):
    return render(request, "404.html", status=404)
