"""The words and the look of every email the system sends.

Each function returns (subject, plain_text, html). The plain text is what old mail apps show. The html is the
tidy version most people will see. Names are escaped before they go into the html.

  signup_code       Create account: the 6 digit code
  reset_code        Forgot password: the 6 digit code
  request_received  Create account: the request is now waiting for the administrator
  approved          the administrator approved the account
  rejected          the administrator did not approve the request
"""
from datetime import datetime
from html import escape

from ..settings import CODE_MINUTES

SENDER = "CMDI Helpdesk"
NAVY = "#0f2a5c"
TEAL = "#12c9b0"


def greeting(now=None):
    """Good morning, Good afternoon or Good evening, by the clock of the computer that runs the system."""
    hour = (now or datetime.now()).hour
    if hour < 12:
        return "Good morning"
    return "Good afternoon" if hour < 18 else "Good evening"


def _hello(name, now):
    return f"{greeting(now)}, {name}." if name else f"{greeting(now)}."


def _text(hello, paragraphs, code=None, details=None):
    """The plain text version of an email."""
    parts = [hello, ""]
    for paragraph in paragraphs[:1]:
        parts += [paragraph, ""]
    if code:
        parts += [f"    {code}", ""]
    if details:
        parts += [f"    {label}: {value}" for label, value in details] + [""]
    for paragraph in paragraphs[1:]:
        parts += [paragraph, ""]
    parts += ["Thank you,", SENDER]
    return "\n".join(parts) + "\n"


def _html(hello, paragraphs, code=None, details=None):
    """The html version of an email: a header, the message, an optional code box and optional details."""
    def paragraph(text):
        return f'<p style="margin:0 0 14px;font-size:15px;line-height:1.55;color:#243b53;">{escape(text)}</p>'

    body = [f'<p style="margin:0 0 14px;font-size:16px;font-weight:600;color:{NAVY};">{escape(hello)}</p>', paragraph(paragraphs[0])]
    if code:
        body.append(
            f'<div style="margin:18px 0 20px;padding:16px 10px;text-align:center;background:#f1f8f6;border:1px solid #cfe9e2;border-radius:10px;">'
            f'<span style="font-family:Consolas,\'Courier New\',monospace;font-size:34px;font-weight:700;letter-spacing:10px;color:{NAVY};">{escape(code)}</span></div>')
    if details:
        rows = "".join(
            f'<tr><td style="padding:6px 14px 6px 0;font-size:14px;color:#627d98;">{escape(label)}</td>'
            f'<td style="padding:6px 0;font-size:15px;font-weight:600;color:{NAVY};">{escape(value)}</td></tr>' for label, value in details)
        body.append(f'<table role="presentation" style="margin:4px 0 18px;border-collapse:collapse;">{rows}</table>')
    body += [paragraph(text) for text in paragraphs[1:]]
    body.append(f'<p style="margin:22px 0 0;font-size:15px;line-height:1.5;color:#243b53;">Thank you,<br><strong>{SENDER}</strong></p>')
    return (
        '<!doctype html><html><body style="margin:0;padding:24px 12px;background:#eef2f6;font-family:\'Segoe UI\',Arial,Helvetica,sans-serif;">'
        '<table role="presentation" width="100%" style="max-width:520px;margin:0 auto;border-collapse:collapse;">'
        f'<tr><td style="padding:18px 26px;background:{NAVY};border-radius:12px 12px 0 0;">'
        f'<span style="font-size:19px;font-weight:700;color:#ffffff;">Helpdesk</span> '
        f'<span style="font-size:13px;color:#a8bacd;">Ticket System</span></td></tr>'
        f'<tr><td style="height:4px;background:{TEAL};font-size:0;line-height:0;">&nbsp;</td></tr>'
        f'<tr><td style="padding:26px;background:#ffffff;border-radius:0 0 12px 12px;">{"".join(body)}</td></tr>'
        '<tr><td style="padding:14px 6px;text-align:center;font-size:12px;color:#829ab1;">'
        'This message was sent by the CMDI Helpdesk system. Please do not reply to it.</td></tr>'
        '</table></body></html>')


def _message(subject, name, paragraphs, code=None, details=None, now=None):
    hello = _hello(name, now)
    return subject, _text(hello, paragraphs, code, details), _html(hello, paragraphs, code, details)


def signup_code(name, code, now=None):
    """The email with the 6 digit code for Create account."""
    return _message(
        "Your CMDI Helpdesk sign up code", name,
        ["Thank you for asking for a CMDI Helpdesk account. Please type this code on the Create account page to confirm your email address:",
         f"The code works for {CODE_MINUTES} minutes and can be used only once.",
         "After you use it, your request goes to the administrator. We will email you again as soon as your account is approved.",
         "If you did not ask for this, you can ignore this email. Nothing will change. For your safety, never share this code with anyone."],
        code=code, now=now)


def reset_code(name, code, now=None):
    return _message(
        "Your CMDI Helpdesk password reset code", name,
        ["We received a request to reset your CMDI Helpdesk password. Please type this code on the Forgot password page:",
         f"The code works for {CODE_MINUTES} minutes and can be used only once.",
         "If you did not ask for this, you can ignore this email. Your password stays the same. For your safety, never share this code with anyone."],
        code=code, now=now)


def request_received(name, employee_id, now=None):
    return _message(
        "We received your CMDI Helpdesk account request", name,
        ["Your email was confirmed and your request for a CMDI Helpdesk account was sent to the administrator.",
         "You cannot log in yet. We will email you again as soon as the administrator has approved your account.",
         "If you did not ask for this, please tell the administrator."],
        details=[("Employee ID", employee_id)], now=now)


def approved(name, username, login_url, now=None):
    """The email that tells the person their account was approved, and how to log in."""
    details = [("Username", username)]
    if login_url:
        details.insert(0, ("Log in at", login_url))
    return _message(
        "Your CMDI Helpdesk account is ready", name,
        ["Good news! The administrator approved your CMDI Helpdesk account. You can log in now with these details:",
         "Your password is the one you chose when you asked for the account. You can log in with your username or with this email address.",
         "If you forget your password, use Forgot password on the login page."],
        details=details, now=now)


def rejected(name, now=None):
    return _message(
        "About your CMDI Helpdesk account request", name,
        ["We are sorry, but the administrator did not approve your request for a CMDI Helpdesk account.",
         "If you think this is a mistake, please talk to the administrator. You can ask for an account again after that."],
        now=now)
