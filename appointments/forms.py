from django import forms

from .models import Appointment


class AppointmentForm(forms.ModelForm):
    """
    Form for Advisors to schedule an appointment.
    'case_assignment', 'student', and 'advisor' are set in the view.
    """

    class Meta:
        model  = Appointment
        fields = ['scheduled_date', 'scheduled_time', 'location', 'notes']
        widgets = {
            'scheduled_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'scheduled_time': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time',
            }),
            'location': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Room 204, Student Services Building or Zoom link',
            }),
            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Optional notes about this appointment...',
            }),
        }
        labels = {
            'scheduled_date': 'Date',
            'scheduled_time': 'Start Time',
            'location':       'Location / Meeting Link',
            'notes':          'Notes (optional)',
        }
        help_texts = {
            'scheduled_date': 'Select a date in the future.',
            'scheduled_time': 'Select a start time (24-hour format).',
            'location':       'Physical location or virtual meeting link.',
        }
