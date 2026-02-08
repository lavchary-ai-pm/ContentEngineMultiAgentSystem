import asyncio
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

from app.config import get_settings

logger = logging.getLogger(__name__)


def _build_html(
    batch_id: str,
    total_drafts: int,
    source_summaries: list[dict],
    app_url: str,
) -> str:
    """Build minimal HTML email body."""
    rows = ""
    for s in source_summaries:
        score_color = (
            "#16a34a" if (s.get("score") or 0) >= 8
            else "#ca8a04" if (s.get("score") or 0) >= 6
            else "#dc2626"
        )
        caveats = " (caveats)" if s.get("has_caveats") else ""
        rows += f"""
        <tr>
          <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb;">{s.get("title", "Untitled")}</td>
          <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb;">{s.get("source_type", "")}</td>
          <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb;text-align:center;">
            <span style="color:{score_color};font-weight:bold;">{s.get("score", "N/A")}</span>{caveats}
          </td>
        </tr>"""

    library_url = f"{app_url.rstrip('/')}/library"

    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;margin:0;padding:0;background:#f9fafb;">
  <div style="max-width:560px;margin:32px auto;background:#fff;border-radius:8px;border:1px solid #e5e7eb;overflow:hidden;">
    <div style="background:#18181b;padding:20px 24px;">
      <h1 style="margin:0;color:#fff;font-size:18px;">Your Content Engine</h1>
    </div>
    <div style="padding:24px;">
      <p style="margin:0 0 16px;color:#374151;font-size:15px;">
        Your batch finished processing. <strong>{total_drafts} draft(s)</strong> are ready for review.
      </p>
      <table style="width:100%;border-collapse:collapse;font-size:14px;color:#374151;">
        <thead>
          <tr style="background:#f3f4f6;">
            <th style="padding:8px 12px;text-align:left;font-weight:600;">Source</th>
            <th style="padding:8px 12px;text-align:left;font-weight:600;">Type</th>
            <th style="padding:8px 12px;text-align:center;font-weight:600;">Score</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
      <div style="margin-top:24px;text-align:center;">
        <a href="{library_url}" style="display:inline-block;background:#18181b;color:#fff;padding:10px 24px;border-radius:6px;text-decoration:none;font-size:14px;font-weight:500;">
          Review Drafts
        </a>
      </div>
    </div>
    <div style="padding:12px 24px;background:#f9fafb;border-top:1px solid #e5e7eb;text-align:center;">
      <p style="margin:0;color:#9ca3af;font-size:12px;">Sent by Your Content Engine Pipeline</p>
    </div>
  </div>
</body>
</html>"""


def _send_smtp(
    to_email: str,
    subject: str,
    html_body: str,
    gmail_address: str,
    gmail_app_password: str,
) -> None:
    """Send email via Gmail SMTP. Runs in a thread."""
    msg = MIMEMultipart("alternative")
    msg["From"] = gmail_address
    msg["To"] = to_email
    msg["Subject"] = subject

    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(gmail_address, gmail_app_password)
        server.sendmail(gmail_address, to_email, msg.as_string())


async def send_batch_email(
    batch_id: str,
    total_drafts: int,
    source_summaries: list[dict],
    recipient_email: Optional[str] = None,
    app_url: Optional[str] = None,
) -> bool:
    """
    Send batch completion email. Non-blocking.

    Returns True if sent, False if skipped or failed.
    """
    settings = get_settings()

    to_email = recipient_email or settings.notification_email
    if not to_email:
        logger.info("No email recipient configured, skipping notification")
        return False

    gmail_addr = settings.gmail_address
    gmail_pass = settings.gmail_app_password
    if not gmail_addr or not gmail_pass:
        logger.info("Gmail credentials not configured, skipping email")
        return False

    base_url = app_url or settings.app_url or "http://localhost:3000"

    subject = f"Your Content Engine: {total_drafts} new draft(s) ready for review"
    html = _build_html(batch_id, total_drafts, source_summaries, base_url)

    try:
        await asyncio.to_thread(
            _send_smtp, to_email, subject, html, gmail_addr, gmail_pass
        )
        logger.info(f"Batch email sent to {to_email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send batch email: {e}")
        return False
