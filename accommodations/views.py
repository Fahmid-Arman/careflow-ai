from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import AccommodationRequestForm
from .models import AccommodationRequest


# ----------------------------------------------------------------
# Submit accommodation request (Student only)
# ----------------------------------------------------------------
@login_required
def submit_accommodation_request_view(request):
    """Allows a student to submit a new accommodation request."""
    if not request.user.is_student:
        messages.warning(request, 'You do not have permission to access this page.')
        return redirect('accounts:login')

    if request.method == 'POST':
        form = AccommodationRequestForm(request.POST)
        if form.is_valid():
            accommodation_request = form.save(commit=False)
            accommodation_request.student = request.user
            accommodation_request.status  = AccommodationRequest.Status.SUBMITTED
            accommodation_request.save()
            messages.success(request, 'Accommodation request submitted successfully!')
            return redirect('accommodations:my_accommodations')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = AccommodationRequestForm()

    return render(request, 'accommodations/accommodation_form.html', {'form': form})


# ----------------------------------------------------------------
# My accommodation requests (Student only)
# ----------------------------------------------------------------
@login_required
def my_accommodation_requests_view(request):
    """Shows the logged-in student's accommodation requests."""
    if not request.user.is_student:
        messages.warning(request, 'You do not have permission to access this page.')
        return redirect('accounts:login')

    accommodation_requests = AccommodationRequest.objects.filter(student=request.user)
    return render(request, 'accommodations/my_accommodations.html', {
        'accommodation_requests': accommodation_requests
    })


# ----------------------------------------------------------------
# Accommodation request detail
# ----------------------------------------------------------------
@login_required
def accommodation_request_detail_view(request, pk):
    """
    Shows details of a single accommodation request.
    - Student: own requests only.
    - Reviewer: all requests.
    - Admin: all requests.
    - Support Officer / Advisor: no access at this stage.
    """
    accommodation_request = get_object_or_404(AccommodationRequest, pk=pk)

    if request.user.is_student:
        if accommodation_request.student != request.user:
            messages.warning(request, 'You do not have permission to view this request.')
            return redirect('accommodations:my_accommodations')
    elif request.user.is_reviewer or request.user.is_admin_role:
        pass  # full access
    else:
        messages.warning(request, 'You do not have permission to access this page.')
        return redirect('accounts:login')

    return render(request, 'accommodations/accommodation_detail.html', {
        'accommodation_request': accommodation_request
    })


# ----------------------------------------------------------------
# All accommodation requests (Reviewer / Admin only)
# ----------------------------------------------------------------
@login_required
def all_accommodation_requests_view(request):
    """Shows all accommodation requests — for Reviewers and Admins."""
    if not (request.user.is_reviewer or request.user.is_admin_role):
        messages.warning(request, 'You do not have permission to access this page.')
        return redirect('accounts:login')

    accommodation_requests = AccommodationRequest.objects.all()
    return render(request, 'accommodations/all_accommodations.html', {
        'accommodation_requests': accommodation_requests
    })
