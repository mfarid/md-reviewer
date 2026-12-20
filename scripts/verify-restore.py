import os
import secrets

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import Client

from reviews.models import Comment, Document, Section, Snapshot

tables = (Document, Snapshot, Section, Comment)


def counts():
    with connection.cursor() as cursor:
        result = []
        for model in tables:
            cursor.execute(f"SELECT count(*) FROM {model._meta.db_table}")
            result.append(cursor.fetchone()[0])
        columns = connection.introspection.get_table_description(cursor, Section._meta.db_table)
        result.append(Section.objects.filter(reviewed=True).count() if any(c.name == "reviewed" for c in columns) else 0)
        return result


before = counts()
call_command("migrate", interactive=False, verbosity=0)
assert before == counts()
print("Preserved documents, versions, sections, comments and approvals:", *before)
assert not Comment.objects.filter(origin=None).exists()
credentials = dict(username=secrets.token_hex(12), password=secrets.token_hex(20))
get_user_model().objects.create_user(**credentials)
client = Client(HTTP_HOST="127.0.0.1:8080")
assert client.post("/login/", credentials).status_code == 302
assert client.get("/").status_code == 200
for doc in Document.objects.select_related("owner"):
    client.force_login(doc.owner)
    response = client.get(f"/api/v1/documents/{doc.pk}/export/")
    assert response.status_code == 200
    versions = response.json()["versions"]
    assert len(versions) == doc.active_number
    for original, exported in zip(doc.versions.all(), versions, strict=True):
        assert original.source == exported["source"]
        assert list(original.comments.values_list("body", flat=True)) == [c["body"] for c in exported["comments"]]
        assert original.sections.filter(reviewed=True).count() == sum(s["reviewed"] for s in exported["sections"])
print("PASS: isolated restore, migrations, local sign-in and export.")
