import smtplib
from email.message import EmailMessage

from . import config


def send_mail(to: str, subject: str, body: str, reply_to: str = ""):
    message = EmailMessage()
    message["Subject"] = " ".join(subject.split())
    message["From"] = config.MAIL_FROM
    message["To"] = to
    if reply_to:
        message["Reply-To"] = reply_to
    message.set_content(body)
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as server:
        server.starttls()
        server.login(config.SMTP_USER, config.SMTP_PASSWORD)
        server.send_message(message)
