from django import forms

from .models import AccommodationRequest


class AccommodationRequestForm(forms.ModelForm):
    """
    Form for students to submit an accommodation request.
    'student' and 'status' are set automatically in the view.
    """

    class Meta:
        model  = AccommodationRequest
        fields = ['accommodation_type', 'reason', 'supporting_info']
        widgets = {
            'accommodation_type': forms.Select(attrs={'class': 'form-select'}),
            'reason': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Brief reason for your request (max 250 characters)',
            }),
            'supporting_info': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': (
                    'Provide full details, context, or evidence to support your request. '
                    'For example: medical condition, relevant dates, courses affected.'
                ),
            }),
        }
        labels = {
            'accommodation_type': 'Type of Accommodation',
            'reason':             'Reason',
            'supporting_info':    'Supporting Information',
        }
        help_texts = {
            'accommodation_type': 'Choose the category that best describes your need.',
            'reason':             'A short summary of why you need this accommodation.',
            'supporting_info':    'Full context, medical details, or any other supporting evidence.',
        }
