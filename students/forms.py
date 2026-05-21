from django import forms

from .models import StudentProfile


class StudentProfileForm(forms.ModelForm):
    """
    Form for creating and updating a StudentProfile.
    Used in both the create and edit views.
    """

    class Meta:
        model = StudentProfile
        fields = [
            'student_id',
            'department',
            'year_of_study',
            'phone_number',
            'emergency_contact',
            'address',
        ]
        widgets = {
            'student_id': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. 22101234',
            }),
            'department': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Computer Science and Engineering',
            }),
            'year_of_study': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
                'max': 6,
                'placeholder': '1 – 6',
            }),
            'phone_number': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. +8801XXXXXXXXX',
            }),
            'emergency_contact': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. +8801XXXXXXXXX',
            }),
            'address': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Your residential address',
            }),
        }
        labels = {
            'student_id':        'Student ID',
            'department':        'Department / Faculty',
            'year_of_study':     'Year of Study (1–6)',
            'phone_number':      'Phone Number',
            'emergency_contact': 'Emergency Contact Number',
            'address':           'Residential Address',
        }
        help_texts = {
            'student_id':    'Your university-issued student ID.',
            'year_of_study': 'Enter a value from 1 (first year) to 6 (final year).',
        }
