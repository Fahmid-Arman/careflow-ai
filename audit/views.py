from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .models import AuditLog


# ----------------------------------------------------------------
# Audit log list (Admin only)
# ----------------------------------------------------------------
@login_required
def audit_log_list_view(request):
    """Shows all audit log entries — Admin only."""
    if not request.user.is_admin_role:
        messages.warning(request, 'You do not have permission to access this page.')
        return redirect('accounts:login')

    logs = AuditLog.objects.all()
    return render(request, 'audit/audit_log_list.html', {'logs': logs})


# ----------------------------------------------------------------
# Audit log detail (Admin only)
# ----------------------------------------------------------------
@login_required
def audit_log_detail_view(request, pk):
    """Shows details of a single audit log entry — Admin only."""
    if not request.user.is_admin_role:
        messages.warning(request, 'You do not have permission to access this page.')
        return redirect('accounts:login')

    log = get_object_or_404(AuditLog, pk=pk)
    return render(request, 'audit/audit_log_detail.html', {'log': log})
