from django.db import migrations, models


def seed_default_sla_policies(apps, schema_editor):
    SLAPolicy = apps.get_model("sla", "SLAPolicy")
    defaults = [
        ("CRITICAL", 1, 4),
        ("HIGH", 4, 8),
        ("MEDIUM", 8, 24),
        ("LOW", 24, 72),
    ]
    for priority, response_hours, resolution_hours in defaults:
        SLAPolicy.objects.get_or_create(
            priority=priority,
            defaults={
                "response_hours": response_hours,
                "resolution_hours": resolution_hours,
            },
        )


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="SLAPolicy",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "priority",
                    models.CharField(
                        choices=[("CRITICAL", "Critical"), ("HIGH", "High"), ("MEDIUM", "Medium"), ("LOW", "Low")],
                        max_length=20,
                        unique=True,
                    ),
                ),
                ("response_hours", models.PositiveIntegerField(help_text="Target first response time in hours")),
                ("resolution_hours", models.PositiveIntegerField(help_text="Target resolution time in hours")),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "SLA Policy",
                "verbose_name_plural": "SLA Policies",
                "ordering": ["id"],
            },
        ),
        migrations.RunPython(seed_default_sla_policies, migrations.RunPython.noop),
    ]
