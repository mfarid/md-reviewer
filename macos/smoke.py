"""Check the frozen server on an isolated SQLite workspace."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
from urllib.request import Request, urlopen
from uuid import uuid4


def check(binary, database, write):
    token = secrets.token_hex(32)
    env = dict(DJANGO_SECRET_KEY=secrets.token_hex(32), APP_DB_PASSWORD="",
               MDREADER_DESKTOP_DB=str(database), MDREADER_DESKTOP_TOKEN=token)
    with subprocess.Popen([binary], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as server:
        try:
            port = int(server.stdout.readline())
            origin = f"http://127.0.0.1:{port}"
            with urlopen(Request(origin + "/", headers={"Cookie": f"mdreader_desktop={token}"}), timeout=10) as page:
                assert 'data-local-mode="true"' in page.read().decode()
                csrf = next(h.split(";", 1)[0] for h in page.headers.get_all("Set-Cookie") if h.startswith("csrftoken="))
            headers = {"Cookie": f"mdreader_desktop={token}; {csrf}", "X-CSRFToken": csrf.split("=", 1)[1],
                       "Origin": origin, "Content-Type": "application/json"}

            def api(path, payload=None):
                data = json.dumps(payload).encode() if payload is not None else None
                with urlopen(Request(origin + "/api/v1/" + path, data, headers), timeout=10) as response:
                    return json.load(response), response.headers.get("ETag")

            if write:
                doc, tag = api("documents/", {"source": "Desktop smoke test", "sections": [{"start": 0, "end": 1}],
                                              "request_id": str(uuid4())})
                headers["If-Match"] = tag
                api(f"sections/{doc['sections'][0]['id']}/comments/",
                    {"body": "Saved on Mac", "request_id": str(uuid4())})
            else:
                docs, _ = api("documents/")
                doc, _ = api(f"documents/{docs[0]['id']}/")
                assert doc["sections"][0]["comments"][0]["body"] == "Saved on Mac"
        finally:
            server.stdin.close()
            server.wait(timeout=5)


if __name__ == "__main__":
    from sys import argv

    with tempfile.TemporaryDirectory() as folder:
        for write in (True, False):
            check(argv[1], Path(folder) / "smoke.sqlite3", write)
    print("PASS: frozen server, import, comment and persistence after restart")
