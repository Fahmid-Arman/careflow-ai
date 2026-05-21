from django.contrib.auth.forms import UserCreationForm, UserChangeForm

from .models import User


class CustomUserCreationForm(UserCreationForm):
    """
    Form used for registering new users.
    Extends Django's UserCreationForm and adds the 'role', 'email',
    'first_name', and 'last_name' fields.

    This form will be used in the registration view (Commit 4).
    """

    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            'username',
            'email',
            'first_name',
            'last_name',
            'role',
            'password1',
            'password2',
        )


class CustomUserChangeForm(UserChangeForm):
    """
    Form used for editing existing users (mainly in the admin panel).
    Extends Django's UserChangeForm and includes the 'role' field.
    """

    class Meta(UserChangeForm.Meta):
        model = User
        fields = (
            'username',
            'email',
            'first_name',
            'last_name',
            'role',
        )
