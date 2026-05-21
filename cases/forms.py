from django import forms

from .models import SupportRequest


class SupportRequestForm(forms.ModelForm):
    """
    Form for students to submit a new support request.
    The 'student' and 'status' fields are NOT included here —
    they are set automatically in the view.
    """

    class Meta:
        model = SupportRequest
        fields = ['request_type', 'subject', 'description']
        widgets = {
            'request_type': forms.Select(attrs={
                'class': 'form-select',
            }),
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
