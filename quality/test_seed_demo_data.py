import pytest
from django.core.management import call_command

from accounts.models import User
from quality.management.commands.seed_demo_data import DEMO_CATEGORIES, DEMO_TICKETS, DEMO_USERS
from quality.models import KPITarget
from tickets.models import Category, Ticket


@pytest.mark.django_db
def test_seed_demo_data_creates_users_categories_and_tickets():
    call_command("seed_demo_data")

    assert User.objects.count() == len(DEMO_USERS)
    assert set(User.objects.values_list("role", flat=True)) == set(User.Role.values)
    assert Category.objects.count() == len(DEMO_CATEGORIES)
    assert Ticket.objects.count() == len(DEMO_TICKETS)
    assert KPITarget.objects.count() == 8

    closed = Ticket.objects.get(title="Email server down for everyone")
    assert closed.status == Ticket.Status.CLOSED
    assert closed.created_at < closed.first_response_at < closed.resolved_at < closed.closed_at
    assert closed.response_due is not None and closed.resolution_due is not None

    open_ticket = Ticket.objects.get(title="Need access to HR folder")
    assert open_ticket.assigned_to is None
    assert open_ticket.resolved_at is None


@pytest.mark.django_db
def test_seed_demo_data_is_repeatable_and_users_can_log_in(client):
    call_command("seed_demo_data")
    call_command("seed_demo_data")

    assert User.objects.count() == len(DEMO_USERS)
    assert Ticket.objects.count() == len(DEMO_TICKETS)
    assert client.login(username="manager1", password="Demo12345!")
