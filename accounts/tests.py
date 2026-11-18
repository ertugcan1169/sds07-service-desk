import pytest
from django.urls import reverse

from accounts.models import User


@pytest.mark.django_db
def test_home_requires_login(client):
    response = client.get(reverse("home"))
    assert response.status_code == 302
    assert reverse("login") in response.url


@pytest.mark.django_db
def test_logged_in_user_sees_role(client):
    User.objects.create_user(username="tech1", password="pass12345", role=User.Role.TECHNICIAN)
    client.login(username="tech1", password="pass12345")
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert "Technician" in response.content.decode()


@pytest.mark.django_db
def test_default_role_is_end_user():
    user = User.objects.create_user(username="emp1", password="pass12345")
    assert user.role == User.Role.END_USER


@pytest.mark.django_db
@pytest.mark.parametrize("role", [User.Role.END_USER, User.Role.TECHNICIAN, User.Role.MANAGER])
def test_non_admin_cannot_access_user_management(client, role):
    User.objects.create_user(username="u1", password="pass12345", role=role)
    client.login(username="u1", password="pass12345")
    assert client.get(reverse("accounts:user_list")).status_code == 403
    assert client.get(reverse("accounts:user_create")).status_code == 403


@pytest.mark.django_db
def test_admin_can_create_edit_and_deactivate_user(client):
    User.objects.create_user(username="sysadmin", password="pass12345", role=User.Role.ADMIN)
    client.login(username="sysadmin", password="pass12345")

    create_resp = client.post(
        reverse("accounts:user_create"),
        {
            "username": "selin_test",
            "first_name": "Selin",
            "last_name": "Sahin",
            "email": "selin@example.com",
            "role": User.Role.TECHNICIAN,
            "department": "IT Support",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert create_resp.status_code == 302
    created = User.objects.get(username="selin_test")
    assert created.role == User.Role.TECHNICIAN

    edit_resp = client.post(
        reverse("accounts:user_edit", args=[created.pk]),
        {
            "first_name": "Ayse Selin",
            "last_name": "Sahin",
            "email": "selin@example.com",
            "role": User.Role.MANAGER,
            "department": "Service Desk",
            "is_active": True,
        },
    )
    assert edit_resp.status_code == 302
    created.refresh_from_db()
    assert created.role == User.Role.MANAGER

    toggle_resp = client.post(reverse("accounts:user_toggle_active", args=[created.pk]))
    assert toggle_resp.status_code == 302
    created.refresh_from_db()
    assert created.is_active is False


@pytest.mark.django_db
def test_admin_cannot_deactivate_self(client):
    admin_user = User.objects.create_user(username="sysadmin", password="pass12345", role=User.Role.ADMIN)
    client.login(username="sysadmin", password="pass12345")
    resp = client.post(reverse("accounts:user_toggle_active", args=[admin_user.pk]))
    assert resp.status_code == 302
    admin_user.refresh_from_db()
    assert admin_user.is_active is True
