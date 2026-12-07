from django.core.management.base import BaseCommand

from sla.services import check_sla_breaches


class Command(BaseCommand):
    help = ("Flag tickets at 80 % of their resolution time (FR-19), record and escalate SLA breaches "
            "(FR-20, FR-21) and open a corrective action at 3 breaches per category and month (FR-44).")

    def handle(self, *args, **options):
        breaches = check_sla_breaches()
        self.stdout.write(self.style.SUCCESS(f"{len(breaches)} new SLA breach(es) recorded."))
