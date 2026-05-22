from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render

from cases.models import CaseAssignment
from .forms import AppointmentForm
from .models import Appointment
from audit.utils import log_action


# ----------------------------------------------------------------
# Schedule appointment (Advisor only)
# ----------------------------------------------------------------
@login_required
def schedule_appointment_view(request, case_assignment_pk):
    """
    Allows an Advisor to schedule an appointment for a case assigned to them.
    """
    if not request.user.is_advisor:
        messages.warning(request, 'Only advisors can schedule appointments.')
        return redirect('accounts:login')

    case_assignment = get_object_or_404(CaseAssignment, pk=case_assignment_pk)

    # Advisor may only schedule for their OWN assigned case
    if case_assignment.assigned_to != request.user:
        messages.warning(request, 'You can only schedule appointments for your assigned cases.')
        return redirect('cases:assigned_cases')

    if request.method == 'POST':
        form = AppointmentForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.case_assignment = case_assignment
            appointment.student         = case_assignment.support_request.student
            appointment.advisor         = request.user
            # Run full model validation (past date, conflict checks, etc.)
            try:
                appointment.full_clean()
            except ValidationError as e:
                if hasattr(e, 'message_dict'):
                    for field, errs in e.message_dict.items():
                        for err in errs:
                            messages.error(request, err)
                else:
                    messages.error(request, str(e))
            else:
                appointment.save()
                log_action(
                    actor=request.user,
                    action='APPOINTMENT_SCHEDULED',
                    target=appointment,
                    description=(
                        f'Advisor {request.user.username} scheduled appointment '
                        f'for {appointment.student.username} on {appointment.scheduled_date}'
                    ),
                )
                messages.success(request, 'Appointment scheduled successfully!')
                return redirect('appointments:appointment_detail', pk=appointment.pk)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = AppointmentForm()

    return render(request, 'appointments/appointment_form.html', {
        'form':            form,
        'case_assignment': case_assignment,
    })


# ----------------------------------------------------------------
# My appointments (Student only)
# ----------------------------------------------------------------
@login_required
def my_appointments_view(request):
    """Shows the logged-in student's appointments."""
    if not request.user.is_student:
        messages.warning(request, 'Only students can view their appointments.')
        return redirect('accounts:login')

    appointments = Appointment.objects.filter(student=request.user)
    return render(request, 'appointments/my_appointments.html', {
        'appointments': appointments
    })


# ----------------------------------------------------------------
# Advisor appointments (Advisor only)
# ----------------------------------------------------------------
@login_required
def advisor_appointments_view(request):
    """Shows appointments scheduled by the logged-in advisor."""
    if not request.user.is_advisor:
        messages.warning(request, 'Only advisors can view this page.')
        return redirect('accounts:login')

    appointments = Appointment.objects.filter(advisor=request.user)
    return render(request, 'appointments/advisor_appointments.html', {
        'appointments': appointments
    })


# ----------------------------------------------------------------
# All appointments (Support Officer / Admin only)
# ----------------------------------------------------------------
@login_required
def all_appointments_view(request):
    """Shows all appointments — for Support Officers and Admins."""
    if not (request.user.is_support_officer or request.user.is_admin_role):
        messages.warning(request, 'You do not have permission to view all appointments.')
        return redirect('accounts:login')

    appointments = Appointment.objects.all()
    return render(request, 'appointments/all_appointments.html', {
        'appointments': appointments
    })


# ----------------------------------------------------------------
# Appointment detail
# ----------------------------------------------------------------
@login_required
def appointment_detail_view(request, pk):
    """
    Shows details of a single appointment.
    - Student: own appointments only.
    - Advisor: own appointments only.
    - Support Officer / Admin: any appointment.
    - Reviewer: no access.
    """
    appointment = get_object_or_404(Appointment, pk=pk)

    if request.user.is_student:
        if appointment.student != request.user:
            messages.warning(request, 'You do not have permission to view this appointment.')
            return redirect('appointments:my_appointments')
    elif request.user.is_advisor:
        if appointment.advisor != request.user:
            messages.warning(request, 'You can only view your own appointments.')
            return redirect('appointments:advisor_appointments')
    elif request.user.is_support_officer or request.user.is_admin_role:
        pass  # full access
    else:
        messages.warning(request, 'You do not have permission to view this appointment.')
        return redirect('accounts:login')

    return render(request, 'appointments/appointment_detail.html', {
        'appointment': appointment
    })
