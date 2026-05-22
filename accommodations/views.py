from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import AccommodationRequestForm, ApprovalRecordForm
from .models import AccommodationRequest, ApprovalRecord
from audit.utils import log_action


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
            log_action(
                actor=request.user,
                action='ACCOMMODATION_REQUEST_SUBMITTED',
                target=accommodation_request,
                description=(
                    f'Student {request.user.username} submitted '
                    f'{accommodation_request.get_accommodation_type_display()} request'
                ),
            )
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
    Also shows the approval record if one exists.
    - Student: own requests only.
    - Reviewer / Admin: all requests.
    - Support Officer / Advisor: no access.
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

    # Try to get approval record if one exists
    try:
        approval_record = accommodation_request.approval_record
    except ApprovalRecord.DoesNotExist:
        approval_record = None

    return render(request, 'accommodations/accommodation_detail.html', {
        'accommodation_request': accommodation_request,
        'approval_record':       approval_record,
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


# ----------------------------------------------------------------
# Review accommodation request (Reviewer / Admin only)
# ----------------------------------------------------------------
@login_required
def review_accommodation_request_view(request, pk):
    """
    Allows a Reviewer or Admin to approve or reject an accommodation request.
    Creates an ApprovalRecord and updates the AccommodationRequest status.
    """
    if not (request.user.is_reviewer or request.user.is_admin_role):
        messages.warning(request, 'You do not have permission to access this page.')
        return redirect('accounts:login')

    accommodation_request = get_object_or_404(AccommodationRequest, pk=pk)

    # Check if already reviewed
    try:
        accommodation_request.approval_record
        messages.warning(request, 'This accommodation request has already been reviewed.')
        return redirect('accommodations:accommodation_detail', pk=pk)
    except ApprovalRecord.DoesNotExist:
        pass  # not yet reviewed — proceed

    # Check if status is already final
    if not accommodation_request.can_be_reviewed():
        messages.warning(request, 'This accommodation request has already been reviewed.')
        return redirect('accommodations:accommodation_detail', pk=pk)

    if request.method == 'POST':
        form = ApprovalRecordForm(request.POST)
        if form.is_valid():
            approval = form.save(commit=False)
            approval.accommodation_request = accommodation_request
            approval.reviewed_by           = request.user
            approval.save()

            # Update the accommodation request status to match the decision
            accommodation_request.status = approval.decision  # 'APPROVED' or 'REJECTED'
            accommodation_request.save()

            action_name = (
                'ACCOMMODATION_REQUEST_APPROVED'
                if approval.decision == ApprovalRecord.Decision.APPROVED
                else 'ACCOMMODATION_REQUEST_REJECTED'
            )
            log_action(
                actor=request.user,
                action=action_name,
                target=accommodation_request,
                description=(
                    f'{request.user.username} {approval.decision.lower()} '
                    f'accommodation request #{accommodation_request.pk}'
                ),
            )

            if approval.decision == ApprovalRecord.Decision.APPROVED:
                messages.success(request, 'Accommodation request approved successfully!')
            else:
                messages.success(request, 'Accommodation request rejected successfully!')

            return redirect('accommodations:accommodation_detail', pk=pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ApprovalRecordForm()

    return render(request, 'accommodations/review_accommodation.html', {
        'form':                  form,
        'accommodation_request': accommodation_request,
    })
