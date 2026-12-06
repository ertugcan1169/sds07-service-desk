"""Publish version 2 of PR-01, PR-03, PR-05 and PR-06, aligned with SRS v1.3 section 8.

The seeded version 1 texts missed steps that SRS section 8 requires. Following the
document control rule of the system (FR-50, ISO 9001:2015 clause 7.5.3), version 1 is
kept as an archived version and version 2 becomes current. A procedure is only updated
if its current version is still the seeded, unedited version 1.
"""
from django.db import migrations
from django.utils import timezone

CHANGE_NOTE = "Aligned with SRS v1.3 section 8 (procedure content review, Progress Report 5)"

PROCEDURES_V2 = {
    "PR-01": (
        "Incident handling",
        "Purpose: Restore service quickly and record every step.\n"
        "Trigger: An end user creates a ticket.\n\n"
        "Steps:\n"
        "1. The system records the ticket with status Open, a number (INC-xxxxx) and SLA deadlines.\n"
        "2. The service desk manager checks category and priority, corrects them if needed, and assigns a technician.\n"
        "3. The technician starts work (In Progress) and adds notes for each action taken.\n"
        "4. When the problem is fixed, the technician writes the solution and sets status to Resolved.\n"
        "5. The end user confirms closure (Closed) or reopens within 7 days; otherwise the system closes the ticket.\n"
        "6. The system offers the satisfaction survey to the end user (PR-04).",
    ),
    "PR-03": (
        "Change management",
        "Purpose: Make changes to the IT environment without breaking live services.\n"
        "Trigger: A technician needs to change infrastructure, software or configuration.\n\n"
        "Steps:\n"
        "1. The technician submits a change request with type, risk level, affected service, planned date "
        "and back-out plan.\n"
        "2. Standard changes are pre-approved. Normal changes need manager approval before the planned date. "
        "Emergency changes are approved by the manager within 24 hours after implementation.\n"
        "3. The technician implements the change and records the result (Successful, Failed, Rolled back).\n"
        "4. A failed or rolled-back change opens a corrective action (PR-05).\n"
        "5. The manager reviews the change and sets it to Reviewed.",
    ),
    "PR-05": (
        "Corrective action",
        "Purpose: Remove the cause of a problem so it does not happen again (ISO 9001 clause 10.2).\n"
        "Trigger: An SLA breach pattern, a low satisfaction rating, a failed change, or the manager's decision.\n\n"
        "Steps:\n"
        "1. The manager records the problem and assigns an owner and due date.\n"
        "2. The owner finds the root cause (e.g., 5 Whys) and records the planned action.\n"
        "3. The owner carries out the action and sets status to Done.\n"
        "4. After at least one month, the manager checks the related KPI. If the problem has not returned, "
        "the action is set to Verified; otherwise it goes back to In Progress with a note.",
    ),
    "PR-06": (
        "Monthly KPI review",
        "Purpose: Evaluate process performance against ISO 9001 targets and decide improvements "
        "(clauses 9.1.3 and 9.3).\n"
        "Trigger: First working week of each month.\n\n"
        "Steps:\n"
        "1. The service desk manager exports the KPI report (CSV or PDF) for the previous month.\n"
        "2. The team compares each KPI with its Table 7.2 target and with the 6-month trend.\n"
        "3. Every missed target gets a corrective action (PR-05) or a written reason.\n"
        "4. The review minutes and the exported report are stored as the management review record.",
    ),
}


def publish_v2(apps, schema_editor):
    Procedure = apps.get_model("quality", "Procedure")
    for code, (title, content) in PROCEDURES_V2.items():
        current = Procedure.objects.filter(code=code, is_current=True).first()
        if current is None or current.version != 1 or current.author_id is not None:
            continue  # already revised by an administrator: leave it alone
        Procedure.objects.filter(pk=current.pk).update(is_current=False)
        Procedure.objects.create(
            code=code,
            title=title,
            version=2,
            content=content,
            approved_at=timezone.now(),
            change_note=CHANGE_NOTE,
            is_current=True,
        )


def unpublish_v2(apps, schema_editor):
    Procedure = apps.get_model("quality", "Procedure")
    for code in PROCEDURES_V2:
        removed, _ = Procedure.objects.filter(code=code, version=2, change_note=CHANGE_NOTE).delete()
        if removed:
            Procedure.objects.filter(code=code, version=1).update(is_current=True)


class Migration(migrations.Migration):

    dependencies = [
        ("quality", "0003_survey"),
    ]

    operations = [
        migrations.RunPython(publish_v2, unpublish_v2),
    ]
