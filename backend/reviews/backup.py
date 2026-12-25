"""Portable snapshots use version numbers and ordinals, never installation IDs."""
import json
import uuid

from django.http import JsonResponse
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from .markdown import paragraphs
from .models import Comment, Document, ReviewItem, Snapshot
from .revisions import plan
from .serializers import Draft, ImportSerializer, Position
from .services import snapshot

LIMIT = 20 * 1024 * 1024


def download(doc):
    versions = []
    for v in doc.versions.all():
        comments = v.comments.select_related("section", "origin__snapshot", "removed_from__snapshot").defer(
            "origin__snapshot__source", "removed_from__snapshot__source",
            "origin__snapshot__comparison", "removed_from__snapshot__comparison",
        )
        versions.append({
            "title": v.title, "created_at": v.created_at.isoformat(), "source": v.source, "images": v.images, "complete": v.complete,
            "sections": list(v.sections.values("start", "end", "reviewed")),
            "position": v.position, "draft": v.draft,
            "compared": bool(v.comparison),
            "review_items": [{
                "previous": item.previous.number,
                "section": item.old_section.ordinal if item.old_section else None,
                "acknowledged": item.acknowledged,
            } for item in v.review_items.select_related("previous", "old_section").only(
                "previous__number", "old_section__ordinal", "acknowledged"
            )],
            "comments": [{
                "section": c.section.ordinal if c.section else None,
                "origin_version": c.origin.snapshot.number, "origin_section": c.origin.ordinal,
                "placed_line": c.placed_line,
                "removed_version": c.removed_from.snapshot.number if c.removed_from else None,
                "removed_section": c.removed_from.ordinal if c.removed_from else None,
                "line": c.line, "body": c.body, "resolved": c.resolved, "kind": c.kind,
                "created_at": c.created_at.isoformat(),
            } for c in comments],
        })
    response = JsonResponse({"format": "mdreader/2", "versions": versions},
                            json_dumps_params={"ensure_ascii": False})
    if len(response.content) > LIMIT:
        raise ValidationError("Backup exceeds 20 MiB. Use the database backup script.")
    response["Content-Disposition"] = 'attachment; filename="mdreader.json"'
    return response


class SavedComment(serializers.Serializer):
    section = serializers.IntegerField(min_value=0, allow_null=True)
    placed_line = serializers.IntegerField(min_value=0, allow_null=True, default=None)
    removed_version = serializers.IntegerField(min_value=1, allow_null=True, default=None)
    removed_section = serializers.IntegerField(min_value=0, allow_null=True, default=None)
    origin_version = serializers.IntegerField(min_value=1)
    origin_section = serializers.IntegerField(min_value=0)
    line = serializers.IntegerField(min_value=0, allow_null=True)
    body = serializers.CharField(max_length=10000)
    kind = serializers.ChoiceField(choices=["note", "request"])
    resolved = serializers.BooleanField()
    created_at = serializers.DateTimeField()


class SavedSection(serializers.Serializer):
    start = serializers.IntegerField(min_value=0)
    end = serializers.IntegerField(min_value=1)
    reviewed = serializers.BooleanField()


class SavedItem(serializers.Serializer):
    previous = serializers.IntegerField(min_value=1)
    section = serializers.IntegerField(min_value=0, allow_null=True)
    acknowledged = serializers.BooleanField()


class SavedVersion(serializers.Serializer):
    images = serializers.DictField(default=dict)
    compared = serializers.BooleanField(default=False)
    review_items = SavedItem(many=True, default=list)
    title = serializers.CharField(max_length=240, trim_whitespace=False)
    created_at = serializers.DateTimeField()
    source = serializers.CharField(trim_whitespace=False, max_length=1048576)
    sections = SavedSection(many=True, allow_empty=False, max_length=5000)
    position = serializers.DictField()
    draft = serializers.DictField()
    complete = serializers.BooleanField()
    comments = SavedComment(many=True)


class Project(serializers.Serializer):
    format = serializers.ChoiceField(choices=["mdreader/1", "mdreader/2"])
    versions = SavedVersion(many=True, allow_empty=False)


def validate(schema, data, **context):
    obj = schema(data=data, context=context)
    obj.is_valid(raise_exception=True)
    return obj.validated_data


def require(valid):
    if not valid:
        raise ValidationError("Inconsistent section, comment or decision in backup.")


def restore_items(version, versions, sections, data, saved):
    if not saved["compared"]:
        require(not saved["review_items"])
        return
    require(version.number > 1)
    base = versions[version.number - 1]
    # Rebuild identity and carryover evidence from the actual sources.
    report, _, _ = plan(base, data)
    version.comparison = report
    version.save(update_fields=["comparison"])
    expected = set(base.review_items.filter(acknowledged=False).values_list(
        "previous__number", "old_section__ordinal"
    ))
    expected.update((base.number, i) for i in report["removed"])
    if report["title_changed"]:
        expected.add((base.number, None))
    for item in saved["review_items"]:
        previous, index = item["previous"], item["section"]
        require((previous, index) in expected and (item["acknowledged"] or not saved["complete"]))
        expected.remove((previous, index))
        ReviewItem.objects.create(snapshot=version, previous=versions[previous],
                                  old_section=sections[previous][index] if index is not None else None,
                                  acknowledged=item["acknowledged"])
    require(not expected)


def restore(owner, raw):
    if len(raw) > LIMIT:
        raise ValidationError("Choose a JSON backup up to 20 MiB.")
    try:
        content = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as exc:
        raise ValidationError("Choose a valid UTF-8 JSON backup.") from exc
    versions = validate(Project, content)["versions"]
    doc = Document.objects.create(owner=owner, title=versions[-1]["title"],
                                  active_number=len(versions), request_id=uuid.uuid4())
    all_sections, anchors, snapshots = {}, {}, {}
    for number, v in enumerate(versions, 1):
        data = validate(ImportSerializer, dict(v, request_id=uuid.uuid4(), filename=v["title"]))
        require(data["title"] == v["title"])
        version, sections = snapshot(doc, data, number)
        snapshots[number] = version
        all_sections[number] = sections
        restore_items(version, snapshots, all_sections, data, v)
        anchors[number] = paragraphs(v["source"], limit=None)
        position = validate(Position, v["position"]) if v["position"] else {}
        require(position.get("index", 0) < len(sections))
        draft = validate(Draft, v["draft"], source=v["source"], sections=sections) if v["draft"] else {}
        Snapshot.objects.filter(pk=version.pk).update(
            position=position, draft=draft, created_at=v["created_at"], complete=v["complete"]
        )
        approved = {i for i, s in enumerate(v["sections"]) if s["reviewed"]}
        require(not v["complete"] or len(approved) == len(sections))
        version.sections.filter(ordinal__in=approved).update(reviewed=True)
        for item in v["comments"]:
            origin_number = item["origin_version"]
            require(origin_number <= number and item["origin_section"] < len(all_sections[origin_number]))
            origin = all_sections[origin_number][item["origin_section"]]
            i, line = item["section"], item["line"]
            require(i is None or i < len(sections))
            if line is not None:
                require(origin.start <= line < origin.end and line in anchors[origin_number])
            if item["kind"] == "request" and not item["resolved"]:
                require(not v["complete"] and i not in approved)
            placed = item["placed_line"]
            if placed is not None:
                require(i is not None and line is not None and sections[i].start <= placed < sections[i].end)
                require(anchors[origin_number][line][:500] in anchors[number].get(placed, ""))
            removed, ordinal = item["removed_version"], item["removed_section"]
            require((removed is None) == (ordinal is None))
            if removed is not None:
                require(i is None and origin_number <= removed < number and ordinal < len(all_sections[removed]))
                require(ordinal in snapshots[removed + 1].comparison.get("removed", []))
            c = Comment.objects.create(
                placed_line=placed, removed_from=all_sections[removed][ordinal] if removed else None,
                snapshot=version, section=sections[i] if i is not None else None, origin=origin,
                line=line, quote=anchors[origin_number].get(line, "")[:500], request_id=uuid.uuid4(),
                kind=item["kind"], resolved=item["resolved"], body=item["body"],
            )
            Comment.objects.filter(pk=c.pk).update(created_at=item["created_at"])
    return doc
