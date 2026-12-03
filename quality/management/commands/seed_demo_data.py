"""Deterministic demo data: users, categories, incidents and survey answers (PLN-07).

Running the command twice gives the same data: records are matched by username,
category name and ticket title, so nothing is duplicated. Ticket times are set
relative to the moment the command runs, so the KPI pages always show recent data.
"""
from datetime import timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from quality.models import Survey
from tickets.models import Category, Ticket

DEFAULT_PASSWORD = "Demo12345!"

DEMO_USERS = [
    # username, first name, last name, role, department
    ("enduser1", "Deniz", "Aydin", User.Role.END_USER, "Finance"),
    ("enduser2", "Can", "Yilmaz", User.Role.END_USER, "Human Resources"),
    ("tech1", "Ece", "Kaya", User.Role.TECHNICIAN, "IT"),
    ("tech2", "Mert", "Demir", User.Role.TECHNICIAN, "IT"),
    ("manager1", "Zeynep", "Arslan", User.Role.MANAGER, "IT"),
    ("admin1", "Kerem", "Celik", User.Role.ADMIN, "IT"),
]

DEMO_CATEGORIES = [
    # name, description, linked procedure
    ("Network", "Network, Wi-Fi and VPN problems", "PR-01"),
    ("Email", "Mailbox, calendar and email client problems", "PR-01"),
    ("Hardware", "Laptops, monitors, printers and other devices", "PR-01"),
    ("Software", "Installation and errors of business applications", "PR-01"),
    ("Access", "Accounts, passwords and permissions", "PR-01"),
]

P = Ticket.Priority
S = Ticket.Status

# title, category, priority, status, created_by, assigned_to,
# created (hours ago), first response (hours after creation), resolved (hours after creation),
# closed (hours after creation)
DEMO_TICKETS = [
    ("Email server down for everyone", "Email", P.CRITICAL, S.CLOSED, "enduser1", "tech1", 72, 0.25, 3, 30),
    ("VPN disconnects every hour", "Network", P.HIGH, S.CLOSED, "enduser2", "tech2", 120, 2, 6, 50),
    ("Laptop is very slow", "Hardware", P.MEDIUM, S.RESOLVED, "enduser1", "tech1", 48, 3, 20, None),
    ("Cannot install accounting software", "Software", P.MEDIUM, S.RESOLVED, "enduser2", "tech2", 60, 5, 30, None),
    ("Password reset request", "Access", P.LOW, S.CLOSED, "enduser1", "tech2", 200, 1, 10, 40),
    ("Printer on 2nd floor not printing", "Hardware", P.LOW, S.IN_PROGRESS, "enduser2", "tech1", 30, 6, None, None),
    ("Shared calendar not syncing", "Email", P.HIGH, S.IN_PROGRESS, "enduser1", "tech2", 10, 1, None, None),
    ("Need access to HR folder", "Access", P.MEDIUM, S.OPEN, "enduser2", None, 2, None, None, None),
]

# Answered surveys for some closed tickets: title, speed, quality, communication, comment
DEMO_SURVEYS = [
    ("Email server down for everyone", 5, 5, 4, "Fixed very quickly, thanks."),
    ("VPN disconnects every hour", 3, 4, 4, ""),
    ("Password reset request", 2, 1, 2, "Took two days and nobody told me what was happening."),
]


class Command(BaseCommand):
    help = "Create deterministic demo users, categories and incidents for local testing and demos."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default=DEFAULT_PASSWORD,
            help=f"Password for newly created demo users (default: {DEFAULT_PASSWORD}).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        users = self._seed_users(options["password"])
        categories = self._seed_categories()
        created_tickets = self._seed_tickets(users, categories)
        self._seed_surveys()
        call_command("load_kpi_targets", stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready: {len(users)} users, {len(categories)} categories, "
            f"{len(DEMO_TICKETS)} tickets ({created_tickets} new), {len(DEMO_SURVEYS)} surveys."
        ))

    def _seed_users(self, password):
        users = {}
        for username, first, last, role, department in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "role": role,
                    "department": department,
                    "email": f"{username}@example.com",
                },
            )
            if created:
                user.set_password(password)
                user.save(update_fields=["password"])
            users[username] = user
        return users

    def _seed_categories(self):
        categories = {}
        for name, description, procedure_code in DEMO_CATEGORIES:
            category, _ = Category.objects.get_or_create(
                name=name,
                defaults={"description": description, "procedure_code": procedure_code},
            )
            categories[name] = category
        return categories

    def _seed_surveys(self):
        for title, speed, quality, communication, comment in DEMO_SURVEYS:
            Survey.objects.get_or_create(
                ticket=Ticket.objects.get(title=title),
                defaults={"speed": speed, "quality": quality, "communication": communication, "comment": comment},
            )

    def _seed_tickets(self, users, categories):
        now = timezone.now()
        created_count = 0
        for (title, category, priority, status, creator, assignee,
             hours_ago, response_h, resolved_h, closed_h) in DEMO_TICKETS:
            ticket, created = Ticket.objects.get_or_create(
                title=title,
                defaults={
                    "description": f"Demo incident: {title}.",
                    "category": categories[category],
                    "priority": priority,
                    "created_by": users[creator],
                },
            )
            created_count += created
            created_at = now - timedelta(hours=hours_ago)

            def after(hours):
                return created_at + timedelta(hours=hours) if hours is not None else None

            ticket.status = status
            ticket.assigned_to = users[assignee] if assignee else None
            ticket.first_response_at = after(response_h)
            ticket.resolved_at = after(resolved_h)
            ticket.closed_at = after(closed_h)
            ticket.apply_sla_deadlines(created_at)
            ticket.save()
            # created_at uses auto_now_add, so it is set with update() after saving.
            Ticket.objects.filter(pk=ticket.pk).update(created_at=created_at)
        return created_count
