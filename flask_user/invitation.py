"""Invitation lifecycle definitions.

This module defines the invitation state machine and provides a reusable
SQLAlchemy mixin so that user-defined ``UserInvitation`` models can carry
stable lifecycle status across all persistence backends (SQL, Mongo, Pynamo).

Lifecycle
---------
::

    ┌──────────┐   email OK   ┌──────┐  register OK  ┌──────────┐
    │ pending  │─────────────▶│ sent │──────────────▶│ accepted │
    └──────────┘              └──────┘               └──────────┘
         │
         │ email failed
         ▼
    ┌────────┐     retry OK   ┌──────┐
    │ failed │───────────────▶│ sent │
    └────────┘                └──────┘

    Any non-terminal state ──admin──▶ ┌─────────┐
                                     │ revoked │
                                     └─────────┘

``expired`` is *derived* at query time (``created_at`` + expiration window)
rather than stored, so no batch job is needed to keep it accurate.
"""

from datetime import datetime


class InvitationStatus(object):
    """String constants for invitation lifecycle states.

    Using plain strings (not ``enum.Enum``) so that the values work
    transparently with every ORM column type — ``db.Column(db.String)``
    for SQLAlchemy, ``StringField`` for MongoEngine, ``UnicodeAttribute``
    for PynamoDB, etc.
    """

    PENDING = 'pending'      # Created in DB, email not yet sent
    SENT = 'sent'            # Invitation email successfully delivered
    FAILED = 'failed'        # Email send attempt failed
    ACCEPTED = 'accepted'    # Invitee completed registration
    REVOKED = 'revoked'      # Manually cancelled by admin / inviter

    # States from which an email (re-)send attempt is allowed.
    SENDABLE = (PENDING, FAILED)

    # Terminal states — no further transitions except by admin action.
    TERMINAL = (ACCEPTED, REVOKED)

    ALL = (PENDING, SENT, FAILED, ACCEPTED, REVOKED)


def is_valid_invitation(user_invitation, expiration_seconds):
    """Check whether an invitation can still be consumed.

    An invitation is valid when **all** of the following hold:

    * ``status`` is ``SENT`` (email was delivered to the invitee).
    * The invitation has not been revoked or already accepted.
    * ``created_at`` + *expiration_seconds* has not elapsed.

    Args:
        user_invitation: A ``UserInvitation`` instance.  Must expose at
            least ``status`` (str) and ``created_at`` (datetime) attributes.
        expiration_seconds (int): Maximum age in seconds.

    Returns:
        bool: ``True`` when the invitation can still be used to register.
    """
    if user_invitation is None:
        return False

    # Status must be SENT — pending/failed invitations were never delivered,
    # accepted ones are already consumed, revoked ones are cancelled.
    status = getattr(user_invitation, 'status', None)
    if status != InvitationStatus.SENT:
        return False

    # Check expiration based on created_at
    created_at = getattr(user_invitation, 'created_at', None)
    if created_at is not None:
        age = (datetime.utcnow() - created_at).total_seconds()
        if age > expiration_seconds:
            return False

    return True


# ---------------------------------------------------------------------------
# SQLAlchemy mixin
# ---------------------------------------------------------------------------

try:
    from sqlalchemy import Column, String, DateTime

    class InvitationMixin(object):
        """SQLAlchemy mixin that adds lifecycle fields to ``UserInvitation``.

        Usage::

            class UserInvitation(db.Model, InvitationMixin):
                __tablename__ = 'user_invitations'
                id = db.Column(db.Integer, primary_key=True)
                email = db.Column(db.String(255), nullable=False)
                invited_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
        """

        status = Column(
            String(20),
            nullable=False,
            default=InvitationStatus.PENDING,
            server_default=InvitationStatus.PENDING,
        )
        created_at = Column(
            DateTime,
            nullable=False,
            default=datetime.utcnow,
        )

except ImportError:
    # SQLAlchemy is not installed — provide a stub so the import never fails.
    class InvitationMixin(object):
        """Stub mixin when SQLAlchemy is not available.

        Subclass this and add ``status`` (str) and ``created_at`` (datetime)
        fields manually for your ORM of choice.
        """
        pass
