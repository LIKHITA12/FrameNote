"""Transactional email (password reset) through Resend's HTTP API: https://resend.com/docs/api-reference/emails/send-email

Without a verified domain, Resend only delivers mail sent from its test address
(onboarding@resend.dev) to the Resend account owner's own email. Real users need EMAIL_FROM on a
domain verified in Resend (e.g. "FrameNote <no-reply@yourdomain.com>").
"""

import html
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger("framenote.email")

RESEND_URL = "https://api.resend.com/emails"


def email_configured() -> bool:
    return bool(settings.resend_api_key and settings.email_from)


def send_email(to: str, subject: str, html_body: str, text_body: str, reply_to: str | None = None) -> bool:
    """Send one email. Returns False (and logs why) instead of raising, so callers never leak errors."""
    if not email_configured():
        logger.warning("Email not sent to %s: RESEND_API_KEY / EMAIL_FROM are not set", _mask(to))
        return False
    body = {"from": settings.email_from, "to": [to], "subject": subject, "html": html_body, "text": text_body}
    if reply_to:
        body["reply_to"] = reply_to
    try:
        response = httpx.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json=body,
            timeout=15.0,
        )
    except httpx.HTTPError as exc:
        logger.warning("Resend request failed for %s: %s", _mask(to), type(exc).__name__)
        return False
    if response.status_code >= 400:
        # Typical causes: unverified sender domain, or sending to someone other than the account owner
        # while still using onboarding@resend.dev.
        logger.warning("Resend rejected email to %s: HTTP %s %s", _mask(to), response.status_code, response.text[:300])
        return False
    logger.info("Sent email to %s (%s)", _mask(to), subject)
    return True


def send_password_reset_email(to: str, token: str) -> bool:
    link = f"{settings.frontend_base_url.rstrip('/')}/reset-password?token={token}"
    minutes = settings.jwt_reset_token_expire_minutes
    safe_link = html.escape(link, quote=True)
    subject = "Reset your FrameNote password"
    text_body = (
        "We received a request to reset your FrameNote password.\n\n"
        f"Open this link to choose a new password (it works for {minutes} minutes):\n{link}\n\n"
        "If you didn't ask for this, you can ignore this email; your password won't change."
    )
    html_body = f"""\
<div style="font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:480px;margin:0 auto;padding:32px 24px;color:#111827">
  <p style="font-size:20px;font-weight:800;margin:0 0 24px">Frame<span style="font-style:italic;font-weight:600">note</span></p>
  <h1 style="font-size:22px;margin:0 0 12px">Reset your password</h1>
  <p style="font-size:15px;line-height:1.5;color:#4b5563;margin:0 0 24px">
    We received a request to reset your FrameNote password. This link works for {minutes} minutes.
  </p>
  <a href="{safe_link}" style="display:inline-block;background:#2563eb;color:#ffffff;text-decoration:none;font-weight:600;font-size:15px;padding:12px 22px;border-radius:10px">Choose a new password</a>
  <p style="font-size:13px;line-height:1.5;color:#6b7280;margin:24px 0 0">
    If the button doesn't work, paste this link into your browser:<br>
    <a href="{safe_link}" style="color:#2563eb;word-break:break-all">{safe_link}</a>
  </p>
  <p style="font-size:13px;line-height:1.5;color:#6b7280;margin:24px 0 0">
    If you didn't ask for this, you can ignore this email; your password won't change.
  </p>
</div>"""
    return send_email(to, subject, html_body, text_body)


def send_feedback_notification(
    rating: int, rating_label: str, comment: str, sender_name: str, sender_email: str
) -> bool:
    """Tell the app owner (FEEDBACK_NOTIFY_EMAIL) about a new rating. Replying goes to the sender."""
    to = settings.feedback_notify_email
    if not to:
        return False
    stars = "★" * rating + "☆" * (5 - rating)
    subject = f"New FrameNote feedback: {rating}/5 ({rating_label})"
    text_body = f"{stars} {rating}/5 ({rating_label})\nFrom: {sender_name} <{sender_email}>\n\n{comment or '(no comment)'}\n\nReply to this email to answer them."
    safe_comment = html.escape(comment).replace("\n", "<br>") if comment else '<span style="color:#9ca3af">(no comment)</span>'
    html_body = f"""\
<div style="font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:520px;margin:0 auto;padding:32px 24px;color:#111827">
  <p style="font-size:20px;font-weight:800;margin:0 0 24px">Frame<span style="font-style:italic;font-weight:600">note</span></p>
  <h1 style="font-size:20px;margin:0 0 8px">New feedback</h1>
  <p style="font-size:22px;letter-spacing:2px;color:#f59e0b;margin:0 0 4px">{stars}</p>
  <p style="font-size:14px;color:#4b5563;margin:0 0 20px">{rating}/5 &middot; {html.escape(rating_label)} &middot; from {html.escape(sender_name)} ({html.escape(sender_email)})</p>
  <div style="font-size:15px;line-height:1.55;background:#f3f4f6;border-radius:10px;padding:14px 16px">{safe_comment}</div>
  <p style="font-size:13px;color:#6b7280;margin:20px 0 0">Reply to this email to answer them directly.</p>
</div>"""
    return send_email(to, subject, html_body, text_body, reply_to=sender_email)


def send_contact_notification(topic_label: str, message: str, sender_name: str, sender_email: str) -> bool:
    """Tell the app owner (FEEDBACK_NOTIFY_EMAIL) about a Contact Us message. Replying goes to the sender."""
    to = settings.feedback_notify_email
    if not to:
        return False
    subject = f"FrameNote contact: {topic_label} from {sender_name}"
    text_body = f"Topic: {topic_label}\nFrom: {sender_name} <{sender_email}>\n\n{message}\n\nReply to this email to answer them."
    safe_message = html.escape(message).replace("\n", "<br>")
    html_body = f"""\
<div style="font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:520px;margin:0 auto;padding:32px 24px;color:#111827">
  <p style="font-size:20px;font-weight:800;margin:0 0 24px">Frame<span style="font-style:italic;font-weight:600">note</span></p>
  <h1 style="font-size:20px;margin:0 0 8px">New contact message</h1>
  <p style="font-size:14px;color:#4b5563;margin:0 0 20px">{html.escape(topic_label)} &middot; from {html.escape(sender_name)} ({html.escape(sender_email)})</p>
  <div style="font-size:15px;line-height:1.55;background:#f3f4f6;border-radius:10px;padding:14px 16px">{safe_message}</div>
  <p style="font-size:13px;color:#6b7280;margin:20px 0 0">Reply to this email to answer them directly.</p>
</div>"""
    return send_email(to, subject, html_body, text_body, reply_to=sender_email)


def _mask(address: str) -> str:
    """Logs show 'ch***@gmail.com', never the full address."""
    name, _, domain = address.partition("@")
    return f"{name[:2]}***@{domain}" if domain else "***"
