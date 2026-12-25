from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import connection, DatabaseError, transaction
from django.db.models import Count, F, Prefetch, OuterRef, Subquery, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from . import backup, coverage, revisions, serializers, services
from .models import Comment, Document, ReviewItem, Section, Snapshot, Workspace


def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"ready": False}, status=503)
    return JsonResponse({"ready": True})


@login_required
@ensure_csrf_cookie
def workspace(request):
    return render(request, "index.html", {"local_mode": bool(settings.MDREADER_LOCAL_USER)})


def validated(serializer, data, **context):
    obj = serializer(data=data, context=context)
    obj.is_valid(raise_exception=True)
    return obj.validated_data


def detail(doc, status=200, version_id=None):
    comments = Comment.objects.select_related("origin__snapshot", "removed_from").defer(
        "origin__snapshot__source", "origin__snapshot__draft", "origin__snapshot__comparison"
    )
    version = get_object_or_404(doc.versions, **(
        {"pk": version_id} if version_id else {"number": doc.active_number}
    ))
    sections = version.sections.prefetch_related(Prefetch("comments", queryset=comments))
    unplaced = comments.filter(snapshot=version, section=None)
    return Response({
        "id": doc.id, "workspace": doc.workspace_id, "title": version.title, "active_version": doc.versions.get(number=doc.active_number).pk,
        "version": version.id, "number": version.number, "source": version.source, "images": version.images,
        "versions": list(doc.versions.values("id", "number", "title", "created_at", "complete")),
        "sections": serializers.SectionSerializer(sections, many=True).data,
        "coverage": coverage.line_counts(
            version.source,
            ((s.start, s.end, s.reviewed) for s in sections),
            (c.placed_line for s in sections for c in s.comments.all()),
        ),
        "comparison": version.comparison or None,
        "items": serializers.ReviewItemSerializer(
            version.review_items.select_related("previous", "old_section").only(
                "id", "previous__number", "old_section__ordinal", "old_section__label", "acknowledged"
            ), many=True
        ).data,
        "unplaced": serializers.CommentSerializer(unplaced, many=True).data,
        "draft": version.draft, "token": version.draft_token, "position": version.position,
        "complete": version.complete, "comment_count": doc.versions.aggregate(n=Count("comments"))["n"],
    }, status=status, headers={"ETag": f'"{doc.counter}"'})


@api_view(["GET", "POST"])
def documents(request):
    if request.method == "GET":
        docs = Document.objects.filter(owner=request.user, versions__number=F("active_number")).annotate(
            section_count=Subquery(Section.objects.filter(snapshot=OuterRef("versions__id")).order_by().values("snapshot").annotate(n=Count("id")).values("n")),
            comment_count=Count("versions__comments", distinct=True),
        ).order_by("-updated_at")
        # Paginated library requests bound both rendering and coverage calculations.
        if "page" in request.query_params:
            workspace = request.query_params.get("workspace")
            if workspace:
                get_object_or_404(Workspace, owner=request.user, pk=workspace_id(workspace))
                docs = docs.filter(workspace_id=workspace)
            query = request.query_params.get("q", "").strip()[:200]
            if query:
                condition = Q(title__icontains=query)
                if request.query_params.get("text") == "true":
                    condition |= Q(pk__in=Snapshot.objects.filter(number=F("document__active_number"), source__icontains=query).values("document_id"))
                docs = docs.filter(condition)
            try:
                page = max(1, int(request.query_params["page"]))
            except ValueError:
                raise ValidationError("Invalid page.")
            count = docs.count()
            docs = list(docs.order_by("-updated_at", "id")[(page - 1) * 20:page * 20])
            coverage.attach_coverage(docs)
            return Response({"results": serializers.ListSerializer(docs, many=True).data, "count": count})
        coverage.attach_coverage(docs)
        return Response(serializers.ListSerializer(docs, many=True).data)
    data = validated(serializers.ImportSerializer, request.data)
    target = get_object_or_404(Workspace, owner=request.user, pk=workspace_id(request.data["workspace"])) if request.data.get("workspace") else default_workspace(request.user)
    data["workspace"] = target
    doc, created = services.create_document(request.user, data)
    return detail(doc, 201 if created else 200)


@api_view(["POST"])
def search(request):
    # Keep search terms out of request URLs and return only the matching IDs.
    query = validated(serializers.Search, request.data)["query"]
    matches = Snapshot.objects.filter(
        document__owner=request.user, number=F("document__active_number"), source__icontains=query,
    )
    return Response(list(matches.values_list("document_id", flat=True)))


@api_view(["POST"])
@transaction.atomic
def attach_images(request, pk, version):
    doc = services.lock(request.user, pk=pk)
    snapshot = get_object_or_404(doc.versions, pk=version)
    incoming = validated(serializers.ImageSet, request.data)["images"]
    # Only fill missing images. Relinking never changes existing review content.
    snapshot.images = validated(serializers.ImageSet, {"images": incoming | snapshot.images})["images"]
    snapshot.save(update_fields=["images"])
    return Response(snapshot.images)


@api_view(["GET", "DELETE", "PATCH"])
@transaction.atomic
def document(request, pk):
    doc = services.lock(request.user, pk=pk)
    if request.method == "PATCH":
        services.check(doc, request)
        doc.workspace = get_object_or_404(Workspace, owner=request.user, pk=workspace_id(request.data.get("workspace")))
        services.touch(doc)
        doc.save(update_fields=["workspace"])
        return detail(doc)
    if request.method == "DELETE":
        services.check(doc, request)
        doc.delete()
        return Response(status=204)
    return detail(doc)


@api_view(["GET"])
def history(request, pk, version):
    return detail(get_object_or_404(Document, owner=request.user, pk=pk), version_id=version)


@api_view(["POST"])
@transaction.atomic
def revision(request, pk):
    data = validated(serializers.ImportSerializer, request.data)
    doc = services.lock(request.user, pk=pk)
    status = services.revise(doc, request, data)
    return detail(doc, status)


@api_view(["POST"])
@transaction.atomic
def comment(request, pk):
    data = validated(serializers.CommentInput, request.data)
    doc = services.lock(request.user, versions__sections__pk=pk)
    section = Section.objects.select_related("snapshot").get(pk=pk)
    return detail(doc, services.add_comment(doc, section, request, data))


@api_view(["PATCH"])
@transaction.atomic
def edit(request, pk):
    doc = services.lock(request.user, versions__comments__pk=pk)
    item = Comment.objects.select_related("snapshot").get(pk=pk)
    services.change_comment(doc, item, request, validated(serializers.ChangeComment, request.data))
    return detail(doc)


@api_view(["PATCH"])
@transaction.atomic
def decision(request, pk):
    doc = services.lock(request.user, versions__sections__pk=pk)
    section = Section.objects.select_related("snapshot").get(pk=pk)
    if request.data.get("state") == "changes":
        data = validated(serializers.CommentInput, request.data)
        if data["kind"] != "request":
            raise ValidationError("A written request is required.")
        services.add_comment(doc, section, request, data)
    else:
        services.decide(doc, section, request)
    return detail(doc)


@api_view(["PATCH"])
@transaction.atomic
def complete(request, pk):
    doc = services.lock(request.user, pk=pk)
    services.complete(doc, request)
    return detail(doc)


@api_view(["PUT"])
@transaction.atomic
def draft(request, pk):
    doc = services.lock(request.user, pk=pk)
    version = doc.versions.get(number=doc.active_number)
    if request.data.get("base") != str(version.pk) or request.data.get("token") != version.draft_token:
        raise services.Stale()
    version.draft = validated(serializers.Draft, request.data.get("draft"),
                              source=version.source, sections=list(version.sections.all()))
    version.draft_token += 1
    version.save(update_fields=["draft", "draft_token"])
    return Response({"token": version.draft_token})


@api_view(["PUT"])
@transaction.atomic
def position(request, pk):
    doc = services.lock(request.user, pk=pk)
    version = doc.versions.get(number=doc.active_number)
    if request.data.get("base") != str(version.pk):
        raise services.Stale()
    value = validated(serializers.Position, request.data)
    if not version.sections.filter(ordinal=value["index"]).exists():
        raise ValidationError("Invalid section.")
    version.position = value
    version.save(update_fields=["position"])
    return Response(status=204)


@api_view(["GET"])
@transaction.atomic
def export(request, pk):
    return backup.download(services.lock(request.user, pk=pk))


@api_view(["POST"])
@transaction.atomic
def restore(request):
    return detail(backup.restore(request.user, request.body), status=201)


@api_view(["POST"])
@transaction.atomic
def preview(request, pk):
    data = validated(serializers.ImportSerializer, request.data)
    doc = services.lock(request.user, pk=pk)
    services.check(doc, request)
    base = doc.versions.get(number=doc.active_number)
    if request.data.get("base") != str(base.pk):
        raise services.Stale()
    report, _, _ = revisions.plan(base, data)
    return Response({"title": data["title"], "comparison": report})


@api_view(["PATCH"])
@transaction.atomic
def acknowledge(request, pk):
    doc = services.lock(request.user, versions__review_items__pk=pk)
    item = ReviewItem.objects.select_related("snapshot").get(pk=pk)
    services.check(doc, request, item.snapshot)
    if not isinstance(request.data, dict) or type(request.data.get("acknowledged")) is not bool:
        raise ValidationError("An acknowledgement must be true or false.")
    item.acknowledged = request.data["acknowledged"]
    item.save(update_fields=["acknowledged"])
    if not item.acknowledged:
        services.invalidate(item.snapshot)
    services.touch(doc)
    return detail(doc)


def default_workspace(owner):
    target, _ = Workspace.objects.get_or_create(owner=owner, name="Personal")
    Document.objects.filter(owner=owner, workspace=None).update(workspace=target)
    return target


@api_view(["GET", "POST"])
def workspaces(request):
    default_workspace(request.user)
    if request.method == "POST":
        name = request.data.get("name", "")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
            raise ValidationError("Enter a workspace name up to 100 characters.")
        target, created = Workspace.objects.get_or_create(owner=request.user, name=name.strip())
        return Response({"id": target.pk, "name": target.name}, status=201 if created else 200)
    return Response(list(Workspace.objects.filter(owner=request.user).order_by("name").values("id", "name")))


def workspace_id(value):
    import uuid
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Choose a valid workspace.")
