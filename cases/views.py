from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import SupportRequestForm
from .models import SupportRequest


# ----------------------------------------------------------------
# Submit support request (Student only)
# ----------------------------------------------------------------
@login_required
def submit_support_request_view(request):
    """
    Allows a logged-in student to submit a new support request.
    Non-students are redirected away.
    """
    if not request.user.is_student:
        messages.warning(request, 'Only students can submit support requests.')
        return redirect('accounts:login')

    if request.method == 'POST':
        form = SupportRequestForm(request.POST)
        if form.is_valid():
            support_request = form.save(commit=False)
            support_request.student = request.user   # link to the logged-in student
            support_request.save()
            messages.success(request, 'Support request submitted successfully!')
            return redirect('cases:my_support_requests')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = SupportRequestForm()

    return render(request, 'cases/support_request_form.html', {'form': form})


# ----------------------------------------------------------------
# My support requests (Student only — own requests)
# ----------------------------------------------------------------
@login_required
def my_support_requests_view(request):
    """
    Shows the logged-in student's own support requests, newest first.
    """
    if not request.user.is_student:
        messages.warning(request, 'Only students can view their own support requests.')
        return redirect('accounts:login')

    support_requests = SupportRequest.objects.filter(student=request.user)
    return render(request, 'cases/my_support_requests.html', {
        'support_requests': support_requests
    })


# ----------------------------------------------------------------
# Support request detail
# ----------------------------------------------------------------
@login_required
def support_request_detail_view(request, pk):
    """
    Shows the details of a single support request.
    - Students can only view their own request.
    - Support Officers and Admins can view any request.
    - All other roles are redirected.
    """
    support_request = get_object_or_404(SupportRequest, pk=pk)

    if request.user.is_student:
        # Students may only see their own requests
        if support_request.student != request.user:
            messages.warning(request, 'You do not have permission to view this request.')
            return redirect('cases:my_support_requests')
    elif request.user.is_support_officer or request.user.is_admin_role:
        pass  # full access
    else:
        messages.warning(request, 'You do not have permission to view this request.')
        return redirect('accounts:login')

    return render(request, 'cases/support_request_detail.html', {
        'support_request': support_request
    })


# ----------------------------------------------------------------
# All support requests (Support Officer / Admin only)
# ----------------------------------------------------------------
@login_required
def all_support_requests_view(request):
    """
    Shows all support requests in the system.
    Only accessible to Support Officers and Admins.
    """
    if not (request.user.is_support_officer or request.user.is_admin_role):
        messages.warning(request, 'You do not have permission to view all support requests.')
        return redirect('accounts:login')

    support_requests = SupportRequest.objects.all()
    return render(request, 'cases/all_support_requests.html', {
        'support_requests': support_requests
    })
