from decimal import Decimal

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


SEED_PROCEDURES = [
    (
        "PR-01",
        "Incident handling",
        "Purpose: Restore service quickly and record every step.\n"
        "Trigger: An end user creates a ticket.\n\n"
        "Steps:\n"
        "1. The system records the ticket with status Open, a number (INC-xxxxx) and SLA deadlines.\n"
        "2. The service desk manager checks category and priority, corrects them if needed, and assigns a technician.\n"
        "3. The technician starts work (In Progress) and adds notes for each action taken.\n"
        "4. When the problem is fixed, the technician writes the solution and sets status to Resolved.\n"
        "5. The end user confirms closure (Closed) or reopens within 7 days; otherwise the system closes the ticket.",
    ),
    (
        "PR-02",
        "SLA monitoring and escalation",
        "Purpose: Meet agreed service levels and react promptly when they are missed.\n"
        "Trigger: Scheduled SLA check.\n\n"
        "Steps:\n"
        "1. At 80% of resolution time, the ticket is flagged at risk and the assigned technician is notified.\n"
        "2. When a response or resolution deadline passes unmet, an SLA breach record is created and escalated.\n"
        "3. The manager reassigns the ticket, raises its priority, or resolves it (within 1h Critical, 4h others).\n"
        "4. If one category experiences 3 or more breaches in a month, a corrective action (PR-05) is opened.",
    ),
    (
        "PR-03",
        "Change management",
        "Purpose: Execute IT environment changes without disrupting live services.\n"
        "Trigger: A technician or manager needs to modify infrastructure, software, or configurations.\n\n"
        "Steps:\n"
        "1. Submit a Change Request (RFC) specifying type, risk level, affected service, planned date and back-out plan.\n"
        "2. Normal and Emergency changes require manager approval with rationale before or within 24h of execution.\n"
        "3. The technician implements the approved change and records the outcome (Successful, Failed, Rolled back).\n"
        "4. Failed or rolled-back changes trigger a corrective action (PR-05).\n"
        "5. The manager completes a post-implementation review and marks the RFC as Reviewed.",
    ),
    (
        "PR-04",
        "Customer satisfaction review",
        "Purpose: Measure user perception of support quality and act on low ratings.\n"
        "Trigger: Every closed ticket; reviewed weekly.\n\n"
        "Steps:\n"
        "1. Upon ticket closure, the user completes a 3-question satisfaction survey (speed, quality, communication).\n"
        "2. Weekly, the service desk manager reviews tickets rated 1 or 2 and inspects user comments.\n"
        "3. For each low rating, the manager follows up with the user or opens a corrective action (PR-05).",
    ),
    (
        "PR-05",
        "Corrective action",
        "Purpose: Eliminate root causes of recurring failures (ISO 9001 clause 10.2).\n"
        "Trigger: SLA breach pattern, low satisfaction rating, failed change, or manager review.\n\n"
        "Steps:\n"
        "1. The manager logs the nonconformity and assigns an owner and due date.\n"
        "2. The owner identifies the root cause (e.g., 5 Whys) and documents the planned corrective action.\n"
        "3. The owner executes the action and sets status to Done.\n"
        "4. After verification, the manager marks the action Verified (or returns it to In Progress if unresolved).",
    ),
    (
        "PR-06",
        "Monthly KPI review",
        "Purpose: Evaluate process performance against ISO 9001 targets and decide improvements (clauses 9.1.3 & 9.3).\n"
        "Trigger: First working week of each month.\n\n"
        "Steps:\n"
        "1. The service desk manager exports the KPI report (CSV or PDF) for the review period.\n"
        "2. The team compares each KPI against Table 7.2 targets and the 6-month trend.\n"
        "3. Every missed target receives a corrective action (PR-05) or documented management review note.",
    ),
]

SEED_TARGETS = [
    ("SLA_COMPLIANCE_RATE", "SLA compliance rate", Decimal("90.00"), "%", "HIGHER"),
    ("AVG_RESOLUTION_TIME", "Average resolution time", Decimal("24.00"), "hours", "LOWER"),
    ("FIRST_RESPONSE_TIME", "First response time", Decimal("4.00"), "hours", "LOWER"),
    ("CUSTOMER_SATISFACTION_SCORE", "Customer satisfaction score", Decimal("4.00"), "score (1-5)", "HIGHER"),
    ("SURVEY_RESPONSE_RATE", "Survey response rate", Decimal("80.00"), "%", "HIGHER"),
    ("CHANGE_SUCCESS_RATE", "Change success rate", Decimal("90.00"), "%", "HIGHER"),
    ("CA_CLOSURE_RATE", "Corrective action closure rate", Decimal("80.00"), "%", "HIGHER"),
    ("OPEN_TICKETS_BY_PRIORITY", "Open tickets by priority", None, "tickets", ""),
]


def seed_quality_defaults(apps, schema_editor):
    Procedure = apps.get_model("quality", "Procedure")
    KPITarget = apps.get_model("quality", "KPITarget")

    for code, title, content in SEED_PROCEDURES:
        Procedure.objects.get_or_create(
            code=code,
            version=1,
            defaults={
                "title": title,
                "content": content,
                "change_note": "Initial baseline release (SRS v1.2 Section 8)",
                "is_current": True,
            },
        )

    for code, name, target, unit, direction in SEED_TARGETS:
        KPITarget.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "target": target,
                "unit": unit,
                "direction": direction,
            },
        )


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="KPITarget",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=40, unique=True)),
                ("name", models.CharField(max_length=100)),
                ("target", models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True)),
                ("unit", models.CharField(max_length=20)),
                (
                    "direction",
                    models.CharField(
                        blank=True,
                        choices=[("HIGHER", "Higher is better"), ("LOWER", "Lower is better")],
                        max_length=10,
                    ),
                ),
            ],
            options={
                "verbose_name": "KPI target",
                "ordering": ["code"],
            },
        ),
        migrations.CreateModel(
            name="CorrectiveAction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "source",
                    models.CharField(
                        choices=[
                            ("SLA_BREACH", "SLA breach"),
                            ("LOW_RATING", "Low satisfaction rating"),
                            ("FAILED_CHANGE", "Failed change"),
                            ("OTHER", "Other"),
                        ],
                        max_length=20,
                    ),
                ),
                ("source_reference", models.CharField(blank=True, max_length=100)),
                ("problem", models.TextField()),
                ("root_cause", models.TextField(blank=True)),
                ("planned_action", models.TextField(blank=True)),
                ("due_date", models.DateField()),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("OPEN", "Open"),
                            ("IN_PROGRESS", "In Progress"),
                            ("DONE", "Done"),
                            ("VERIFIED", "Verified"),
                        ],
                        default="OPEN",
                        max_length=20,
                    ),
                ),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="corrective_actions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "verified_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="verified_corrective_actions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["due_date"],
            },
        ),
        migrations.CreateModel(
            name="Procedure",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=20)),
                ("title", models.CharField(max_length=200)),
                ("version", models.PositiveIntegerField(default=1)),
                ("content", models.TextField()),
                ("approved_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("change_note", models.CharField(blank=True, max_length=255)),
                ("is_current", models.BooleanField(default=True)),
                (
                    "author",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="authored_procedures",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["code", "-version"],
                "unique_together": {("code", "version")},
            },
        ),
        migrations.RunPython(seed_quality_defaults, migrations.RunPython.noop),
    ]
