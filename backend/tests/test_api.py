import uuid
from pathlib import Path

import pytest
from django.test import Client

from reviews.models import Comment, Document, Section

pytestmark = pytest.mark.django_db
DOCS = "/api/v1/documents/"
FIXTURES = Path("/fixtures") if Path("/fixtures").exists() else Path(__file__).resolve().parents[2] / "web/tests/fixtures"


@pytest.fixture
def client(django_user_model):
    user = django_user_model.objects.create_user("reviewer")
    c = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1:8080")
    c.force_login(user)
    token = "a" * 32
    c.cookies["csrftoken"] = token
    c.defaults["HTTP_X_CSRFTOKEN"] = token
    return c


def payload(name="repeated.md", ranges=((2, 5), (5, 8), (8, 11))):
    return dict(request_id=str(uuid.uuid4()), filename=name,
                source=(FIXTURES / name).read_text(),
                sections=[dict(start=a, end=b) for a, b in ranges])


def post(c, url, data, **extra):
    return c.post(url, data, content_type="application/json", **extra)


def endpoint(doc, index=1):
    return f"/api/v1/sections/{doc['sections'][index]['id']}/comments/"


def test_access(client):
    assert post(client, DOCS, payload(), HTTP_X_CSRFTOKEN="").status_code == 403
    assert post(client, DOCS, payload(), HTTP_ORIGIN="https://example.com").status_code == 403
    assert client.get(DOCS, HTTP_HOST="example.com").status_code == 400
    client.logout()
    assert client.get("/").status_code == 302
    assert client.get(DOCS).status_code == 403
    assert client.post("/login/", {}, HTTP_X_CSRFTOKEN="").status_code == 403


def test_local_user_workspace(client, settings, django_user_model):
    doc = post(client, DOCS, payload()).json()
    owner = django_user_model.objects.get(username="reviewer")
    signed_in = Client(HTTP_HOST="127.0.0.1:8080")
    signed_in.force_login(django_user_model.objects.create_user("another"))
    settings.MDREADER_LOCAL_USER = owner.username
    settings.TEMPLATES = [{
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "OPTIONS": {
            "loaders": [("django.template.loaders.locmem.Loader", {
                "index.html": "{{ local_mode|yesno:'local,login' }}",
            })],
        },
    }]

    local = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1:8080")
    shell = local.get("/")
    assert shell.status_code == 200
    assert shell.content == b"local"
    assert local.get("/login/").url == "/"
    assert local.get(DOCS + doc["id"] + "/").status_code == 200
    assert signed_in.get(DOCS + doc["id"] + "/").status_code == 200
    assert post(local, DOCS, payload()).status_code == 403
    local.defaults["HTTP_X_CSRFTOKEN"] = shell.cookies["csrftoken"].value
    assert post(local, DOCS, payload(), HTTP_ORIGIN="https://example.com").status_code == 403
    assert post(local, DOCS, payload()).status_code == 201
    assert Document.objects.filter(owner=owner).count() == 2

    owner.is_active = False
    owner.save(update_fields=["is_active"])
    assert local.get(DOCS).status_code == 503
    assert local.get("/ready/").status_code == 200


def test_ownership(client, django_user_model):
    doc = post(client, DOCS, payload()).json()
    client.force_login(django_user_model.objects.create_user("another"))
    assert client.get(DOCS).json() == []
    assert client.get(DOCS + doc["id"] + "/").status_code == 404
    res = post(client, endpoint(doc), dict(request_id=str(uuid.uuid4()), body="mine"), HTTP_IF_MATCH='"1"')
    assert res.status_code == 404
    assert not Comment.objects.exists()


def test_duplicate_labels_retry_and_stale_edit(client):
    data = payload()
    result = post(client, DOCS, data)
    assert result.status_code == 201
    doc = result.json()
    assert post(client, DOCS, data).json()["id"] == doc["id"]
    assert doc["title"] == "Design"
    assert doc["sections"][1]["label"] == doc["sections"][2]["label"] == "Risks"
    body = dict(request_id=str(uuid.uuid4()), body="Only second risk")
    link = endpoint(doc, 2)
    saved = post(client, link, body, HTTP_IF_MATCH=result["ETag"])
    assert saved.status_code == 201
    assert post(client, link, body, HTTP_IF_MATCH=result["ETag"]).status_code == 200
    assert post(client, link, dict(body, request_id=str(uuid.uuid4())), HTTP_IF_MATCH=result["ETag"]).status_code == 412
    assert post(client, link, dict(body, body=" "), HTTP_IF_MATCH=saved["ETag"]).status_code == 400
    loaded = client.get(DOCS + doc["id"] + "/").json()
    assert loaded["sections"][1]["comments"] == []
    assert loaded["sections"][2]["comments"][0]["body"] == body["body"]
    assert client.get(DOCS).json()[0]["comment_count"] == 1


@pytest.mark.parametrize("name,ranges", [
    ("code.md", [(1, 3), (3, 17)]), ("plain.txt", [(0, 4)]),
    ("repeated.md", [(2, 5), (5, 8), (8, 11)]),
])
def test_source_preserved(client, name, ranges):
    data = payload(name, ranges)
    data["source"] = data["source"].replace("\n", "\r\n")
    assert post(client, DOCS, data).json()["source"] == data["source"]


def test_reject_invalid(client):
    for text in (" ", "a" * 1048577, "a\0b", "bad ranges"):
        assert post(client, DOCS, dict(payload(), source=text)).status_code == 400
    assert not Document.objects.exists()


def test_import_atomic(client, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("simulated interruption")

    monkeypatch.setattr(Section.objects, "bulk_create", fail)
    with pytest.raises(RuntimeError):
        post(client, DOCS, payload())
    assert not Document.objects.exists()


def patch(client, url, data, result):
    return client.patch(url, data, content_type="application/json", HTTP_IF_MATCH=result["ETag"])


def test_requests_and_notes(client):
    result = post(client, DOCS, payload())
    url = endpoint(result.json()).replace("comments/", "decision/")
    result = patch(client, url, {"state": "reviewed"}, result)
    assert patch(client, url, {"state": "changes"}, result).status_code == 400
    assert post(client, endpoint(result.json()), dict(request_id=str(uuid.uuid4()), body="Bad", line=9),
                HTTP_IF_MATCH=result["ETag"]).status_code == 400
    result = post(client, endpoint(result.json()), dict(request_id=str(uuid.uuid4()), body="Private", kind="note"),
                  HTTP_IF_MATCH=result["ETag"])
    assert result.json()["sections"][1]["state"] == "reviewed"
    result = patch(client, url, dict(request_id=str(uuid.uuid4()), body="Please fix", state="changes", line=6), result)
    s = result.json()["sections"][1]
    assert s["state"] == "changes" and s["comments"][1]["quote"] == "First issue."
    assert patch(client, url, {"state": "reviewed"}, result).status_code == 400
    edit = "/api/v1/comments/" + s["comments"][1]["id"] + "/"
    for resolved, state in [(True, "pending"), (False, "changes")]:
        result = patch(client, edit, {"resolved": resolved, "body": "Edited"}, result)
        assert result.json()["sections"][1]["state"] == state


def test_draft_history_restore(client):
    result = post(client, DOCS, payload())
    doc = result.json()
    url = DOCS + doc["id"] + "/"
    base = doc["version"]
    pos = {"index": 2, "filter": "all", "base": base}
    assert client.put(url+"position/", pos, content_type="application/json").status_code == 204
    data = payload()
    data["source"] = data["source"].replace("First issue.", "Rewritten.")
    draft = dict(base=base, token=0, draft=dict(editor=data["source"]))
    for status in [200, 412]:
        assert client.put(url+"draft/", draft, content_type="application/json").status_code == status
    assert client.get(url).json()["draft"]["editor"] == data["source"]
    result = post(client, endpoint(doc), dict(request_id=str(uuid.uuid4()), body="Fix", line=6),
                  HTTP_IF_MATCH=result["ETag"])
    assert result.status_code == 201
    terms = dict(base=base, token=1)
    assert post(client, url+"versions/", dict(payload(), **terms), HTTP_IF_MATCH=result["ETag"]).status_code == 400
    for status in [201, 200]:
        version = post(client, url+"versions/", dict(data, **terms), HTTP_IF_MATCH=result["ETag"])
        assert version.status_code == status
    assert version.json()["unplaced"][0]["quote"] == "First issue."
    assert client.get(url+"versions/"+base+"/").json()["position"]["index"] == 2
    assert post(client, endpoint(doc), dict(request_id=str(uuid.uuid4()), body="Stale"),
                HTTP_IF_MATCH=version["ETag"]).status_code == 412
    assert client.get(DOCS).json()[0]["comment_count"] == 1
    backup = client.get(url+"export/").json()
    restored = post(client, "/api/v1/imports/", backup)
    assert restored.status_code == 201
    copy = restored.json()
    assert copy["id"] != doc["id"] and copy["version"] != version.json()["version"]
    assert copy["unplaced"][0]["quote"] == "First issue."
    assert client.get(DOCS+copy["id"]+"/export/").json() == backup
    backup["versions"][1]["comments"][0]["origin_section"] = 5
    assert post(client, "/api/v1/imports/", backup).status_code == 400
    assert Document.objects.count() == 2
    assert client.delete(DOCS+copy["id"]+"/", HTTP_IF_MATCH=restored["ETag"]).status_code == 204
    assert client.get(url).json()["number"] == 2


def test_complete(client):
    result = post(client, DOCS, payload())
    doc = result.json()
    url = DOCS+doc["id"]+"/complete/"
    assert patch(client, url, {}, result).status_code == 400
    for i in range(3):
        result = patch(client, endpoint(doc, i).replace("comments/", "decision/"), {"state": "reviewed"}, result)
    result = patch(client, url, {}, result)
    assert result.json()["complete"]
    assert not post(client, endpoint(doc), dict(request_id=str(uuid.uuid4()), body="One more"),
                    HTTP_IF_MATCH=result["ETag"]).json()["complete"]


def test_restore_preserves_fast_comment_order(client):
    from datetime import datetime, timezone
    result = post(client, DOCS, payload())
    for i in range(4):
        result = post(client, endpoint(result.json()), dict(request_id=str(uuid.uuid4()), body=f"Item {i}"),
                      HTTP_IF_MATCH=result["ETag"])
        Comment.objects.filter(body=f"Item {i}").update(created_at=datetime(2026, 10, 1, microsecond=i, tzinfo=timezone.utc))
    original = client.get(DOCS + result.json()["id"] + "/export/").json()
    assert len({c["created_at"] for c in original["versions"][0]["comments"]}) == 4
    copy = post(client, "/api/v1/imports/", original)
    assert client.get(DOCS + copy.json()["id"] + "/export/").json() == original


def test_forbidden_resources(client, django_user_model):
    result = post(client, DOCS, payload())
    result = post(client, endpoint(result.json()), dict(body="Confidential", request_id=str(uuid.uuid4())),
                  HTTP_IF_MATCH=result["ETag"])
    doc = result.json()
    url = DOCS + doc["id"] + "/"
    comment = doc["sections"][1]["comments"][0]
    client.force_login(django_user_model.objects.create_user("outsider"))
    assert client.get(url+"export/").status_code == 404
    assert client.get(url+"versions/"+doc["version"]+"/").status_code == 404
    assert patch(client, "/api/v1/comments/"+comment["id"]+"/", {"body": "Replaced"}, result).status_code == 404
    assert patch(client, endpoint(doc).replace("comments/", "decision/"), {"state":"reviewed"}, result).status_code == 404
    assert client.put(url+"draft/", {}, content_type="application/json").status_code == 404
    assert client.put(url+"position/", {}, content_type="application/json").status_code == 404
    assert client.delete(url, HTTP_IF_MATCH=result["ETag"]).status_code == 404
    assert Comment.objects.get().body == "Confidential"


def test_revision_interruption_keeps_active_version(client, monkeypatch):
    result = post(client, DOCS, payload())
    doc = result.json()
    url = DOCS + doc["id"] + "/"

    def fail(*args, **kwargs):
        raise RuntimeError("simulated write failure")

    monkeypatch.setattr(Comment.objects, "bulk_create", fail)
    data = dict(payload(), base=doc["version"], token=0)
    data["source"] = data["source"].replace("First", "New")
    with pytest.raises(RuntimeError):
        post(client, url+"versions/", data, HTTP_IF_MATCH=result["ETag"])
    assert client.get(url).json() == doc


def revision_data(result, text):
    from reviews.markdown import index_source
    _, rows = index_source(text, "")
    return dict(base=result.json()["version"], token=result.json()["token"], source=text,
                request_id=str(uuid.uuid4()), sections=[dict(start=a, end=b) for _, a, b in rows])


def revise(client, result, text, preview=False):
    path = DOCS + result.json()["id"] + "/versions/" + ("preview/" if preview else "")
    data = revision_data(result, text)
    data["mapping"] = [{"reviewed": True}] * len(data["sections"])
    return post(client, path, data, HTTP_IF_MATCH=result["ETag"])


def approve(client, result, index):
    return patch(client, endpoint(result.json(), index).replace("comments/", "decision/"),
                 {"state": "reviewed"}, result)


def test_worked_acceptance_case(client):
    result = post(client, DOCS, payload("verify-v1.md", [(2, 5), (5, 8), (8, 11)]))
    result = approve(client, approve(client, result, 0), 1)
    result = post(client, endpoint(result.json(), 2), dict(request_id=str(uuid.uuid4()), body="Narrow", line=9),
                  HTTP_IF_MATCH=result["ETag"])
    source = (FIXTURES / "verify-v2.md").read_text()
    preview = revise(client, result, source, preview=True)
    assert preview.status_code == 200
    assert client.get(DOCS+result.json()["id"]+"/").json() == result.json()
    updated = revise(client, result, source)
    doc = updated.json()
    assert doc["comparison"] == preview.json()["comparison"]
    assert [s["state"] for s in doc["sections"]] == ["reviewed", "pending", "pending", "pending"]
    changes = doc["comparison"]["sections"]
    assert [c["changed"] for c in changes] == [False, True, True, False]
    assert changes[-1]["previous"] is None
    assert doc["unplaced"][0]["quote"] == "Restore all records."
    assert doc["unplaced"][0]["resolved"] is False
    assert doc["position"] == {"index": 1, "filter": "changed"}
    assert revise(client, result, source).status_code == 412


def test_deletion_and_title_survive_revision_and_restore(client):
    result = post(client, DOCS, payload("verify-v1.md", [(2, 5), (5, 8), (8, 11)]))
    result = post(client, endpoint(result.json(), 2), dict(request_id=str(uuid.uuid4()), body="Why?", line=9),
                  HTTP_IF_MATCH=result["ETag"])
    revised = "# New title\n## [S01] Summary\nStore short-term records.\n"
    for text in [revised, revised+"More.\n"]:
        result = revise(client, result, text)
        assert len(result.json()["items"]) == 3
        assert result.json()["unplaced"][0]["removed_from"] == 2
    original = client.get(DOCS + result.json()["id"] + "/export/").json()
    result = post(client, "/api/v1/imports/", original)
    assert result.status_code == 201
    assert client.get(DOCS+result.json()["id"]+"/export/").json() == original
    result = approve(client, result, 0)
    url = DOCS + result.json()["id"] + "/complete/"
    for item in result.json()["items"]:
        assert patch(client, url, {}, result).status_code == 400
        result = patch(client, "/api/v1/review-items/"+item["id"]+"/", {"acknowledged": True}, result)
        assert result.status_code == 200
    assert patch(client, url, {}, result).status_code == 400
    request_id = result.json()["unplaced"][0]["id"]
    result = patch(client, "/api/v1/comments/"+request_id+"/", {"resolved": True}, result)
    assert patch(client, url, {}, result).json()["complete"]
    original["versions"][-1]["review_items"].pop()
    assert post(client, "/api/v1/imports/", original).status_code == 400


def test_reattach_unique_quote_and_preserve_origin(client):
    result = post(client, DOCS, payload("verify-v1.md", [(2, 5), (5, 8), (8, 11)]))
    result = post(client, endpoint(result.json(), 1), dict(request_id=str(uuid.uuid4()), body="Revise", line=6),
                  HTTP_IF_MATCH=result["ETag"])
    for extra in ["First", "Second"]:
        text = result.json()["source"].replace("## [S02]", "## "+extra+"\nData\n\n## [S02]")
        result = revise(client, result, text)
        section = result.json()["sections"][-2]
        assert section["state"] == "changes"
        comment = section["comments"][0]
        assert comment["line"] == 6 and comment["placed_line"] == section["start"] + 1
        assert comment["origin_version"] == 1


def test_removal_authorization_and_stale_acknowledgement(client, django_user_model):
    result = post(client, DOCS, payload())
    updated = revise(client, result, "# Replacement\n## Plan\nStart here.")
    item = updated.json()["items"][0]
    path = "/api/v1/review-items/" + item["id"] + "/"
    assert patch(client, path, {"acknowledged": True}, result).status_code == 412
    assert patch(client, path, {"acknowledged": "false"}, updated).status_code == 400
    client.force_login(django_user_model.objects.create_user("outsider"))
    assert patch(client, path, {"acknowledged": True}, updated).status_code == 404
    assert revise(client, updated, "# Plan\nNew.", preview=True).status_code == 404


def test_legacy_backup_and_revise_after_restore(client):
    result = post(client, DOCS, payload("verify-v1.md", [(2, 5), (5, 8), (8, 11)]))
    result = approve(client, result, 0)
    url = DOCS + result.json()["id"] + "/"
    original = client.get(url + "export/").json()
    original["format"] = "mdreader/1"
    for version in original["versions"]:
        del version["compared"], version["review_items"]
    restored = post(client, "/api/v1/imports/", original)
    updated = revise(client, restored, (FIXTURES / "verify-v2.md").read_text())
    assert updated.json()["sections"][0]["state"] == "reviewed"
    assert updated.json()["comparison"]["sections"][0]["inherited"] is True


def test_search_private_current_sources(client, django_user_model):
    created = post(client, DOCS, payload())
    doc = created.json()
    search = DOCS + "search/"
    assert post(client, search, {"query": "dEsIgN"}).json() == [doc["id"]]
    assert post(client, search, {"query": "   "}).status_code == 400
    assert post(client, search, {"query": "a" * 201}).status_code == 400
    update = dict(source="New content", sections=[dict(start=0, end=1)],
                  token=doc["token"], request_id=str(uuid.uuid4()), base=doc["version"])
    result = post(client, DOCS + doc["id"] + "/versions/", update, HTTP_IF_MATCH=created["ETag"])
    assert result.status_code == 201
    assert post(client, search, {"query": "Design"}).json() == []
    assert post(client, search, {"query": "CONTENT"}).json() == [doc["id"]]
    client.force_login(django_user_model.objects.create_user("other"))
    assert post(client, search, {"query": "content"}).json() == []


def test_coverage_counts_unique_nonblank_lines(client):
    data = dict(source="# Plan\r\n## A\r\nFirst\r\ncontinued\r\n \r\n## B\r\nLast",
                sections=[dict(start=1, end=5), dict(start=5, end=7)], request_id=str(uuid.uuid4()))
    response = post(client, DOCS, data)
    doc = response.json()

    def verify(reviewed, commented, covered):
        expected = dict(total=5, reviewed=reviewed, commented=commented, covered=covered)
        assert response.json()["coverage"] == expected
        assert client.get(DOCS).json()[0]["coverage"] == expected

    verify(0, 0, 0)
    decision = endpoint(doc, 0).replace("comments/", "decision/")
    response = client.patch(decision, {"state": "reviewed"}, content_type="application/json",
                            HTTP_IF_MATCH=response["ETag"])
    verify(3, 0, 3)
    for line in [2, 2, None]:
        response = post(client, endpoint(doc, 0), dict(body="note", kind="note", line=line,
                        request_id=str(uuid.uuid4())), HTTP_IF_MATCH=response["ETag"])
        verify(3, 2, 3)
    response = post(client, endpoint(doc, 1), dict(body="change", line=6, request_id=str(uuid.uuid4())),
                    HTTP_IF_MATCH=response["ETag"])
    verify(3, 3, 4)
    response = post(client, endpoint(doc, 0), dict(body="change", line=2, request_id=str(uuid.uuid4())),
                    HTTP_IF_MATCH=response["ETag"])
    verify(0, 3, 3)


def test_workspaces_pagination_move_and_remove(client, django_user_model):
    from reviews.models import Workspace
    first = post(client, DOCS, payload()).json()
    personal = client.get('/api/v1/workspaces/').json()[0]
    project = post(client, '/api/v1/workspaces/', {'name': 'Project'}).json()
    assert personal['name'] == 'Personal'
    assert post(client, '/api/v1/workspaces/', {'name': 'Project'}).json() == project
    for i in range(22):
        data = payload()
        data['workspace'] = project['id']
        assert post(client, DOCS, data).status_code == 201
    url = DOCS + '?page=1&workspace=' + project['id']
    listing = client.get(url).json()
    assert listing['count'] == 22 and len(listing['results']) == 20
    assert len(client.get(url.replace('page=1', 'page=2')).json()['results']) == 2
    assert client.get(url + '&q=does-not-exist').json()['count'] == 0
    assert client.get(DOCS + '?page=1&workspace=' + personal['id']).json()['count'] == 1
    other = django_user_model.objects.create_user('workspace-other')
    private = Workspace.objects.create(owner=other, name='Private')
    assert client.get(DOCS + '?page=1&workspace=' + str(private.pk)).status_code == 404
    original = client.get(DOCS + first['id'] + '/')
    path = DOCS + first['id'] + '/'
    assert client.patch(path, {'workspace': project['id']}, content_type='application/json').status_code == 412
    moved = client.patch(path, {'workspace': project['id']}, content_type='application/json', HTTP_IF_MATCH=original['ETag'])
    assert moved.status_code == 200 and moved.json()['workspace'] == project['id']
    assert client.patch(path, {'workspace': str(private.pk)}, content_type='application/json', HTTP_IF_MATCH=moved['ETag']).status_code == 404
    assert client.delete(path, HTTP_IF_MATCH=moved['ETag']).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get(DOCS + '?page=1&workspace=invalid').status_code == 400


def test_relinked_images_survive_reload_and_restore(client):
    original = payload()
    doc = post(client, DOCS, original).json()
    root = DOCS + doc["id"] + "/"
    attach = root + "versions/" + doc["version"] + "/images/"
    images = {"a.svg": "data:image/svg+xml;base64,PHN2Zy8+"}
    assert post(client, attach, {"images": images}).json() == images
    assert post(client, attach, {"images": {"a.svg": "data:image/png;base64,eA=="}}).json() == images
    assert post(client, attach, {"images": {"x": "https://example.com/"}}).status_code == 400
    loaded = client.get(root).json()
    assert loaded["source"] == original["source"]
    assert loaded["images"] == images
    backup = client.get(root + "export/").json()
    assert post(client, "/api/v1/imports/", backup).json()["images"] == images
