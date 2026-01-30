from flask import current_app
import smtplib
import socket
from email.message import EmailMessage

class EmailService:
    def send_reset_password(self, email: str, reset_link: str) -> None:
        raise NotImplementedError

class ConsoleEmailService(EmailService):
    def send_reset_password(self, email: str, reset_link: str) -> None:
        current_app.logger.info("[ResetPassword] Development email sent")

class SMTPEmailService(EmailService):
    def send_reset_password(self, email: str, reset_link: str) -> None:
        cfg = current_app.config
        host = cfg.get('SMTP_HOST')
        port = cfg.get('SMTP_PORT', 587)
        username = cfg.get('SMTP_USERNAME')
        password = cfg.get('SMTP_PASSWORD')
        use_tls = cfg.get('SMTP_USE_TLS', True)
        use_ssl = cfg.get('SMTP_USE_SSL', False)
        timeout = cfg.get('SMTP_TIMEOUT', 10)
        from_email = cfg.get('SMTP_FROM_EMAIL', 'no-reply@example.com')
        from_name = cfg.get('SMTP_FROM_NAME', 'Community Support')

        if not host or not port:
            current_app.logger.error('SMTP configuration incomplete: host/port are required.')
            return

        subject = 'Reset Password Instructions'
        body_text = (
            f"Halo,\n\n"
            f"Berikut tautan untuk reset password Anda: {reset_link}\n\n"
            f"Jika Anda tidak meminta reset password, abaikan email ini.\n"
        )

        msg = EmailMessage()
        msg['Subject'] = subject
        msg['From'] = f"{from_name} <{from_email}>"
        msg['To'] = email
        msg.set_content(body_text)

        try:
            if use_ssl:
                server_ctx = smtplib.SMTP_SSL(host, port, timeout=timeout)
            else:
                server_ctx = smtplib.SMTP(host, port, timeout=timeout)

            with server_ctx as server:
                if not use_ssl and use_tls:
                    server.starttls()
                if username:
                    pw = (password or '').replace(' ', '')
                    server.login(username, pw)
                server.send_message(msg)
            current_app.logger.info('SMTP reset email sent')
        except (socket.timeout, smtplib.SMTPServerDisconnected):
            current_app.logger.error('SMTP send failed: connection timed out or disconnected')
        except Exception:
            current_app.logger.error('SMTP send failed')
