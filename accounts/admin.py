from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Service desk", {"fields": ("role", "department")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Service desk", {"fields": ("role", "department")}),)
    list_display = ("username", "first_name", "last_name", "role", "is_active")
    list_filter = ("role", "is_active")
