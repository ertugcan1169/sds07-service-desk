from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tickets", "0002_ticket_comment_attachment_auditlog"),
    ]

    operations = [
        migrations.AddField(
            model_name="category",
            name="procedure_code",
            field=models.CharField(
                default="PR-01",
                help_text="Linked documented procedure code (e.g., PR-01)",
                max_length=20,
            ),
        ),
    ]
