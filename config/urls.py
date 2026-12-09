from django.urls import include, path

urlpatterns = [
    path("", include("core.urls")),
    path("", include("accounts.urls")),
    path("", include("timesheets.urls")),
    path("manage/", include("contracts.urls")),
    path("manage/", include("exports.urls")),
]
