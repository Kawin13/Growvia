"""Export ORM models for SQLAlchemy metadata and Alembic discovery."""
from app.models.auth_token import AuthToken, AuthTokenPurpose
from app.models.challenges import (
    ChallengeSubmission,
    NotificationPreference,
    SkillChallenge,
)
from app.models.college import College, CollegeRequest
from app.models.messaging import ChatAttachment, Conversation, Message
from app.models.oauth_account import OAuthAccount
from app.models.profile import Profile
from app.models.refresh_token import RefreshToken
from app.models.reputation import BadgeDefinition, PortfolioItem, UserBadge
from app.models.requests import (
    ContentReport,
    LearningRequest,
    Notification,
    QuickHelpInterest,
    QuickHelpRequest,
    RequestAuditLog,
)
from app.models.safety import SessionReview, SkillSession, UserBlock
from app.models.skill import Skill, SkillCategory, UserSkill
from app.models.user import User, UserRole
from app.models.wallet import (
    CreditLedgerTransaction,
    CreditPolicySettings,
    CreditWallet,
    SessionDispute,
)

__all__ = [
    "AuthToken",
    "AuthTokenPurpose",
    "BadgeDefinition",
    "ChallengeSubmission",
    "ChatAttachment",
    "College",
    "CollegeRequest",
    "ContentReport",
    "Conversation",
    "CreditLedgerTransaction",
    "CreditPolicySettings",
    "CreditWallet",
    "LearningRequest",
    "Message",
    "Notification",
    "NotificationPreference",
    "OAuthAccount",
    "PortfolioItem",
    "Profile",
    "QuickHelpInterest",
    "QuickHelpRequest",
    "RefreshToken",
    "RequestAuditLog",
    "SessionDispute",
    "SessionReview",
    "Skill",
    "SkillCategory",
    "SkillChallenge",
    "SkillSession",
    "User",
    "UserBadge",
    "UserBlock",
    "UserRole",
    "UserSkill",
]
