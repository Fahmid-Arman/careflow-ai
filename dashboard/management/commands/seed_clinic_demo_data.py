from django.core.management.base import BaseCommand

from dashboard.demo_data import DEMO_PASSWORD, ClinicDemoDataService


class Command(BaseCommand):
    help = (
        'Seeds the database with synthetic CareFlow AI clinic demo data '
        '(staff users, departments, service lanes, providers, synthetic '
        'patients, visits, and workflow records). Idempotent: safe to run '
        'repeatedly. Does not affect the legacy seed_demo_data command.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset', action='store_true',
            help=(
                'Delete this command\'s own demo visits/patients/providers '
                '(identified by stable code prefixes) before reseeding. '
                'Never touches legacy data, other users, or reference data '
                '(departments/service lanes/staff users).'
            ),
        )
        parser.add_argument(
            '--quiet', action='store_true',
            help='Suppress progress output; only print the final summary.',
        )

    def handle(self, *args, **options):
        reset = options['reset']
        quiet = options['quiet']

        progress_stream = None if quiet else self.stdout
        counts = ClinicDemoDataService.seed(reset=reset, stdout=progress_stream)

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(
            'CareFlow AI clinic demo data seed complete.'
        ))
        self.stdout.write('-' * 60)
        labels = {
            'users': 'Clinic staff users',
            'departments': 'Departments',
            'lanes': 'Service lanes',
            'providers': 'Providers',
            'patients': 'Synthetic patients',
            'visits': 'Patient visits',
            'queue_entries': 'Queue entries',
            'classifications': 'Classification results',
            'wait_estimates': 'Wait-time estimates',
            'flow_plans': 'Flow plans',
            'overrides': 'Staff overrides',
        }
        for key, label in labels.items():
            created = counts[key]['created']
            existing = counts[key]['existing']
            self.stdout.write(
                f'{label:<26} created={created:<4} existing={existing:<4}'
            )
        self.stdout.write('-' * 60)
        self.stdout.write(
            'Demo staff usernames: cf_admin, cf_frontdesk, cf_triage, '
            'cf_provider_1, cf_provider_2, cf_diagnostic'
        )
        self.stdout.write(f'Demo password (all clinic staff users): {DEMO_PASSWORD}')
        self.stdout.write(
            'All patients and visits are synthetic demo data only.'
        )
