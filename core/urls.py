from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("manage/settings/", views.admin_settings, name="admin_settings"),
    path("manage/settings/auto-delete/", views.toggle_auto_delete, name="toggle_auto_delete"),
]
