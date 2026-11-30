"""Transactional email delivery service for verification and password reset."""
import asyncio
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger("growvia.email")


class EmailService:
    """Sends Growvia transactional auth emails via SMTP when configured."""

    async def send_verification_email(
        self, to_email: str, full_name: str, token: str
    ) -> None:
        settings = get_settings()
        verify_url = f"{settings.FRONTEND_URL.rstrip('/')}/verify-email?token={token}"
        subject = "Verify your Growvia email address"
        body = (
            f"Hi {full_name},\n\n"
            "Welcome to Growvia (Connect. Learn. Evolve.).\n"
            f"Verify your email address by opening this link (valid for "
            f"{settings.EMAIL_VERIFICATION_EXPIRE_HOURS} hours):\n\n"
            f"{verify_url}\n\n"
            "If you did not create a Growvia account, you can safely ignore this message.\n"
        )
        await self._deliver(
            to_email=to_email, subject=subject, body=body, kind="email_verification"
        )

    async def send_password_reset_email(
        self, to_email: str, full_name: str, token: str
    ) -> None:
        settings = get_settings()
        reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}"
        subject = "Reset your Growvia password"
        body = (
            f"Hi {full_name},\n\n"
            "We received a request to reset your Growvia password.\n"
            f"Use this link within {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes:\n\n"
            f"{reset_url}\n\n"
            "If you did not request a password reset, no changes were made to your account.\n"
        )
        await self._deliver(to_email=to_email, subject=subject, body=body, kind="password_reset")

    async def _deliver(self, to_email: str, subject: str, body: str, kind: str) -> None:
        settings = get_settings()
        if not settings.SMTP_HOST:
            logger.info(
                "email_skipped_smtp_unconfigured",
                extra={"kind": kind, "recipient_domain": to_email.split("@")[-1]},
            )
            return

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
        msg["To"] = to_email
        msg.set_content(body)

        def _send_sync() -> None:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
                if settings.SMTP_USE_TLS:
                    smtp.starttls()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                smtp.send_message(msg)

        await asyncio.to_thread(_send_sync)
        logger.info("email_sent", extra={"kind": kind})
