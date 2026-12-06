"""Satisfaction survey and analysis (FR-27, FR-28, FR-29, FR-37, FR-39; ISO 9001:2015 clause 9.1.2)."""
import pytest
from django.urls import reverse

from accounts.models import User
from quality.models import Survey
from tickets.models import Category, Ticket

PASSWORD = "Password123!"


@pytest.fixture
def data(db):
    end_user = User.objects.create_user(username="sv_eu", password=PASSWORD, role=User.Role.END_USER)
    other = User.objects.create_user(username="sv_eu2", password=PASSWORD, role=User.Role.END_USER)
    tech = User.objects.create_user(username="sv_tech", password=PASSWORD, role=User.Role.TECHNICIAN)
    manager = User.objects.create_user(username="sv_mgr", password=PASSWORD, role=User.Role.MANAGER)
    category = Category.objects.create(name="Email")
    ticket = Ticket.objects.create(
        title="Mailbox full", description="d", category=category, created_by=end_user,
        assigned_to=tech, status=Ticket.Status.CLOSED,
    )
    return {"end_user": end_user, "other": other, "tech": tech, "manager": manager,
            "category": category, "ticket": ticket}


def _answer(client, ticket, speed=4, quality=4, communication=5, comment=""):
    return client.post(
        reverse("quality:survey_answer", args=[ticket.pk]),
        {"speed": speed, "quality": quality, "communication": communication, "comment": comment},
    )


@pytest.mark.parametrize("ratings, expected", [
    ((4, 4, 5), 4),  # 4.33 -> 4
    ((4, 5, 5), 5),  # 4.67 -> 5
    ((1, 2, 2), 2),  # 1.67 -> 2
    ((1, 1, 2), 1),  # 1.33 -> 1
    ((5, 5, 5), 5),
])
def test_overall_is_rounded_average_of_three_ratings(ratings, expected):
    assert Survey.overall_rating(*ratings) == expected


def test_end_user_answers_survey_for_closed_ticket(client, data):
    client.force_login(data["end_user"])
    response = _answer(client, data["ticket"], 4, 4, 5, "Good")

    survey = Survey.objects.get(ticket=data["ticket"])
    assert response.status_code == 302
    assert (survey.speed, survey.quality, survey.communication, survey.overall) == (4, 4, 5, 4)
    assert survey.comment == "Good"
    assert survey.answered_at is not None


def test_ticket_page_offers_survey_only_until_answered(client, data):
    client.force_login(data["end_user"])
    url = reverse("quality:survey_answer", args=[data["ticket"].pk])
    detail = reverse("tickets:ticket_detail", args=[data["ticket"].pk])

    assert url in client.get(detail).content.decode()
    _answer(client, data["ticket"])
    assert url not in client.get(detail).content.decode()


def test_survey_can_be_answered_only_once(client, data):
    client.force_login(data["end_user"])
    _answer(client, data["ticket"], 5, 5, 5)
    _answer(client, data["ticket"], 1, 1, 1)

    assert Survey.objects.filter(ticket=data["ticket"]).count() == 1
    assert Survey.objects.get(ticket=data["ticket"]).overall == 5


def test_only_ticket_creator_can_answer(client, data):
    client.force_login(data["other"])
    assert _answer(client, data["ticket"]).status_code == 403
    assert not Survey.objects.exists()


def test_survey_not_available_before_ticket_is_closed(client, data):
    data["ticket"].status = Ticket.Status.RESOLVED
    data["ticket"].save()
    client.force_login(data["end_user"])
    _answer(client, data["ticket"])
    assert not Survey.objects.exists()


@pytest.mark.parametrize("role", ["end_user", "tech"])
def test_results_page_is_for_manager_only(client, data, role):
    client.force_login(data[role])
    assert client.get(reverse("quality:satisfaction_results")).status_code == 403


def test_results_show_low_ratings_and_averages(client, data):
    Survey.objects.create(ticket=data["ticket"], speed=1, quality=2, communication=2, comment="Too slow")
    good_ticket = Ticket.objects.create(
        title="Printer", description="d", category=data["category"], created_by=data["end_user"],
        assigned_to=data["tech"], status=Ticket.Status.CLOSED,
    )
    Survey.objects.create(ticket=good_ticket, speed=5, quality=5, communication=4)

    client.force_login(data["manager"])
    response = client.get(reverse("quality:satisfaction_results"))
    page = response.content.decode()
    breakdown = response.context["breakdown"]

    assert [s.ticket for s in response.context["low_ratings"]] == [data["ticket"]]
    assert "Too slow" in page
    assert f"source_reference={data['ticket'].number}" in page  # FR-40: corrective action from low rating
    assert dict(breakdown["per_question"])["Overall"] == 3.5  # (2 + 5) / 2
    assert breakdown["per_technician"] == [{"name": "sv_tech", "avg": 3.5, "count": 2}]
    assert breakdown["per_category"] == [{"name": "Email", "avg": 3.5, "count": 2}]


def test_results_filter_by_rating_and_category(client, data):
    Survey.objects.create(ticket=data["ticket"], speed=1, quality=1, communication=1, comment="bad one")
    other_category = Category.objects.create(name="Network")
    ticket2 = Ticket.objects.create(
        title="VPN", description="d", category=other_category, created_by=data["end_user"],
        status=Ticket.Status.CLOSED,
    )
    Survey.objects.create(ticket=ticket2, speed=5, quality=5, communication=5, comment="great one")
    client.force_login(data["manager"])
    url = reverse("quality:satisfaction_results")

    low = client.get(url, {"rating": "low"}).context["surveys"]
    assert [s.ticket for s in low] == [data["ticket"]]
    network = client.get(url, {"category": other_category.pk}).context["surveys"]
    assert [s.ticket for s in network] == [ticket2]
