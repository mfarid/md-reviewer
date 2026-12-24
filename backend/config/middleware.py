from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponse, HttpResponseForbidden, HttpResponseRedirect


class LocalOnly:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host()
        origin = request.headers.get("Origin")
        if origin and origin != f"http://{host}":
            return HttpResponseForbidden()
        response = self.get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; "
            "worker-src 'self'; connect-src 'self'; img-src 'self' https: http: data:; form-action 'self'; "
            "base-uri 'none'; frame-ancestors 'none'"
        )
        response["Referrer-Policy"] = "same-origin"
        if not request.path.startswith("/assets/"):
            response["Cache-Control"] = "no-store"
        return response


class LocalUser:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        username = settings.MDREADER_LOCAL_USER
        if not username or request.path_info == "/ready/":
            return self.get_response(request)
        if request.path_info in ("/login/", "/logout/"):
            return HttpResponseRedirect("/")

        user_model = get_user_model()
        try:
            request.user = user_model.objects.get(
                username=username, is_active=True
            )
        except user_model.DoesNotExist:
            return HttpResponse(
                "MDREADER_LOCAL_USER must name an active local reviewer account.",
                status=503,
                content_type="text/plain",
            )
        return self.get_response(request)
