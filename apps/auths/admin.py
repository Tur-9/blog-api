from django.contrib import admin, messages
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from django.db.models import Count, QuerySet
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import BooleanRadioFilter
from unfold.decorators import action, display
from unfold.forms import AdminPasswordChangeForm

from apps.auths.forms import UserChangeForm, UserCreationForm
from apps.auths.models import User

# Keys for the colored labels (the color is chosen in ``@display(label={...})``)
ACTIVE = "active"
INACTIVE = "inactive"
STAFF = "staff"
NOT_STAFF = "not_staff"


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm

    # Everything below replaces what Django's UserAdmin says about "username".
    ordering = ("email",)
    list_display = ("display_header", "display_active", "display_staff", "display_posts_count")
    search_fields = ("email", "first_name", "last_name")
    list_filter = [
        ("is_active", BooleanRadioFilter),
        ("is_staff", BooleanRadioFilter),
    ]
    list_filter_submit = True
    readonly_fields = ("last_login",)
    warn_unsaved_form = True
    actions = ["activate_users", "deactivate_users"]

    fieldsets = (
        (
            _("Personal info"),
            {"classes": ["tab"], "fields": ("email", "password", "first_name", "last_name")},
        ),
        (
            _("Permissions"),
            {
                "classes": ["tab"],
                "fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions"),
            },
        ),
        (_("Important dates"), {"classes": ["tab"], "fields": ("last_login",)}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ["wide"],
                "fields": ("email", "first_name", "last_name", "password1", "password2"),
            },
        ),
    )

    def get_queryset(self, request: HttpRequest) -> QuerySet[User]:
        # One query counts the posts of every user (no .count() per row).
        return super().get_queryset(request).annotate(posts_count=Count("posts", distinct=True))

    @display(description=_("User"), header=True)
    def display_header(self, obj: User) -> list[str]:
        # [title, subtitle, text inside the circle]
        return [obj.get_full_name() or obj.email, obj.email, obj.get_initials()]

    @display(
        description=_("Active"),
        ordering="is_active",
        label={ACTIVE: "success", INACTIVE: "danger"},
    )
    def display_active(self, obj: User) -> tuple[str, str]:
        return (ACTIVE, _("Active")) if obj.is_active else (INACTIVE, _("Inactive"))

    @display(
        description=_("Staff"),
        ordering="is_staff",
        label={STAFF: "info", NOT_STAFF: "warning"},
    )
    def display_staff(self, obj: User) -> tuple[str, str]:
        return (STAFF, _("Staff")) if obj.is_staff else (NOT_STAFF, _("Not staff"))

    @display(description=_("Posts"), ordering="posts_count")
    def display_posts_count(self, obj: User) -> int:
        return obj.posts_count

    @action(description=_("Activate selected users"), permissions=["change"])
    def activate_users(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        user_ids = list(queryset.values_list("pk", flat=True))
        updated = User.objects.filter(pk__in=user_ids).update(is_active=True)
        self.message_user(request, f"Activated users: {updated}.", messages.SUCCESS)

    @action(description=_("Deactivate selected users"), permissions=["change"])
    def deactivate_users(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        # Never deactivate yourself: you would lock yourself out of the admin.
        user_ids = [pk for pk in queryset.values_list("pk", flat=True) if pk != request.user.pk]
        updated = User.objects.filter(pk__in=user_ids).update(is_active=False)
        self.message_user(request, f"Deactivated users: {updated}.", messages.SUCCESS)


# Group is registered by Django with the plain admin: register it again with Unfold.
admin.site.unregister(Group)


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass
