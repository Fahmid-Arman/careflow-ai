from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages

# Public self-registration is intentionally not offered: clinic staff
# accounts are created through the Django admin or the demo seed command.


# ----------------------------------------------------------------
# Login view
# ----------------------------------------------------------------
def login_view(request):
    """
    Authenticates a user by username and password.
    Redirects to the role-specific dashboard on success.
    """
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            display_name = user.get_full_name() or user.username
            messages.success(request, f'Welcome back, {display_name}!')
            return redirect('home')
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
