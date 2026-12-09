from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("week/", views.week_view, name="week_current"),
    path("week/<int:year>/<int:week>/", views.week_view, name="week"),
    path("templates/", views.template_list, name="template_list"),
    path("templates/<int:contract_pk>/", views.template_edit, name="template_edit"),
    path("manage/users/<int:pk>/week/", views.admin_week_view, name="admin_week_current"),
    path("manage/users/<int:pk>/week/<int:year>/<int:week>/", views.admin_week_view, name="admin_week"),
]
