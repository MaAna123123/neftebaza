"""Корневые адреса проекта: админка, аккаунты, разделы нефтебазы."""
from django.contrib import admin
from django.urls import include, path

from inventory import views as inventory_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("inventory.urls")),
]

handler403 = inventory_views.error_403
handler404 = inventory_views.error_404
