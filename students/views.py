from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import StudentProfileForm
from .models import StudentProfile


def _student_only(request):
    """
    Helper: returns True if the logged-in user is a Student.
    Used to block other roles from accessing student profile views.
    """
    return request.user.is_student


# ----------------------------------------------------------------
# Profile detail view
# ----------------------------------------------------------------
@login_required
def profile_detail_view(request):
    """
    Shows the logged-in student's profile details.
    Only students can access this view.
    If the student has no profile yet, redirect them to the create/edit form.
    """
    if not _student_only(request):
        messages.warning(request, 'Only students can access the student profile page.')
        return redirect('accounts:login')

    # Try to get the student's own profile
    try:
        profile = request.user.student_profile
    except StudentProfile.DoesNotExist:
        messages.info(request, 'You have not created your profile yet. Please fill in your details.')
        return redirect('students:profile_edit')

    return render(request, 'students/profile_detail.html', {'profile': profile})


# ----------------------------------------------------------------
# Profile create / update view
# ----------------------------------------------------------------
@login_required
def profile_create_or_update_view(request):
    """
    Allows a logged-in student to create or update their profile.
    - If no profile exists: shows an empty form (create mode).
    - If profile exists: shows a pre-filled form (update mode).
    Only students can access this view.
    """
    if not _student_only(request):
        messages.warning(request, 'Only students can create or edit a student profile.')
        return redirect('accounts:login')

    # Check if a profile already exists for this user
    try:
        profile = request.user.student_profile
        is_creating = False
    except StudentProfile.DoesNotExist:
        profile = None
        is_creating = True

    if request.method == 'POST':
        # Bind the form to the existing profile (if any) or create a new one
        form = StudentProfileForm(request.POST, instance=profile)
        if form.is_valid():
            new_profile = form.save(commit=False)
            new_profile.user = request.user   # Link profile to the logged-in student
            new_profile.save()
            if is_creating:
                messages.success(request, 'Profile created successfully!')
            else:
                messages.success(request, 'Profile updated successfully!')
            return redirect('students:profile_detail')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = StudentProfileForm(instance=profile)

    return render(request, 'students/profile_form.html', {
        'form':        form,
        'is_creating': is_creating,
    })
