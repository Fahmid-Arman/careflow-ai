from django.contrib.auth.forms import UserCreationForm, UserChangeForm

from .models import User


class CustomUserCreationForm(UserCreationForm):
    """
    Form used for registering new users.
    Extends Django's UserCreationForm and adds the 'role', 'email',
    'first_name', and 'last_name' fields.

    Public self-registration is limited to the legacy STUDENT role only.
    Clinic staff roles (and legacy staff roles) must be assigned through
    the Django admin or seed tooling, never through public registration.
    """

    PUBLIC_ROLE_CHOICES = (
        (User.Role.STUDENT.value, User.Role.STUDENT.label),
    )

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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Restrict both the rendered options and server-side validation.
        self.fields['role'].choices = self.PUBLIC_ROLE_CHOICES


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
