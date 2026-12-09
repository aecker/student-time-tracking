from django.shortcuts import redirect
from django.urls import reverse
from django.utils import translation


class UserLanguageAndSetupMiddleware:
    """Activate the user's saved language and force first-login setup."""

    EXEMPT_URL_NAMES = ("setup", "logout", "set_language")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated:
            translation.activate(user.language)
            request.LANGUAGE_CODE = user.language
            if user.must_complete_setup:
                exempt = {reverse(name) for name in self.EXEMPT_URL_NAMES}
                if request.path not in exempt and not request.path.startswith("/static/"):
                    return redirect("setup")
        return self.get_response(request)
