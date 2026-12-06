from django.core.management.base import BaseCommand

from sla.services import check_sla_breaches


class Command(BaseCommand):
    help = "Record SLA breaches, escalate them to the manager and open a corrective action at 3 per month."

    def handle(self, *args, **options):
        breaches = check_sla_breaches()
        self.stdout.write(self.style.SUCCESS(f"{len(breaches)} new SLA breach(es) recorded."))
