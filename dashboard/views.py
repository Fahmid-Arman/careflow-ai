from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.utils import timezone

from accounts.models import User
from cases.models import SupportRequest, CaseAssignment
from appointments.models import Appointment
from accommodations.models import AccommodationRequest, ApprovalRecord
from audit.models import AuditLog
from students.models import StudentProfile


# ----------------------------------------------------------------
# Helper: redirect a wrongly-routed user to their own dashboard
# ----------------------------------------------------------------
def _redirect_wrong_role(request):
    messages.warning(request, 'You do not have permission to access this dashboard.')
    role_to_url = {
        User.Role.STUDENT:         'dashboard:student_dashboard',
        User.Role.SUPPORT_OFFICER: 'dashboard:officer_dashboard',
        User.Role.ADVISOR:         'dashboard:advisor_dashboard',
        User.Role.REVIEWER:        'dashboard:reviewer_dashboard',
        User.Role.ADMIN:           'dashboard:admin_dashboard',
    }
    return redirect(role_to_url.get(request.user.role, 'accounts:login'))


# ----------------------------------------------------------------
# Home redirect view
# ----------------------------------------------------------------
def home_redirect_view(request):
    """Redirects the root URL to the appropriate dashboard or login page."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')
        
    role_to_url = {
        User.Role.STUDENT:         'dashboard:student_dashboard',
        User.Role.SUPPORT_OFFICER: 'dashboard:officer_dashboard',
        User.Role.ADVISOR:         'dashboard:advisor_dashboard',
        User.Role.REVIEWER:        'dashboard:reviewer_dashboard',
        User.Role.ADMIN:           'dashboard:admin_dashboard',
    }
    return redirect(role_to_url.get(request.user.role, 'accounts:login'))


# ----------------------------------------------------------------
# Student dashboard
# ----------------------------------------------------------------
@login_required
def student_dashboard(request):
    """Shows the student's own activity counts."""
    if not request.user.is_student:
        return _redirect_wrong_role(request)

    today = timezone.localdate()
    support_qs       = SupportRequest.objects.filter(student=request.user)
    appointment_qs   = Appointment.objects.filter(student=request.user)
    accommodation_qs = AccommodationRequest.objects.filter(student=request.user)

    context = {
        'my_support_requests_count':             support_qs.count(),
        'my_pending_support_requests_count':     support_qs.filter(
                                                     status=SupportRequest.Status.PENDING
                                                 ).count(),
        'my_appointments_count':                 appointment_qs.count(),
        'my_upcoming_appointments_count':        appointment_qs.filter(
                                                     scheduled_date__gte=today,
                                                     status=Appointment.Status.SCHEDULED,
                                                 ).count(),
        'my_accommodation_requests_count':       accommodation_qs.count(),
        'my_pending_accommodation_requests_count': accommodation_qs.filter(
                                                     status=AccommodationRequest.Status.SUBMITTED
                                                 ).count(),
        'has_student_profile':                   StudentProfile.objects.filter(user=request.user).exists(),
    }
    return render(request, 'dashboard/student_dashboard.html', context)


# ----------------------------------------------------------------
# Support Officer dashboard
# ----------------------------------------------------------------
@login_required
def officer_dashboard(request):
    """Shows system-wide support request counts and recent activity."""
    if not request.user.is_support_officer:
        return _redirect_wrong_role(request)

    context = {
        'pending_support_requests_count':    SupportRequest.objects.filter(
                                                 status=SupportRequest.Status.PENDING
                                             ).count(),
        'in_progress_support_requests_count': SupportRequest.objects.filter(
                                                 status=SupportRequest.Status.IN_PROGRESS
                                             ).count(),
        'resolved_support_requests_count':   SupportRequest.objects.filter(
                                                 status=SupportRequest.Status.RESOLVED
                                             ).count(),
        'total_case_assignments_count':      CaseAssignment.objects.count(),
        'recent_support_requests':           SupportRequest.objects.select_related(
                                                 'student'
                                             ).order_by('-created_at')[:5],
    }
    return render(request, 'dashboard/officer_dashboard.html', context)


# ----------------------------------------------------------------
# Advisor dashboard
# ----------------------------------------------------------------
@login_required
def advisor_dashboard(request):
    """Shows the advisor's own assigned cases and appointment counts."""
    if not request.user.is_advisor:
        return _redirect_wrong_role(request)

    my_cases        = CaseAssignment.objects.filter(assigned_to=request.user)
    my_appointments = Appointment.objects.filter(advisor=request.user)

    context = {
        'my_assigned_cases_count':        my_cases.count(),
        'my_scheduled_appointments_count': my_appointments.filter(
                                               status=Appointment.Status.SCHEDULED
                                           ).count(),
        'my_completed_appointments_count': my_appointments.filter(
                                               status=Appointment.Status.COMPLETED
                                           ).count(),
        'my_cancelled_appointments_count': my_appointments.filter(
                                               status=Appointment.Status.CANCELLED
                                           ).count(),
        'recent_assigned_cases':           my_cases.select_related(
                                               'support_request', 'support_request__student'
                                           ).order_by('-assigned_at')[:5],
    }
    return render(request, 'dashboard/advisor_dashboard.html', context)


# ----------------------------------------------------------------
# Reviewer dashboard
# ----------------------------------------------------------------
@login_required
def reviewer_dashboard(request):
    """Shows accommodation request counts needing review."""
    if not request.user.is_reviewer:
        return _redirect_wrong_role(request)

    all_accommodations = AccommodationRequest.objects.all()

    context = {
        'submitted_accommodations_count':    all_accommodations.filter(
                                                 status=AccommodationRequest.Status.SUBMITTED
                                             ).count(),
        'under_review_accommodations_count': all_accommodations.filter(
                                                 status=AccommodationRequest.Status.UNDER_REVIEW
                                             ).count(),
        'approved_accommodations_count':     all_accommodations.filter(
                                                 status=AccommodationRequest.Status.APPROVED
                                             ).count(),
        'rejected_accommodations_count':     all_accommodations.filter(
                                                 status=AccommodationRequest.Status.REJECTED
                                             ).count(),
        'recent_accommodations':             all_accommodations.select_related(
                                                 'student'
                                             ).order_by('-submitted_at')[:5],
    }
    return render(request, 'dashboard/reviewer_dashboard.html', context)


# ----------------------------------------------------------------
# Admin dashboard
# ----------------------------------------------------------------
@login_required
def admin_dashboard(request):
    """Shows global system totals and recent audit log entries."""
    if not request.user.is_admin_role:
        return _redirect_wrong_role(request)

    context = {
        'total_users_count':                 User.objects.count(),
        'total_students_count':              User.objects.filter(
                                                 role=User.Role.STUDENT
                                             ).count(),
        'total_support_requests_count':      SupportRequest.objects.count(),
        'total_case_assignments_count':      CaseAssignment.objects.count(),
        'total_appointments_count':          Appointment.objects.count(),
        'total_accommodation_requests_count': AccommodationRequest.objects.count(),
        'total_approval_records_count':      ApprovalRecord.objects.count(),
        'total_audit_logs_count':            AuditLog.objects.count(),
        'recent_audit_logs':                 AuditLog.objects.select_related(
                                                 'actor'
                                             ).order_by('-created_at')[:5],
    }
    return render(request, 'dashboard/admin_dashboard.html', context)
