from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib import messages


# ----------------------------------------------------------------
# Each view:
#   1. Requires login (@login_required)
#   2. Checks the user has the correct role
#   3. Renders a placeholder dashboard template
# ----------------------------------------------------------------

@login_required
def student_dashboard(request):
    """Placeholder dashboard for students."""
    if not request.user.is_student:
        messages.warning(request, 'Access denied. This dashboard is for students only.')
        return redirect('accounts:login')
    return render(request, 'dashboard/student_dashboard.html')


@login_required
def officer_dashboard(request):
    """Placeholder dashboard for support officers."""
    if not request.user.is_support_officer:
        messages.warning(request, 'Access denied. This dashboard is for support officers only.')
        return redirect('accounts:login')
    return render(request, 'dashboard/officer_dashboard.html')


@login_required
def advisor_dashboard(request):
    """Placeholder dashboard for advisors and counselors."""
    if not request.user.is_advisor:
        messages.warning(request, 'Access denied. This dashboard is for advisors only.')
        return redirect('accounts:login')
    return render(request, 'dashboard/advisor_dashboard.html')


@login_required
def reviewer_dashboard(request):
    """Placeholder dashboard for reviewers."""
    if not request.user.is_reviewer:
        messages.warning(request, 'Access denied. This dashboard is for reviewers only.')
        return redirect('accounts:login')
    return render(request, 'dashboard/reviewer_dashboard.html')


@login_required
def admin_dashboard(request):
    """Placeholder dashboard for admins."""
    if not request.user.is_admin_role:
        messages.warning(request, 'Access denied. This dashboard is for admins only.')
        return redirect('accounts:login')
    return render(request, 'dashboard/admin_dashboard.html')
