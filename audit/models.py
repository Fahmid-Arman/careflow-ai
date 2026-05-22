from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """
    Records important actions performed in the system for accountability
    and security purposes.

    Every significant workflow event (submit, assign, schedule, approve, etc.)
    creates one entry here via the log_action() helper in audit/utils.py.
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
        help_text='The user who performed the action (null if system-generated).',
    )
    action = models.CharField(
        max_length=100,
        help_text='Short identifier for the action, e.g. SUPPORT_REQUEST_SUBMITTED.',
    )
    target_model = models.CharField(
        max_length=100,
        blank=True,
        help_text='Class name of the object the action was performed on.',
    )
    target_id = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Primary key of the target object.',
    )
    description = models.TextField(
        blank=True,
        help_text='Human-readable description of what happened.',
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text='Optional extra context stored as JSON.',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        actor_str = self.actor.username if self.actor else 'System'
        return f'{actor_str} — {self.action} — {self.target_model}#{self.target_id}'

    class Meta:
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'
        ordering = ['-created_at']
