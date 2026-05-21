from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import User
from .models import AccommodationRequest, ApprovalRecord


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def make_user(username, role, password='pass123'):
    return User.objects.create_user(username=username, password=password, role=role)


def make_accommodation_request(student, accommodation_type='DEADLINE_EXTENSION',
                                reason='Need extra time', supporting_info='Medical condition.'):
    return AccommodationRequest.objects.create(
        student=student,
        accommodation_type=accommodation_type,
        reason=reason,
        supporting_info=supporting_info,
    )


def make_approval_record(accommodation_request, reviewer, decision='APPROVED',
                          decision_note='Approved based on evidence.'):
    record = ApprovalRecord.objects.create(
        accommodation_request=accommodation_request,
        reviewed_by=reviewer,
        decision=decision,
        decision_note=decision_note,
    )
    accommodation_request.status = decision
    accommodation_request.save()
    return record


# ============================================================
# Existing AccommodationRequest Model Tests (Commit 9)
# ============================================================

class AccommodationRequestModelTests(TestCase):

    def setUp(self):
        self.student     = make_user('m_student',  User.Role.STUDENT)
        self.non_student = make_user('m_advisor',  User.Role.ADVISOR)

    def test_accommodation_request_can_be_created_by_student(self):
        req = make_accommodation_request(self.student)
        self.assertIn(self.student.username, str(req))
        self.assertIn('Submitted', str(req))

    def test_default_status_is_submitted(self):
        req = make_accommodation_request(self.student)
        self.assertEqual(req.status, AccommodationRequest.Status.SUBMITTED)

    def test_non_student_cannot_be_student_field(self):
        from django.core.exceptions import ValidationError
        req = AccommodationRequest(
            student=self.non_student,
            accommodation_type='DEADLINE_EXTENSION',
            reason='Test reason',
            supporting_info='Supporting details here.',
        )
        with self.assertRaises(ValidationError):
            req.full_clean()

    def test_reason_cannot_be_empty(self):
        from django.core.exceptions import ValidationError
        req = AccommodationRequest(
            student=self.student,
            accommodation_type='EXAM_SUPPORT',
            reason='   ',
            supporting_info='Some details.',
        )
        with self.assertRaises(ValidationError):
            req.full_clean()

    def test_supporting_info_cannot_be_empty(self):
        from django.core.exceptions import ValidationError
        req = AccommodationRequest(
            student=self.student,
            accommodation_type='EXAM_SUPPORT',
            reason='Valid reason',
            supporting_info='   ',
        )
        with self.assertRaises(ValidationError):
            req.full_clean()

    def test_ordering_is_newest_first(self):
        req1 = make_accommodation_request(self.student, reason='First request')
        req2 = make_accommodation_request(self.student, reason='Second request')
        all_reqs = list(AccommodationRequest.objects.all())
        self.assertEqual(all_reqs[0], req2)
        self.assertEqual(all_reqs[1], req1)

    def test_can_be_reviewed_returns_true_for_submitted(self):
        req = make_accommodation_request(self.student)
        self.assertTrue(req.can_be_reviewed())

    def test_can_be_reviewed_returns_false_for_approved(self):
        req = make_accommodation_request(self.student)
        req.status = AccommodationRequest.Status.APPROVED
        req.save()
        self.assertFalse(req.can_be_reviewed())


# ============================================================
# Existing Submit View Tests (Commit 9)
# ============================================================

class SubmitAccommodationViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('sv_student',  User.Role.STUDENT)
        self.advisor  = make_user('sv_advisor',  User.Role.ADVISOR)
        self.officer  = make_user('sv_officer',  User.Role.SUPPORT_OFFICER)
        self.reviewer = make_user('sv_reviewer', User.Role.REVIEWER)
        self.admin    = make_user('sv_admin',    User.Role.ADMIN)
        self.url      = reverse('accommodations:submit_accommodation')

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_student_can_access_submit_form(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accommodations/accommodation_form.html')

    def test_student_can_submit_accommodation_request(self):
        self.client.force_login(self.student)
        response = self.client.post(self.url, {
            'accommodation_type': 'DEADLINE_EXTENSION',
            'reason':             'Medical issue',
            'supporting_info':    'I have a doctor\'s note.',
        })
        self.assertRedirects(response, reverse('accommodations:my_accommodations'))
        self.assertTrue(AccommodationRequest.objects.filter(student=self.student).exists())

    def test_advisor_cannot_submit_accommodation_request(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_support_officer_cannot_submit_accommodation_request(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_cannot_submit_accommodation_request(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_admin_cannot_submit_accommodation_request(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Existing My Accommodations View Tests (Commit 9)
# ============================================================

class MyAccommodationsViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('ma_student',  User.Role.STUDENT)
        self.student2 = make_user('ma_student2', User.Role.STUDENT)
        self.advisor  = make_user('ma_advisor',  User.Role.ADVISOR)
        make_accommodation_request(self.student,  reason='My request')
        make_accommodation_request(self.student2, reason='Other request')
        self.url = reverse('accommodations:my_accommodations')

    def test_student_can_view_own_accommodation_requests(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accommodations/my_accommodations.html')
        self.assertContains(response, 'My request')

    def test_student_cannot_see_other_students_requests(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertNotContains(response, 'Other request')

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_non_student_cannot_access_my_accommodations(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# Existing Accommodation Detail View Tests (Commit 9)
# ============================================================

class AccommodationDetailViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('ad_student',  User.Role.STUDENT)
        self.student2 = make_user('ad_student2', User.Role.STUDENT)
        self.reviewer = make_user('ad_reviewer', User.Role.REVIEWER)
        self.admin    = make_user('ad_admin',    User.Role.ADMIN)
        self.officer  = make_user('ad_officer',  User.Role.SUPPORT_OFFICER)
        self.advisor  = make_user('ad_advisor',  User.Role.ADVISOR)
        self.req      = make_accommodation_request(self.student)
        self.url      = reverse('accommodations:accommodation_detail', args=[self.req.pk])

    def test_student_can_view_own_request(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_view_another_students_request(self):
        self.client.force_login(self.student2)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_can_view_accommodation_detail(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_admin_can_view_accommodation_detail(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_support_officer_cannot_view_accommodation_detail(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_cannot_view_accommodation_detail(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_student_can_see_approval_decision_on_own_detail(self):
        """After a decision is made, the student should see the decision note."""
        make_approval_record(
            self.req, self.reviewer,
            decision='APPROVED',
            decision_note='Approved — strong medical evidence provided.',
        )
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertContains(response, 'Approved — strong medical evidence provided.')

    def test_reviewer_can_see_approval_decision_on_detail(self):
        """Reviewer should also see the decision note on the detail page."""
        make_approval_record(
            self.req, self.reviewer,
            decision='REJECTED',
            decision_note='Rejected — no supporting documentation.',
        )
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertContains(response, 'Rejected — no supporting documentation.')


# ============================================================
# Existing All Accommodations View Tests (Commit 9)
# ============================================================

class AllAccommodationsViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.reviewer = make_user('al_reviewer', User.Role.REVIEWER)
        self.admin    = make_user('al_admin',    User.Role.ADMIN)
        self.student  = make_user('al_student',  User.Role.STUDENT)
        self.officer  = make_user('al_officer',  User.Role.SUPPORT_OFFICER)
        self.advisor  = make_user('al_advisor',  User.Role.ADVISOR)
        self.url      = reverse('accommodations:all_accommodations')

    def test_reviewer_can_view_all_accommodation_requests(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_admin_can_view_all_accommodation_requests(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_support_officer_cannot_view_all_accommodations(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_cannot_view_all_accommodations(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_student_cannot_view_all_accommodations(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)


# ============================================================
# NEW: ApprovalRecord Model Tests (Commit 10)
# ============================================================

class ApprovalRecordModelTests(TestCase):

    def setUp(self):
        self.student  = make_user('ar_student',  User.Role.STUDENT)
        self.reviewer = make_user('ar_reviewer', User.Role.REVIEWER)
        self.admin    = make_user('ar_admin',    User.Role.ADMIN)
        self.officer  = make_user('ar_officer',  User.Role.SUPPORT_OFFICER)
        self.req      = make_accommodation_request(self.student)

    def test_approval_record_can_be_created_by_reviewer(self):
        record = ApprovalRecord.objects.create(
            accommodation_request=self.req,
            reviewed_by=self.reviewer,
            decision='APPROVED',
            decision_note='Valid evidence provided.',
        )
        self.assertIn(self.student.username, str(record))
        self.assertIn('Approved', str(record))

    def test_approval_record_can_be_created_by_admin(self):
        record = ApprovalRecord.objects.create(
            accommodation_request=self.req,
            reviewed_by=self.admin,
            decision='REJECTED',
            decision_note='Insufficient documentation.',
        )
        self.assertIn('Rejected', str(record))

    def test_reviewed_by_must_be_reviewer_or_admin(self):
        from django.core.exceptions import ValidationError
        record = ApprovalRecord(
            accommodation_request=self.req,
            reviewed_by=self.officer,   # wrong role!
            decision='APPROVED',
            decision_note='Should fail.',
        )
        with self.assertRaises(ValidationError):
            record.full_clean()

    def test_decision_note_cannot_be_empty(self):
        from django.core.exceptions import ValidationError
        record = ApprovalRecord(
            accommodation_request=self.req,
            reviewed_by=self.reviewer,
            decision='APPROVED',
            decision_note='   ',   # blank!
        )
        with self.assertRaises(ValidationError):
            record.full_clean()

    def test_one_request_cannot_have_two_approval_records(self):
        from django.db import IntegrityError
        ApprovalRecord.objects.create(
            accommodation_request=self.req,
            reviewed_by=self.reviewer,
            decision='APPROVED',
            decision_note='First decision.',
        )
        with self.assertRaises(IntegrityError):
            ApprovalRecord.objects.create(
                accommodation_request=self.req,  # same request!
                reviewed_by=self.admin,
                decision='REJECTED',
                decision_note='Second decision.',
            )

    def test_cannot_review_already_approved_request(self):
        from django.core.exceptions import ValidationError
        self.req.status = AccommodationRequest.Status.APPROVED
        self.req.save()
        record = ApprovalRecord(
            accommodation_request=self.req,
            reviewed_by=self.reviewer,
            decision='APPROVED',
            decision_note='Trying to approve again.',
        )
        with self.assertRaises(ValidationError):
            record.full_clean()

    def test_cannot_review_already_rejected_request(self):
        from django.core.exceptions import ValidationError
        self.req.status = AccommodationRequest.Status.REJECTED
        self.req.save()
        record = ApprovalRecord(
            accommodation_request=self.req,
            reviewed_by=self.reviewer,
            decision='REJECTED',
            decision_note='Trying to reject again.',
        )
        with self.assertRaises(ValidationError):
            record.full_clean()


# ============================================================
# NEW: Review Accommodation View Tests (Commit 10)
# ============================================================

class ReviewAccommodationViewTests(TestCase):

    def setUp(self):
        self.client   = Client()
        self.student  = make_user('rv_student',  User.Role.STUDENT)
        self.reviewer = make_user('rv_reviewer', User.Role.REVIEWER)
        self.admin    = make_user('rv_admin',    User.Role.ADMIN)
        self.officer  = make_user('rv_officer',  User.Role.SUPPORT_OFFICER)
        self.advisor  = make_user('rv_advisor',  User.Role.ADVISOR)
        self.req      = make_accommodation_request(self.student)
        self.url      = reverse('accommodations:review_accommodation', args=[self.req.pk])

    def test_unauthenticated_user_is_redirected(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_can_access_review_page(self):
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accommodations/review_accommodation.html')

    def test_admin_can_access_review_page(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_access_review_page(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_support_officer_cannot_access_review_page(self):
        self.client.force_login(self.officer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_advisor_cannot_access_review_page(self):
        self.client.force_login(self.advisor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_reviewer_can_approve_accommodation_request(self):
        self.client.force_login(self.reviewer)
        response = self.client.post(self.url, {
            'decision':      'APPROVED',
            'decision_note': 'Strong medical evidence provided.',
        })
        self.assertRedirects(
            response, reverse('accommodations:accommodation_detail', args=[self.req.pk])
        )
        self.assertTrue(ApprovalRecord.objects.filter(accommodation_request=self.req).exists())

    def test_reviewer_can_reject_accommodation_request(self):
        self.client.force_login(self.reviewer)
        response = self.client.post(self.url, {
            'decision':      'REJECTED',
            'decision_note': 'No supporting documents provided.',
        })
        self.assertRedirects(
            response, reverse('accommodations:accommodation_detail', args=[self.req.pk])
        )

    def test_approving_updates_status_to_approved(self):
        self.client.force_login(self.reviewer)
        self.client.post(self.url, {
            'decision':      'APPROVED',
            'decision_note': 'Approved.',
        })
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, AccommodationRequest.Status.APPROVED)

    def test_rejecting_updates_status_to_rejected(self):
        self.client.force_login(self.reviewer)
        self.client.post(self.url, {
            'decision':      'REJECTED',
            'decision_note': 'Rejected.',
        })
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, AccommodationRequest.Status.REJECTED)

    def test_approval_record_is_created_after_decision(self):
        self.client.force_login(self.reviewer)
        self.client.post(self.url, {
            'decision':      'APPROVED',
            'decision_note': 'Valid claim.',
        })
        self.assertTrue(ApprovalRecord.objects.filter(accommodation_request=self.req).exists())

    def test_already_reviewed_request_cannot_be_reviewed_again(self):
        """Attempting to review an already-decided request redirects."""
        make_approval_record(self.req, self.reviewer, decision='APPROVED',
                             decision_note='Already done.')
        self.client.force_login(self.reviewer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
