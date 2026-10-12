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
