from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages

from .forms import CustomUserCreationForm
from .models import User


# ----------------------------------------------------------------
# Helper: get the correct dashboard URL for a user's role
# ----------------------------------------------------------------
def get_role_redirect(user):
    """
    Returns the named URL for the user's role-specific dashboard.
    Used after a successful login or registration.

    Roles without a legacy dashboard (the clinic staff roles) fall back to
    the logout route: the legacy HTML UI does not serve them, and any other
    fallback would bounce them between login and a dashboard forever.
    """
    redirects = {
        User.Role.STUDENT:         'dashboard:student_dashboard',
        User.Role.SUPPORT_OFFICER: 'dashboard:officer_dashboard',
        User.Role.ADVISOR:         'dashboard:advisor_dashboard',
        User.Role.REVIEWER:        'dashboard:reviewer_dashboard',
        User.Role.ADMIN:           'dashboard:admin_dashboard',
    }
    return redirects.get(user.role, 'accounts:logout')


# ----------------------------------------------------------------
# Registration view
# ----------------------------------------------------------------
def register_view(request):
    """
    Displays the registration form and creates a new user account.
    Redirects to login after successful registration.
    """
    # Already logged-in users should not see the register page
    if request.user.is_authenticated:
        return redirect(get_role_redirect(request.user))

    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Account created successfully! Please log in.'
            )
            return redirect('accounts:login')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomUserCreationForm()

    return render(request, 'accounts/register.html', {'form': form})


# ----------------------------------------------------------------
# Login view
# ----------------------------------------------------------------
def login_view(request):
    """
    Authenticates a user by username and password.
    Redirects to the role-specific dashboard on success.
    """
    if request.user.is_authenticated:
        return redirect(get_role_redirect(request.user))

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            display_name = user.get_full_name() or user.username
            messages.success(request, f'Welcome back, {display_name}!')
            return redirect(get_role_redirect(user))
        else:
            messages.error(request, 'Invalid username or password. Please try again.')

    return render(request, 'accounts/login.html')


# ----------------------------------------------------------------
# Logout view
# ----------------------------------------------------------------
def logout_view(request):
    """
    Logs the user out and redirects to the login page.
    """
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('accounts:login')
