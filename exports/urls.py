from django.urls import path

from . import views

urlpatterns = [
    path("exports/", views.export_week_list, name="export_week_list_current"),
    path("exports/<int:year>/<int:week>/", views.export_week_list, name="export_week_list"),
    path(
        "exports/<int:year>/<int:week>/contract/<int:contract_pk>/",
        views.export_single,
        name="export_single",
    ),
    path("exports/<int:year>/<int:week>/all/", views.export_all, name="export_all"),
    path("exports/file/<int:pk>/", views.export_download, name="export_download"),
]
