from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Person, Role, User


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active", "is_system")
    list_filter = ("is_active", "is_system")
    search_fields = ("name", "code")


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "identification_type",
        "identification_number",
        "email",
        "mobile",
    )
    search_fields = ("first_name", "first_lastname", "identification_number", "email")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "display_name", "email", "is_active", "is_staff")
    search_fields = ("username", "email", "person__first_name", "person__first_lastname")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Datos SISAM", {"fields": ("person", "roles", "must_change_password")}),
    )
    filter_horizontal = ("roles", "groups", "user_permissions")
