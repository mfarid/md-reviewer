from django.http import HttpResponseForbidden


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
            "default-src 'none'; style-src 'self'; script-src 'self'; "
            "worker-src 'self'; connect-src 'self'; img-src 'self'; form-action 'self'; "
            "base-uri 'none'; frame-ancestors 'none'"
        )
        response["Referrer-Policy"] = "same-origin"
        if not request.path.startswith("/assets/"):
            response["Cache-Control"] = "no-store"
        return response
