from django.db import migrations, models


def preserve(apps, schema_editor):
    versions = apps.get_model("reviews", "Snapshot")
    comments = apps.get_model("reviews", "Comment")
    for snapshot in versions.objects.select_related("document").iterator():
        snapshot.title = snapshot.document.title
        snapshot.save(update_fields=["title"])
        comments.objects.filter(section__snapshot=snapshot).update(
            snapshot=snapshot, origin_id=models.F("section_id")
        )


class Migration(migrations.Migration):
    dependencies = [("reviews", "0002_review_workspace")]
    operations = [migrations.RunPython(preserve, migrations.RunPython.noop)]
