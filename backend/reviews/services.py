from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException, ValidationError

from . import revisions
from .markdown import normalize, paragraphs
from .models import Comment, Document, Section, Snapshot


class Conflict(APIException):
    status_code = 409
    default_detail = "That request ID has already been used."


class Stale(APIException):
    status_code = 412
    default_detail = "Another tab saved changes. Reload to continue."


def lock(owner, **filters):
    return get_object_or_404(Document.objects.select_for_update(of=("self",)), owner=owner, **filters)


def check(doc, request, version=None):
    if request.headers.get("If-Match") != f'"{doc.counter}"':
        raise Stale()
    if version and doc.active_number != version.number:
        raise Stale("This version is read-only.")


def touch(doc):
    doc.counter += 1
    doc.save(update_fields=["counter", "updated_at", "title", "active_number"])


def snapshot(doc, data, number, request_id=None):
    version = Snapshot.objects.create(document=doc, images=data.get("images", {}), source=data["source"], title=data["title"],
                                      number=number, request_id=request_id)
    sections = Section.objects.bulk_create([
        Section(snapshot=version, ordinal=i, label=label, start=a, end=b)
        for i, (label, a, b) in enumerate(data["sections"])
    ])
    return version, sections


@transaction.atomic
def create_document(owner, data):
    doc, created = Document.objects.get_or_create(
        owner=owner, request_id=data["request_id"], defaults={"title": data["title"], "workspace": data.get("workspace")}
    )
    if created:
        snapshot(doc, data, 1)
    else:
        original = doc.versions.get(number=1)
        if original.source != data["source"] or original.title != data["title"]:
            raise Conflict()
    return doc, created


def revise(doc, request, data):
    previous = doc.versions.filter(request_id=data["request_id"]).first()
    if previous:
        if previous.source != data["source"]:
            raise Conflict()
        return 200
    check(doc, request)
    base = doc.versions.get(number=doc.active_number)
    if request.data.get("base") != str(base.pk) or request.data.get("token") != base.draft_token:
        raise Stale()
    if normalize(base.source) == normalize(data["source"]):
        raise ValidationError("This is already the current version.")
    if any(c["text"].strip() for c in base.draft.get("comments", {}).values()):
        raise ValidationError("Save or discard unfinished comments first.")
    doc.active_number += 1
    doc.title = data["title"]
    report, previous_sections, placements = revisions.plan(base, data)
    version, sections = snapshot(doc, data, doc.active_number, data["request_id"])
    revisions.carry_forward(base, version, sections, report, previous_sections, placements)
    base.draft = {}
    base.draft_token += 1
    base.save(update_fields=["draft", "draft_token"])
    touch(doc)
    return 201


def invalidate(version, section=None):
    if section:
        Section.objects.filter(pk=section.pk).update(reviewed=False)
    if version.complete:
        version.complete = False
        version.save(update_fields=["complete"])


def add_comment(doc, section, request, data):
    old = section.comments.filter(request_id=data["request_id"]).first()
    if old:
        if any(getattr(old, key) != value for key, value in data.items()):
            raise Conflict()
        return 200
    version = section.snapshot
    check(doc, request, version)
    line = data["line"]
    if line is not None:
        if not section.start <= line < section.end or line not in (anchors := paragraphs(version.source)):
            raise ValidationError("Choose a paragraph in this section.")
        data["quote"] = anchors[line]
        data["placed_line"] = line
    Comment.objects.create(section=section, origin=section, snapshot=version, **data)
    if data["kind"] == "request":
        invalidate(version, section)
    drafts = version.draft.get("comments", {})
    key = str(section.ordinal)
    if drafts.get(key, {}).get("key") == str(data["request_id"]):
        del drafts[key]
        version.draft_token += 1
        version.save(update_fields=["draft", "draft_token"])
    touch(doc)
    return 201


def change_comment(doc, comment, request, data):
    check(doc, request, comment.snapshot)
    if "section_id" in data:
        comment.placed_line = None
        comment.removed_from = None
        comment.section = get_object_or_404(comment.snapshot.sections, pk=data.pop("section_id"))
    for key, value in data.items():
        setattr(comment, key, value)
    comment.save()
    if comment.kind == "request" and not comment.resolved:
        invalidate(comment.snapshot, comment.section)
    touch(doc)


def decide(doc, section, request):
    check(doc, request, section.snapshot)
    state = request.data.get("state")
    if state not in ("pending", "reviewed") or section.comments.filter(kind="request", resolved=False).exists():
        raise ValidationError("Resolve open requests before changing the decision.")
    section.reviewed = state == "reviewed"
    section.save(update_fields=["reviewed"])
    if not section.reviewed:
        invalidate(section.snapshot)
    touch(doc)


def complete(doc, request):
    check(doc, request)
    version = doc.versions.get(number=doc.active_number)
    if version.review_items.filter(acknowledged=False).exists():
        raise ValidationError("Acknowledge removals and title changes first.")
    if version.sections.filter(reviewed=False).exists() or version.comments.filter(kind="request", resolved=False).exists():
        raise ValidationError("Review every section and resolve all requests first.")
    version.complete = True
    version.save(update_fields=["complete"])
    touch(doc)
