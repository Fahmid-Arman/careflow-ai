"""Service layer for synthetic patient records.

Patient creation and code generation live here rather than in the model so the
business logic stays in one testable place, keeping model ``save()`` simple.
"""
from .models import Patient

PATIENT_CODE_PREFIX = 'CFP'
PATIENT_CODE_PADDING = 6


class PatientService:
    """Create and code synthetic patient records safely."""

    @staticmethod
    def generate_patient_code():
        """Return the next sequential patient code, e.g. ``CFP-000001``.

        Deterministic and sequential: it reads the highest existing code and
        increments it, falling back to a count-based number if a stored code is
        not in the expected format. Returns ``CFP-000001`` for an empty table.
        """
        prefix = f'{PATIENT_CODE_PREFIX}-'
        last_code = (
            Patient.objects
            .filter(patient_code__startswith=prefix)
            .order_by('-patient_code')
            .values_list('patient_code', flat=True)
            .first()
        )
        if last_code is None:
            next_number = 1
        else:
            suffix = last_code[len(prefix):]
            try:
                next_number = int(suffix) + 1
            except ValueError:
                next_number = Patient.objects.count() + 1
        return f'{PATIENT_CODE_PREFIX}-{next_number:0{PATIENT_CODE_PADDING}d}'

    @classmethod
    def create_patient(cls, *, full_name, age, sex=Patient.Sex.UNSPECIFIED,
                       phone='', risk_flag=False, notes='', created_by=None,
                       patient_code=None):
        """Create and return a validated synthetic ``Patient``.

        Generates a ``patient_code`` when one is not supplied, always forces
        ``is_synthetic=True``, and runs full model validation before saving.
        """
        patient = Patient(
            patient_code=patient_code or cls.generate_patient_code(),
            full_name=full_name,
            age=age,
            sex=sex,
            phone=phone,
            risk_flag=risk_flag,
            notes=notes,
            is_synthetic=True,
            created_by=created_by,
        )
        patient.full_clean()
        patient.save()
        return patient
