"""Регистрация моделей в Django Admin: списки, фильтры, поиск.

Менять при добавлении модели в админку или колонок в списках.
"""
from django.contrib import admin

from .models import Counterparty, Operation, Product, Tank


class TankInline(admin.TabularInline):
    model = Tank
    extra = 0
    fields = ("number", "capacity", "current_volume", "status")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "category", "price", "min_stock", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "code")
    inlines = [TankInline]


@admin.register(Tank)
class TankAdmin(admin.ModelAdmin):
    list_display = ("number", "name", "product", "capacity", "current_volume", "status")
    list_filter = ("status", "product")
    search_fields = ("number", "name", "location")
    readonly_fields = ("current_volume",)


@admin.register(Counterparty)
class CounterpartyAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "inn", "contact_person", "phone", "is_active")
    list_filter = ("kind", "is_active")
    search_fields = ("name", "inn", "contact_person")


@admin.register(Operation)
class OperationAdmin(admin.ModelAdmin):
    list_display = ("number", "operation_date", "kind", "tank", "product",
                    "quantity", "price", "created_by")
    list_filter = ("kind", "operation_date", "product")
    search_fields = ("number", "comment", "counterparty__name")
    date_hierarchy = "operation_date"
    autocomplete_fields = ("counterparty",)
    readonly_fields = ("product", "created_at")
