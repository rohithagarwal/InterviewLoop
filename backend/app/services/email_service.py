import smtplib
import uuid
from abc import ABC, abstractmethod
from email.message import EmailMessage as MimeEmailMessage
import httpx
from pydantic import BaseModel

from app.core.config import settings


class EmailSendResult(BaseModel):
    ok: bool
    provider_name: str
    provider_message_id: str = ""
    error_code: str = ""
    message: str


class EmailProvider(ABC):
    provider_name: str = "base"

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        pass

    @abstractmethod
    def send_email(self, recipient_email: str, subject: str, body: str) -> EmailSendResult:
        pass


class ResendEmailProvider(EmailProvider):
    """Resend API email provider; reports unconfigured honestly when RESEND_API_KEY is absent."""

    provider_name = "resend"

    @property
    def is_configured(self) -> bool:
        return bool(settings.resend_api_key.strip() and settings.resend_from.strip())

    def send_email(self, recipient_email: str, subject: str, body: str) -> EmailSendResult:
        if not self.is_configured:
            return EmailSendResult(
                ok=False,
                provider_name=self.provider_name,
                error_code="email_provider_not_configured",
                message=(
                    "Email provider is not configured (set RESEND_API_KEY and RESEND_FROM in .env). "
                    "Draft was approved and saved, but no external email was sent."
                ),
            )
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {settings.resend_api_key.strip()}"},
                    json={
                        "from": settings.resend_from.strip(),
                        "to": [recipient_email],
                        "subject": subject,
                        "text": body,
                    },
                )
                if resp.status_code >= 400:
                    return EmailSendResult(
                        ok=False,
                        provider_name=self.provider_name,
                        error_code=f"resend_http_{resp.status_code}",
                        message="Resend API rejected the email request.",
                    )
                data = resp.json()
                return EmailSendResult(
                    ok=True,
                    provider_name=self.provider_name,
                    provider_message_id=str(data.get("id") or ""),
                    message=f"Email sent to {recipient_email} via Resend.",
                )
        except Exception:
            return EmailSendResult(
                ok=False,
                provider_name=self.provider_name,
                error_code="resend_request_failed",
                message="Failed to reach Resend API.",
            )


class SMTPEmailProvider(EmailProvider):
    """Real SMTP email provider; reports unconfigured honestly when SMTP_HOST is absent."""

    provider_name = "smtp"

    @property
    def is_configured(self) -> bool:
        return bool(settings.smtp_host.strip() and settings.smtp_from.strip())

    def send_email(self, recipient_email: str, subject: str, body: str) -> EmailSendResult:
        if not self.is_configured:
            return EmailSendResult(
                ok=False,
                provider_name=self.provider_name,
                error_code="email_provider_not_configured",
                message=(
                    "Email provider is not configured (set SMTP_HOST and SMTP_FROM in .env). "
                    "Draft was approved and saved, but no external email was sent."
                ),
            )
        msg = MimeEmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from
        msg["To"] = recipient_email
        msg.set_content(body)
        msg_id = f"<{uuid.uuid4().hex}@interviewloop.local>"
        msg["Message-ID"] = msg_id
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
                server.starttls()
                if settings.smtp_user and settings.smtp_password:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
            return EmailSendResult(
                ok=True,
                provider_name=self.provider_name,
                provider_message_id=msg_id,
                message=f"Email sent to {recipient_email} via SMTP.",
            )
        except Exception:
            return EmailSendResult(
                ok=False,
                provider_name=self.provider_name,
                error_code="smtp_send_failed",
                message="SMTP server rejected or failed to deliver the email.",
            )


def get_email_provider() -> EmailProvider:
    if settings.email_provider.lower() == "smtp":
        return SMTPEmailProvider()
    return ResendEmailProvider()


email_provider = get_email_provider()
