"""Exercise a packaged, network-isolated installation over loopback HTTP."""
import http.cookiejar
import json
import os
import sys
import uuid
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
from django.contrib.auth import get_user_model
from django.db import connection

writing = sys.argv[1] == "write"
account = {"username": "smoke", "password": os.environ["SMOKE_PASSWORD"]}
if writing:
    get_user_model().objects.create_user(**account)
with connection.cursor() as cursor:
    cursor.execute("SELECT current_user, rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname=current_user")
    assert cursor.fetchone() == ("reviewer", False, False, False)

base = "http://127.0.0.1:8000"
jar = http.cookiejar.CookieJar()
browser = build_opener(HTTPCookieProcessor(jar))


def csrf():
    return next(c.value for c in jar if c.name == "csrftoken")


def api(path, data=None, etag=None):
    headers = {"X-CSRFToken": csrf(), "Origin": base, "Content-Type": "application/json"}
    if etag:
        headers["If-Match"] = etag
    req = Request(base + "/api/v1/" + path, json.dumps(data).encode() if data else None, headers)
    with browser.open(req, timeout=10) as response:
        return json.load(response), response.headers.get("ETag")


browser.open(base + "/login/", timeout=10).read()
form = urlencode(dict(account, csrfmiddlewaretoken=csrf())).encode()
home = browser.open(Request(base + "/login/", form, {"Origin": base}), timeout=10)
assert home.url == base + "/" and b"/assets/index-" in home.read()
source = "# Inventory\r\n## Summary\r\nUse CSV.\r\n## Risks\r\nReject invalid rows."
comment = "How will I recover valid rows?"
if writing:
    doc, tag = api("documents/", dict(source=source, request_id=str(uuid.uuid4()),
                                      sections=[dict(start=1, end=3), dict(start=3, end=5)]))
    section = doc["sections"][1]["id"]
    api(f"sections/{section}/comments/", dict(body=comment, request_id=str(uuid.uuid4())), tag)
    print("Saved a section comment with external networking disconnected.")
else:
    docs, _ = api("documents/")
    assert len(docs) == 1
    doc, _ = api(f"documents/{docs[0]['id']}/")
    assert doc["source"] == source
    summary, risks = doc["sections"]
    assert not summary["comments"]
    assert risks["label"] == "Risks" and risks["comments"][0]["body"] == comment
    print("PASS: signed back in and recovered the exact source and comment after recreation.")
    path = f"documents/{doc['id']}/"
    doc, tag = api(path)
    doc, tag = api(f"sections/{summary['id']}/comments/", dict(
        body="State the encoding", request_id=str(uuid.uuid4()), line=2), tag)
    version, tag = api(path + "versions/", dict(
        base=doc["version"], token=doc["token"], request_id=str(uuid.uuid4()),
        source=source.replace("CSV.", "UTF-8 CSV."),
        sections=[dict(start=1, end=3), dict(start=3, end=5)]), tag)
    assert len(version["unplaced"]) == 2
    changes = version["comparison"]["sections"]
    assert changes[0]["changed"] and not changes[1]["changed"]
    shortened = "# Inventory\n## Summary\nUse UTF-8 CSV."
    version, tag = api(path + "versions/", dict(
        base=version["version"], token=version["token"], request_id=str(uuid.uuid4()),
        source=shortened, sections=[dict(start=1, end=3)]), tag)
    assert version["comparison"]["removed"] == [1]
    assert version["items"][0]["old_index"] == 1 and not version["items"][0]["acknowledged"]
    backup, _ = api(path + "export/")
    clean = {"username": "restore", "password": account["password"]}
    get_user_model().objects.create_user(**clean)
    jar.clear()
    browser.open(base + "/login/", timeout=10).read()
    login = urlencode(dict(clean, csrfmiddlewaretoken=csrf())).encode()
    browser.open(Request(base + "/login/", login, {"Origin": base}), timeout=10).read()
    assert api("documents/")[0] == []
    restored, _ = api("imports/", backup)
    assert restored["id"] != doc["id"]
    assert restored["items"][0]["id"] != version["items"][0]["id"]
    assert len(restored["unplaced"]) == 2
    assert api(f"documents/{restored['id']}/export/")[0] == backup
    print("PASS: offline revision with two requests and full JSON round trip into an empty workspace.")
