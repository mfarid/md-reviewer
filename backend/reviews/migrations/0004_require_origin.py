from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("reviews", "0003_preserve_reviews")]
    operations = [
        migrations.AlterField(
            model_name="comment", name="snapshot",
            field=models.ForeignKey(on_delete=models.CASCADE, related_name="comments", to="reviews.snapshot"),
        ),
        migrations.AlterField(
            model_name="comment", name="origin",
            field=models.ForeignKey(on_delete=models.CASCADE, related_name="+", to="reviews.section"),
        ),
    ]
