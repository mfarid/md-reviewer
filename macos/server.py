import os
import sys
import threading
from wsgiref.simple_server import WSGIRequestHandler, make_server


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *_args):
        pass


def main():
    # Launching process owns a pipe. Exit even if the app is force-quit.
    def monitor_parent():
        os.read(sys.stdin.fileno(), 1)
        os._exit(0)

    threading.Thread(target=monitor_parent, daemon=True).start()
    os.umask(0o077)
    os.environ["DJANGO_SETTINGS_MODULE"] = "desktop_settings"
    from django.core.wsgi import get_wsgi_application
    from django.core.management import call_command
    from django.contrib.auth import get_user_model

    application = get_wsgi_application()
    call_command("migrate", interactive=False, verbosity=0)
    get_user_model().objects.get_or_create(username="Local Reviewer")
    with make_server("127.0.0.1", 0, application, handler_class=QuietHandler) as server:
        print(server.server_port, flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
