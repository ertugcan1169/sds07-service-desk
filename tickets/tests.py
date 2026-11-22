from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from tickets.models import Attachment, AuditLog, Category, Comment, Ticket


@pytest.fixture
def users(db):
    end_user = User.objects.create_user(username="alice", password="Password123!", role=User.Role.END_USER)
    other_user = User.objects.create_user(username="bob", password="Password123!", role=User.Role.END_USER)
    tech = User.objects.create_user(username="tech1", password="Password123!", role=User.Role.TECHNICIAN)
    manager = User.objects.create_user(username="mgr1", password="Password123!", role=User.Role.MANAGER)
    admin = User.objects.create_user(username="admin1", password="Password123!", role=User.Role.ADMIN)
    return {
        "end_user": end_user,
        "other_user": other_user,
        "tech": tech,
        "manager": manager,
        "admin": admin,
    }


@pytest.fixture
def category(db):
    return Category.objects.create(name="Network", description="Network and VPN issues")


@pytest.mark.django_db
def test_create_ticket_with_attachment_and_audit_log(client, users, category):
    client.force_login(users["end_user"])
    sample_file = SimpleUploadedFile("error.txt", b"trace log", content_type="text/plain")
    resp = client.post(
        reverse("tickets:ticket_create"),
        {
            "title": "VPN disconnects frequently",
            "description": "Drops every 10 minutes",
            "category": category.id,
            "attachment": sample_file,
        },
    )
    assert resp.status_code == 302
    ticket = Ticket.objects.get()
    assert ticket.number == f"INC-{ticket.pk:05d}"
    assert ticket.status == Ticket.Status.OPEN
    assert ticket.priority == Ticket.Priority.MEDIUM
    assert Attachment.objects.filter(ticket=ticket).count() == 1
    assert AuditLog.objects.filter(object_type="Ticket", object_id=ticket.pk, field="created").exists()


@pytest.mark.django_db
def test_attachment_size_limit_10mb(client, users, category):
    client.force_login(users["end_user"])
    oversized = SimpleUploadedFile("big.bin", b"x" * (10 * 1024 * 1024 + 1))
    resp = client.post(
        reverse("tickets:ticket_create"),
        {
            "title": "Large log",
            "description": "Too big",
            "category": category.id,
            "attachment": oversized,
        },
    )
    assert resp.status_code == 200
    assert Ticket.objects.count() == 0


@pytest.mark.django_db
def test_end_user_sees_only_own_tickets_and_cannot_view_others(client, users, category):
    t1 = Ticket.objects.create(title="Mine", description="d", category=category, created_by=users["end_user"])
    t2 = Ticket.objects.create(title="Not mine", description="d", category=category, created_by=users["other_user"])

    client.force_login(users["end_user"])
    resp = client.get(reverse("tickets:ticket_list"))
    content = resp.content.decode()
    assert t1.number in content
    assert t2.number not in content

    resp_forbidden = client.get(reverse("tickets:ticket_detail", args=[t2.pk]))
    assert resp_forbidden.status_code == 403


@pytest.mark.django_db
def test_internal_notes_hidden_from_end_user(client, users, category):
    ticket = Ticket.objects.create(
        title="Printer jam",
        description="Floor 2",
        category=category,
        created_by=users["end_user"],
        assigned_to=users["tech"],
    )
    client.force_login(users["tech"])
    client.post(
        reverse("tickets:ticket_add_comment", args=[ticket.pk]),
        {"text": "Internal root cause note", "is_internal": "on"},
    )
    client.post(
        reverse("tickets:ticket_add_comment", args=[ticket.pk]),
        {"text": "Public update for user"},
    )
    assert Comment.objects.filter(ticket=ticket).count() == 2

    client.force_login(users["end_user"])
    resp = client.get(reverse("tickets:ticket_detail", args=[ticket.pk]))
    html = resp.content.decode()
    assert "Public update for user" in html
    assert "Internal root cause note" not in html


@pytest.mark.django_db
def test_status_transitions_and_audit_trail(client, users, category):
    ticket = Ticket.objects.create(
        title="Email sync",
        description="Outlook error",
        category=category,
        created_by=users["end_user"],
    )
    client.force_login(users["manager"])
    # Disallowed jump OPEN -> RESOLVED
    client.post(
        reverse("tickets:ticket_update", args=[ticket.pk]),
        {
            "category": category.id,
            "priority": Ticket.Priority.HIGH,
            "assigned_to": users["tech"].id,
            "status": Ticket.Status.RESOLVED,
        },
    )
    ticket.refresh_from_db()
    assert ticket.status == Ticket.Status.OPEN

    # Allowed OPEN -> IN_PROGRESS
    client.post(
        reverse("tickets:ticket_update", args=[ticket.pk]),
        {
            "category": category.id,
            "priority": Ticket.Priority.HIGH,
            "assigned_to": users["tech"].id,
            "status": Ticket.Status.IN_PROGRESS,
        },
    )
    ticket.refresh_from_db()
    assert ticket.status == Ticket.Status.IN_PROGRESS
    assert ticket.assigned_to == users["tech"]
    assert AuditLog.objects.filter(object_type="Ticket", object_id=ticket.pk, field="status").exists()


@pytest.mark.django_db
def test_reopen_within_7_days_and_blocked_after_7_days(client, users, category):
    ticket = Ticket.objects.create(
        title="Wi-Fi drop",
        description="Room 101",
        category=category,
        created_by=users["end_user"],
        status=Ticket.Status.RESOLVED,
        resolved_at=timezone.now() - timedelta(days=3),
    )
    client.force_login(users["end_user"])
    client.post(reverse("tickets:ticket_reopen", args=[ticket.pk]))
    ticket.refresh_from_db()
    assert ticket.status == Ticket.Status.IN_PROGRESS

    # Simulate resolved > 7 days ago
    ticket.status = Ticket.Status.RESOLVED
    ticket.resolved_at = timezone.now() - timedelta(days=8)
    ticket.save()

    client.post(reverse("tickets:ticket_reopen", args=[ticket.pk]))
    ticket.refresh_from_db()
    assert ticket.status == Ticket.Status.RESOLVED
