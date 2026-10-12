from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        END_USER = "END_USER", "End user"
        TECHNICIAN = "TECHNICIAN", "Technician"
        MANAGER = "MANAGER", "Service desk manager"
        ADMIN = "ADMIN", "System administrator"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.END_USER)
    department = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"
