from django import forms

from accounts.models import User
from .models import CaseAssignment, SupportRequest


class SupportRequestForm(forms.ModelForm):
    """Form for students to submit a new support request."""

    class Meta:
        model  = SupportRequest
        fields = ['request_type', 'subject', 'description']
        widgets = {
            'request_type': forms.Select(attrs={'class': 'form-select'}),
            'subject': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Brief title of your request (e.g. Exam deferral request)',
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': 'Describe your situation in detail...',
            }),
        }
        labels = {
            'request_type': 'Type of Support',
            'subject':      'Subject',
            'description':  'Description',
        }
        help_texts = {
            'request_type': 'Choose the category that best describes your need.',
            'subject':      'A short, clear title for your request.',
            'description':  'Provide as much detail as possible so we can help you effectively.',
        }


class CaseAssignmentForm(forms.ModelForm):
    """
    Form for Support Officers/Admins to assign a support request to an Advisor.
    The 'support_request' and 'assigned_by' fields are set automatically in the view.
    """

    class Meta:
        model  = CaseAssignment
        fields = ['assigned_to', 'notes']
        widgets = {
            'assigned_to': forms.Select(attrs={'class': 'form-select'}),
            'notes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Optional notes about this assignment...',
            }),
        }
        labels = {
            'assigned_to': 'Assign to Advisor',
            'notes':       'Notes (optional)',
        }
        help_texts = {
            'assigned_to': 'Select the Advisor who will handle this case.',
            'notes':       'Any additional context for the Advisor.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show users with the ADVISOR role in the dropdown
        self.fields['assigned_to'].queryset = User.objects.filter(
            role=User.Role.ADVISOR
        ).order_by('username')
        self.fields['assigned_to'].empty_label = '— Select an Advisor —'
