from django.urls import path

from . import views

urlpatterns = [
    path("users/<int:user_pk>/contracts/new/", views.contract_create, name="contract_create"),
    path("contracts/<int:pk>/edit/", views.contract_edit, name="contract_edit"),
    path("settings/categories/new/", views.category_create, name="category_create"),
    path("settings/categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("settings/categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
]
