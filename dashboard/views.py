from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def home_view(request):
    """Minimal landing page for the CareFlow AI backend.

    Anonymous visitors are redirected to the login page; any authenticated
    user gets a small landing page pointing at the API and, for admins, the
    Django admin and audit log viewer.
    """
    return render(request, 'dashboard/home.html')
