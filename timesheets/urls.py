from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("week/", views.week_view, name="week_current"),
    path("week/<int:year>/<int:week>/", views.week_view, name="week"),
    path("week/<int:year>/<int:week>/prefill/", views.week_prefill, name="week_prefill"),
    path("templates/", views.template_list, name="template_list"),
    path("manage/users/<int:pk>/week/", views.admin_week_view, name="admin_week_current"),
    path("manage/users/<int:pk>/week/<int:year>/<int:week>/", views.admin_week_view, name="admin_week"),
]
