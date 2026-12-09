from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import EmailAuthenticationForm

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            authentication_form=EmailAuthenticationForm, redirect_authenticated_user=True
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("setup/", views.setup, name="setup"),
    path("account/", views.account, name="account"),
    path("language/", views.set_language, name="set_language"),
    path("manage/", views.admin_users, name="admin_users"),
    path("manage/users/new/", views.admin_user_create, name="admin_user_create"),
    path("manage/users/<int:pk>/", views.admin_user_detail, name="admin_user_detail"),
    path("manage/users/<int:pk>/edit/", views.admin_user_edit, name="admin_user_edit"),
    path(
        "manage/users/<int:pk>/reset-password/",
        views.admin_user_reset_password,
        name="admin_user_reset_password",
    ),
]
