from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    # нефтепродукты
    path("products/", views.product_list, name="product_list"),
    path("products/add/", views.product_create, name="product_create"),
    path("products/<int:pk>/edit/", views.product_update, name="product_update"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),
    # резервуары
    path("tanks/", views.tank_list, name="tank_list"),
    path("tanks/add/", views.tank_create, name="tank_create"),
    path("tanks/<int:pk>/edit/", views.tank_update, name="tank_update"),
    path("tanks/<int:pk>/delete/", views.tank_delete, name="tank_delete"),
    # контрагенты
    path("counterparties/", views.counterparty_list, name="counterparty_list"),
    path("counterparties/add/", views.counterparty_create, name="counterparty_create"),
    path("counterparties/<int:pk>/edit/", views.counterparty_update, name="counterparty_update"),
    path("counterparties/<int:pk>/delete/", views.counterparty_delete, name="counterparty_delete"),
    # операции
    path("operations/", views.operation_list, name="operation_list"),
    path("operations/add/", views.operation_create, name="operation_create"),
    path("operations/export/", views.operation_export, name="operation_export"),
    path("operations/<int:pk>/edit/", views.operation_update, name="operation_update"),
    path("operations/<int:pk>/delete/", views.operation_delete, name="operation_delete"),
    # отчёты
    path("reports/stock/", views.report_stock, name="report_stock"),
    path("reports/movement/", views.report_movement, name="report_movement"),
    # учебное руководство
    path("guide/", views.guide, name="guide"),
]
