from django.test import TestCase

from .models import User


class UserModelTests(TestCase):
    """
    Basic tests for the custom User model.
    Tests cover: default role, explicit role assignment,
    and all role helper properties.
    """

    def test_user_default_role_is_student(self):
        """A newly created user should have the STUDENT role by default."""
        user = User.objects.create_user(username='teststudent', password='testpass123')
        self.assertEqual(user.role, User.Role.STUDENT)

    def test_user_with_advisor_role(self):
        """A user created with ADVISOR role should have that role stored correctly."""
        user = User.objects.create_user(
            username='testadvisor',
            password='testpass123',
            role=User.Role.ADVISOR,
        )
        self.assertEqual(user.role, User.Role.ADVISOR)

    def test_is_student_property_true(self):
        """is_student should return True when role is STUDENT."""
        user = User.objects.create_user(
            username='student1', password='pass', role=User.Role.STUDENT
        )
        self.assertTrue(user.is_student)

    def test_is_student_property_false(self):
        """is_student should return False when role is not STUDENT."""
        user = User.objects.create_user(
            username='officer1', password='pass', role=User.Role.SUPPORT_OFFICER
        )
        self.assertFalse(user.is_student)

    def test_is_support_officer_property(self):
        """is_support_officer should return True when role is SUPPORT_OFFICER."""
        user = User.objects.create_user(
            username='officer2', password='pass', role=User.Role.SUPPORT_OFFICER
        )
        self.assertTrue(user.is_support_officer)
        self.assertFalse(user.is_advisor)

    def test_is_advisor_property(self):
        """is_advisor should return True when role is ADVISOR."""
        user = User.objects.create_user(
            username='advisor1', password='pass', role=User.Role.ADVISOR
        )
        self.assertTrue(user.is_advisor)
        self.assertFalse(user.is_student)

    def test_is_reviewer_property(self):
        """is_reviewer should return True when role is REVIEWER."""
        user = User.objects.create_user(
            username='reviewer1', password='pass', role=User.Role.REVIEWER
        )
        self.assertTrue(user.is_reviewer)
        self.assertFalse(user.is_admin_role)

    def test_is_admin_role_property(self):
        """is_admin_role should return True when role is ADMIN."""
        user = User.objects.create_user(
            username='admin1', password='pass', role=User.Role.ADMIN
        )
        self.assertTrue(user.is_admin_role)
        self.assertFalse(user.is_student)

    def test_str_representation(self):
        """__str__ should return 'username (role display name)'."""
        user = User.objects.create_user(
            username='john', password='pass', role=User.Role.ADVISOR
        )
        self.assertEqual(str(user), 'john (Advisor / Counselor)')
