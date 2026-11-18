from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from quality.models import KPITarget

HIGHER = KPITarget.Direction.HIGHER
LOWER = KPITarget.Direction.LOWER

# KPI targets exactly as in SRS Table 7.2 (ISO 9001:2015 clause 9.1.1).
KPI_TARGETS = [
    {"code": "SLA_COMPLIANCE_RATE", "name": "SLA compliance rate",
     "target": Decimal("90"), "unit": "%", "direction": HIGHER},
    # "Below the Medium SLA (24 h)"
    {"code": "AVG_RESOLUTION_TIME", "name": "Average resolution time",
     "target": Decimal("24"), "unit": "hours", "direction": LOWER},
    # "<= 4 hours (the Medium response SLA)"
    {"code": "FIRST_RESPONSE_TIME", "name": "First response time",
     "target": Decimal("4"), "unit": "hours", "direction": LOWER},
    {"code": "CUSTOMER_SATISFACTION_SCORE", "name": "Customer satisfaction score",
     "target": Decimal("4.0"), "unit": "score (1-5)", "direction": HIGHER},
    {"code": "SURVEY_RESPONSE_RATE", "name": "Survey response rate",
     "target": Decimal("80"), "unit": "%", "direction": HIGHER},
    {"code": "CHANGE_SUCCESS_RATE", "name": "Change success rate",
     "target": Decimal("90"), "unit": "%", "direction": HIGHER},
    {"code": "CA_CLOSURE_RATE", "name": "Corrective action closure rate",
     "target": Decimal("80"), "unit": "%", "direction": HIGHER},
    # "Shown, no target"
    {"code": "OPEN_TICKETS_BY_PRIORITY", "name": "Open tickets by priority",
     "target": None, "unit": "tickets", "direction": ""},
]


class Command(BaseCommand):
    help = "Load the KPI targets from SRS Table 7.2 into the database (safe to run more than once)."

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        for row in KPI_TARGETS:
            values = {key: value for key, value in row.items() if key != "code"}
            _, created = KPITarget.objects.update_or_create(code=row["code"], defaults=values)
            created_count += created
        updated_count = len(KPI_TARGETS) - created_count
        self.stdout.write(self.style.SUCCESS(
            f"KPI targets loaded: {created_count} created, {updated_count} updated."
        ))
