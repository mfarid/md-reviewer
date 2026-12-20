"""Test-only Python network audit. Never record request content or addresses."""
import sys


def audit(event, args):
    if event == "socket.getaddrinfo":
        host = args[0]
    elif event == "socket.connect" and isinstance(args[1], tuple):
        host = args[1][0]
    else:
        return
    if host not in ("db", "127.0.0.1", "localhost", "::1", None):
        print("UNEXPECTED_NETWORK_ATTEMPT", file=sys.stderr)


sys.addaudithook(audit)
