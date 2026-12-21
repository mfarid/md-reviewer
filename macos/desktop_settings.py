"""Settings for the bundled single-user desktop process."""
import os

from config.settings import *  # noqa: F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
                         "NAME": os.environ["MDREADER_DESKTOP_DB"]}}
MDREADER_LOCAL_USER = "Local Reviewer"
MIDDLEWARE = ["desktop_settings.DesktopAccess", *MIDDLEWARE]  # noqa: F405


class DesktopAccess:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.http import HttpResponseForbidden
        from hmac import compare_digest

        if not compare_digest(request.COOKIES.get("mdreader_desktop", "").encode(),
                              os.environ["MDREADER_DESKTOP_TOKEN"].encode()):
            return HttpResponseForbidden()
        return self.get_response(request)
