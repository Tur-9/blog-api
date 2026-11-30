"""Admin forms for the custom user (it has no ``username`` field)."""
from unfold.forms import UserChangeForm as UnfoldUserChangeForm
from unfold.forms import UserCreationForm as UnfoldUserCreationForm

from apps.auths.models import User

CREATION_FORM_FIELDS = ("email", "first_name", "last_name")


class UserCreationForm(UnfoldUserCreationForm):
    """"Add user" form: email, first name, last name, password twice."""

    class Meta(UnfoldUserCreationForm.Meta):
        model = User
        fields = CREATION_FORM_FIELDS


class UserChangeForm(UnfoldUserChangeForm):
    class Meta(UnfoldUserChangeForm.Meta):
        model = User
