from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CaseAssignmentForm, SupportRequestForm
from .models import CaseAssignment, SupportRequest
from audit.utils import log_action


# ----------------------------------------------------------------
# Submit support request (Student only)
# ----------------------------------------------------------------
@login_required
def submit_support_request_view(request):
    if not request.user.is_student:
        messages.warning(request, 'Only students can submit support requests.')
        return redirect('accounts:login')

    if request.method == 'POST':
        form = SupportRequestForm(request.POST)
        if form.is_valid():
            support_request = form.save(commit=False)
            support_request.student = request.user
            support_request.save()
            log_action(
                actor=request.user,
                action='SUPPORT_REQUEST_SUBMITTED',
                target=support_request,
                description=(
                    f'Student {request.user.username} submitted support request: '
                    f'{support_request.subject}'
                ),
            )
            messages.success(request, 'Support request submitted successfully!')
            return redirect('cases:my_support_requests')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = SupportRequestForm()

    return render(request, 'cases/support_request_form.html', {'form': form})


# ----------------------------------------------------------------
# My support requests (Student only)
# ----------------------------------------------------------------
@login_required
def my_support_requests_view(request):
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
    support_request = get_object_or_404(SupportRequest, pk=pk)

    if request.user.is_student:
        if support_request.student != request.user:
            messages.warning(request, 'You do not have permission to view this request.')
            return redirect('cases:my_support_requests')
    elif request.user.is_support_officer or request.user.is_admin_role:
        pass  # full access
    elif request.user.is_advisor:
        # Advisors can view requests assigned to them
        try:
            if support_request.case_assignment.assigned_to != request.user:
                messages.warning(request, 'You can only view cases assigned to you.')
                return redirect('cases:assigned_cases')
        except CaseAssignment.DoesNotExist:
            messages.warning(request, 'You do not have permission to view this request.')
            return redirect('cases:assigned_cases')
    else:
        messages.warning(request, 'You do not have permission to view this request.')
        return redirect('accounts:login')

    # Try to get the assignment if it exists
    try:
        assignment = support_request.case_assignment
    except CaseAssignment.DoesNotExist:
        assignment = None

    return render(request, 'cases/support_request_detail.html', {
        'support_request': support_request,
        'assignment':      assignment,
    })


# ----------------------------------------------------------------
# All support requests (Support Officer / Admin only)
# ----------------------------------------------------------------
@login_required
def all_support_requests_view(request):
    if not (request.user.is_support_officer or request.user.is_admin_role):
        messages.warning(request, 'You do not have permission to view all support requests.')
        return redirect('accounts:login')

    support_requests = SupportRequest.objects.all()
    return render(request, 'cases/all_support_requests.html', {
        'support_requests': support_requests
    })


# ----------------------------------------------------------------
# Assign a case (Support Officer / Admin only)
# ----------------------------------------------------------------
@login_required
def assign_case_view(request, pk):
    """
    Allows a Support Officer or Admin to assign a PENDING support request
    to an Advisor. Creates a CaseAssignment and updates the request status
    to IN_PROGRESS.
    """
    if not (request.user.is_support_officer or request.user.is_admin_role):
        messages.warning(request, 'Only support officers or admins can assign cases.')
        return redirect('accounts:login')

    support_request = get_object_or_404(SupportRequest, pk=pk)

    # Check if already assigned
    try:
        support_request.case_assignment
        messages.warning(request, 'This request has already been assigned to an advisor.')
        return redirect('cases:detail', pk=pk)
    except CaseAssignment.DoesNotExist:
        pass  # not yet assigned — proceed

    # Only PENDING requests can be assigned
    if support_request.status != SupportRequest.Status.PENDING:
        messages.warning(request, 'Only PENDING support requests can be assigned.')
        return redirect('cases:detail', pk=pk)

    if request.method == 'POST':
        form = CaseAssignmentForm(request.POST)
        if form.is_valid():
            assignment = form.save(commit=False)
            assignment.support_request = support_request
            assignment.assigned_by = request.user
            assignment.save()

            # Update the support request status
            support_request.status = SupportRequest.Status.IN_PROGRESS
            support_request.save()

            log_action(
                actor=request.user,
                action='CASE_ASSIGNED',
                target=assignment,
                description=(
                    f'Case #{support_request.pk} assigned to '
                    f'{assignment.assigned_to.username} by {request.user.username}'
                ),
            )

            advisor_name = (
                assignment.assigned_to.get_full_name()
                or assignment.assigned_to.username
            )
            messages.success(request, f'Case assigned successfully to {advisor_name}!')
            return redirect('cases:detail', pk=pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CaseAssignmentForm()

    return render(request, 'cases/case_assignment_form.html', {
        'form':            form,
        'support_request': support_request,
    })


# ----------------------------------------------------------------
# Assigned cases (Advisor only)
# ----------------------------------------------------------------
@login_required
def assigned_cases_view(request):
    """
    Shows the logged-in Advisor's assigned cases.
    """
    if not request.user.is_advisor:
        messages.warning(request, 'Only advisors can view assigned cases.')
        return redirect('accounts:login')

    assignments = CaseAssignment.objects.filter(
        assigned_to=request.user
    ).select_related('support_request', 'support_request__student')

    return render(request, 'cases/assigned_cases.html', {
        'assignments': assignments
    })
