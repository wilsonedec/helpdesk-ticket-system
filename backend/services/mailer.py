"""Sending email: the codes of Create account and Forgot password, and the news about an account request.

The settings are in a plain text file, mail_settings.txt, next to the database:

    mode          gmail sends through Gmail.  console only prints the message in the black window (for testing).  off sends nothing.
    gmail_address the Gmail address that sends the codes
    app_password  a Gmail "App password" (16 letters). It is NOT the normal Gmail password.
    sender_name   the name people see, for example CMDI Helpdesk

The file is read every time a message is sent, so a change works without a restart.
The first time, it is copied from database/sample_mail_settings.txt. It is never overwritten after that.
"""
import os
import shutil
import smtplib
import ssl
from email.message import EmailMessage

from ..errors import ServiceError
from ..settings import sample_mail_settings_path

GMAIL_HOST = "smtp.gmail.com"
GMAIL_SSL_PORT = 465
GMAIL_TLS_PORT = 587


class MailNotReady(ServiceError):
    """Email is not set up, or Gmail refused. The message tells the administrator what to check."""
    status = 503


def ensure_mail_file(path):
    """Create mail_settings.txt from the sample the first time. Never touches an existing file."""
    if os.path.exists(path):
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        shutil.copyfile(sample_mail_settings_path(), path)
    except OSError:
        pass


def read_mail_settings(path):
    """The settings as a dictionary. Lines that start with # and blank lines are skipped."""
    settings = {}
    try:
        with open(path, encoding="utf-8-sig") as handle:
            for line in handle.read().splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    settings[key.strip().lower()] = value.strip()
    except OSError:
        pass
    return settings


class Mailer:
    """Sends email through Gmail, using the settings of mail_settings.txt (read again for every email)."""
    def __init__(self, settings_file):
        self._settings_file = settings_file

    def status(self):
        """For the Tools page: is email ready, and if not, what is missing."""
        settings = read_mail_settings(self._settings_file)
        mode = settings.get("mode", "gmail").lower()
        if mode == "off":
            return {"mode": mode, "ready": False, "message": "Email is turned off (mode = off)."}
        if mode == "console":
            return {"mode": mode, "ready": True, "message": "Test mode: codes are printed in the server window, not emailed."}
        if not settings.get("gmail_address") or not settings.get("app_password"):
            return {"mode": "gmail", "ready": False,
                    "message": "Email is not set up yet. Open mail_settings.txt and fill in gmail_address and app_password."}
        return {"mode": "gmail", "ready": True, "message": f"Codes are sent from {settings['gmail_address']}."}

    def send(self, to, subject, body, html=None):
        """`body` is the plain text. `html` is the tidy version that most mail apps show instead of it."""
        settings = read_mail_settings(self._settings_file)
        mode = settings.get("mode", "gmail").lower()
        if mode == "console":
            print(f"\n--- EMAIL to {to} ---\n{subject}\n{body}\n--- end of email ---\n", flush=True)
            return
        status = self.status()
        if not status["ready"]:
            raise MailNotReady(status["message"])

        sender = settings["gmail_address"]
        message = EmailMessage()
        message["From"] = f"{settings.get('sender_name') or 'Helpdesk'} <{sender}>"
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        if html:
            message.add_alternative(html, subtype="html")
        self._send_through_gmail(sender, settings["app_password"].replace(" ", ""), message)

    @staticmethod
    def _send_through_gmail(sender, app_password, message):
        """Try the secure port 465 first. If the connection cannot be made, try port 587 (some networks only allow that one)."""
        context = ssl.create_default_context()
        for port in (GMAIL_SSL_PORT, GMAIL_TLS_PORT):
            try:
                if port == GMAIL_SSL_PORT:
                    server = smtplib.SMTP_SSL(GMAIL_HOST, port, context=context, timeout=20)
                else:
                    server = smtplib.SMTP(GMAIL_HOST, port, timeout=20)
                    server.starttls(context=context)
                with server:
                    server.login(sender, app_password)
                    server.send_message(message)
                return
            except smtplib.SMTPAuthenticationError:
                raise MailNotReady("Gmail refused the login. Check gmail_address and app_password in mail_settings.txt.")
            except (OSError, smtplib.SMTPException):
                continue                                          # try the next port
        raise MailNotReady("The email could not be sent. Check the internet connection and try again.")


class MemoryMailer:
    """A mailer for the tests: it keeps the messages instead of sending them."""

    def __init__(self):
        self.sent = []

    def status(self):
        return {"mode": "memory", "ready": True, "message": "Test mailer."}

    def send(self, to, subject, body, html=None):
        self.sent.append({"to": to, "subject": subject, "body": body, "html": html})

    def last_code(self):
        """The 6 digit code in the newest message."""
        digits = [word for word in self.sent[-1]["body"].split() if word.isdigit() and len(word) == 6]
        return digits[0]
