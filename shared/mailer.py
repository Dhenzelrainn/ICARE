"""Outgoing mail over SMTP. Configured by the ICARE_SMTP_* environment values."""
import os
import smtplib
import ssl
from email.message import EmailMessage


class MailUnavailable(Exception):
    pass


class Mailer:
    def __init__(self, host, port, username, password, sender):
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._sender = sender

    @classmethod
    def from_env(cls, environ=os.environ):
        """None unless every setting is present."""
        values = [
            (environ.get(f"ICARE_SMTP_{name}") or "").strip()
            for name in ("HOST", "PORT", "USERNAME", "PASSWORD", "SENDER")
        ]
        if not all(values) or not values[1].isdigit():
            return None
        host, port, username, password, sender = values
        return cls(host, int(port), username, password, sender)

    # shortcut: sends inside the request; queue it if mail latency becomes a problem.
    def send(self, recipient, subject, body):
        message = EmailMessage()
        message["From"] = f"iCare Daycare <{self._sender}>"
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)
        try:
            with smtplib.SMTP(self._host, self._port, timeout=10) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                smtp.login(self._username, self._password)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException) as exc:
            # The cause can hold the recipient's address, so only its type is kept.
            raise MailUnavailable(type(exc).__name__) from None
