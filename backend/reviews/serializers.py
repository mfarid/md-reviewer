from rest_framework import serializers

from .markdown import index_source, paragraphs
from .models import Comment, Document, ReviewItem, Section


class RangeSerializer(serializers.Serializer):
    start = serializers.IntegerField(min_value=0)
    end = serializers.IntegerField(min_value=1)


class ImageSet(serializers.Serializer):
    images = serializers.DictField(child=serializers.RegexField(
        r"^data:image/(?:png|jpeg|webp|gif|avif|svg\+xml);base64,[A-Za-z0-9+/]+=*$"
    ), default=dict)

    def validate_images(self, images):
        if sum(len(k.encode()) + len(v) for k, v in images.items()) > 2 * 1024 * 1024:
            raise serializers.ValidationError("Local images exceed 2 MiB.")
        return images


class ImportSerializer(ImageSet):
    request_id = serializers.UUIDField()
    filename = serializers.CharField(max_length=255, allow_blank=True, default="")
    source = serializers.CharField(trim_whitespace=False)
    sections = RangeSerializer(many=True, allow_empty=False, max_length=5000)

    def validate_source(self, value):
        if not value.strip() or len(value.encode("utf-8")) > 1024 * 1024:
            raise serializers.ValidationError("Provide nonempty Markdown up to 1 MiB.")
        return value

    def validate(self, attrs):
        title, units = index_source(attrs["source"], attrs["filename"])
        if attrs["sections"] != [{"start": a, "end": b} for _, a, b in units]:
            raise serializers.ValidationError("Section boundaries do not match the source.")
        return {**attrs, "title": title, "sections": units}


class CommentInput(serializers.Serializer):
    request_id = serializers.UUIDField()
    body = serializers.CharField(max_length=10000)
    kind = serializers.ChoiceField(choices=["request", "note"], default="request")
    line = serializers.IntegerField(min_value=0, allow_null=True, default=None)


class ChangeComment(serializers.Serializer):
    body = serializers.CharField(max_length=10000, required=False)
    kind = serializers.ChoiceField(choices=["request", "note"], required=False)
    resolved = serializers.BooleanField(required=False)
    section_id = serializers.UUIDField(required=False)


class CommentSerializer(serializers.ModelSerializer):
    origin_version = serializers.IntegerField(source="origin.snapshot.number")
    removed_from = serializers.IntegerField(source="removed_from.ordinal", allow_null=True)
    origin_label = serializers.CharField(source="origin.label")

    class Meta:
        model = Comment
        fields = ["id", "body", "kind", "line", "quote", "resolved", "created_at",
                  "origin_version", "origin_label", "placed_line", "removed_from"]


class SectionSerializer(serializers.ModelSerializer):
    comments = CommentSerializer(many=True)
    state = serializers.SerializerMethodField()

    def get_state(self, section):
        if any(c.kind == "request" and not c.resolved for c in section.comments.all()):
            return "changes"
        return "reviewed" if section.reviewed else "pending"

    class Meta:
        model = Section
        fields = ["id", "label", "start", "end", "comments", "state"]


class Search(serializers.Serializer):
    query = serializers.CharField(max_length=200)


class ListSerializer(serializers.ModelSerializer):
    coverage = serializers.DictField(read_only=True)
    section_count = serializers.IntegerField()
    comment_count = serializers.IntegerField()

    class Meta:
        model = Document
        fields = ["id", "title", "updated_at", "section_count", "comment_count", "active_number", "coverage"]


class Position(serializers.Serializer):
    index = serializers.IntegerField(min_value=0)
    filter = serializers.ChoiceField(choices=["all", "pending", "changes", "reviewed", "changed"], default="all")


class CommentDraft(serializers.Serializer):
    text = serializers.CharField(max_length=10000, allow_blank=True, trim_whitespace=False)
    kind = serializers.ChoiceField(choices=["request", "note"])
    line = serializers.IntegerField(min_value=0, allow_null=True)
    key = serializers.UUIDField()


class Draft(serializers.Serializer):
    comments = serializers.DictField(child=CommentDraft(), default=dict)
    editor = serializers.CharField(allow_blank=True, trim_whitespace=False, required=False, max_length=1048576)

    def validate(self, attrs):
        sections = self.context["sections"]
        anchors = None
        for key, entry in attrs["comments"].items():
            if not key.isascii() or not key.isdecimal() or len(key) > 5 or int(key) >= len(sections) or str(int(key)) != key:
                raise serializers.ValidationError("Unknown draft section.")
            entry["key"] = str(entry["key"])
            line = entry["line"]
            if line is not None:
                if anchors is None:
                    anchors = paragraphs(self.context["source"])
                s = sections[int(key)]
                if not s.start <= line < s.end or line not in anchors:
                    raise serializers.ValidationError("Invalid draft paragraph.")
        if len(attrs.get("editor", "").encode()) > 1048576:
            raise serializers.ValidationError("Revision exceeds 1 MiB.")
        return attrs


class ReviewItemSerializer(serializers.ModelSerializer):
    previous_number = serializers.IntegerField(source="previous.number")
    old_index = serializers.IntegerField(source="old_section.ordinal", allow_null=True)
    label = serializers.CharField(source="old_section.label", allow_null=True)

    class Meta:
        model = ReviewItem
        fields = ["id", "previous_number", "old_index", "label", "acknowledged"]
