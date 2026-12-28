import html as html_lib
import smtplib
import socket
from email.message import EmailMessage
from urllib.parse import urlparse

from flask import current_app, has_app_context

from app.utils.error_handler import get_request_id


def _brand_name() -> str:
    cfg = current_app.config
    return cfg.get('SMTP_FROM_NAME') or 'Community Support'


def _support_email() -> str:
    cfg = current_app.config
    return cfg.get('SUPPORT_EMAIL') or cfg.get('SMTP_FROM_EMAIL') or 'support@example.com'


def _sanitize_http_url(url: str | None) -> str:
    """Allow only safe http/https URLs inside email HTML anchor href attributes."""
    candidate = (url or '').strip()
    parsed = urlparse(candidate)
    if parsed.scheme.lower() in {'http', 'https'} and parsed.netloc:
        return candidate
    return '#'


def _build_email(
    *,
    title: str,
    greeting_name: str | None,
    intro: str,
    cta_text: str | None = None,
    cta_url: str | None = None,
    details: list[str] | None = None,
    closing: str | None = None,
) -> tuple[str, str]:
    brand = _brand_name()
    support = _support_email()
    greet = f'Halo {greeting_name},' if greeting_name else 'Halo,'
    details = details or []

    lines = [greet, '', intro]
    if details:
        lines.append('')
        lines.extend([f'- {d}' for d in details])
    if cta_url:
        lines.append('')
        lines.append(f'Tautan: {cta_url}')
    if closing:
        lines.append('')
        lines.append(closing)
    lines.append('')
    lines.append(f'Hormat kami,\n{brand}')
    lines.append(f'Bantuan: {support}')
    text = '\n'.join(lines)

    safe_brand = html_lib.escape(str(brand), quote=True)
    safe_support = html_lib.escape(str(support), quote=True)
    safe_title = html_lib.escape(str(title), quote=True)
    safe_greet = html_lib.escape(str(greet), quote=True)
    safe_intro = html_lib.escape(str(intro), quote=True)

    escaped_details = [html_lib.escape(str(d), quote=True) for d in details]
    details_html = ''.join([f"<li style='margin:0 0 6px 0;'>{d}</li>" for d in escaped_details])
    details_html = (
        f"<ul style='margin:12px 0 0 18px; padding:0; color:#111827; font-size:14px;'>{details_html}</ul>"
        if details_html
        else ''
    )

    cta_html = ''
    if cta_text and cta_url:
        safe_cta_text = html_lib.escape(str(cta_text), quote=True)
        safe_cta_href = html_lib.escape(_sanitize_http_url(cta_url), quote=True)
        safe_cta_display = html_lib.escape(str(cta_url), quote=True)
        cta_html = (
            "<div style='margin:18px 0 0 0;'>"
            f"<a href='{safe_cta_href}' style='display:inline-block; background:#2563EB; color:#ffffff; text-decoration:none; padding:12px 16px; border-radius:8px; font-weight:600;'>"
            f'{safe_cta_text}'
            '</a>'
            '</div>'
            "<div style='margin:12px 0 0 0; color:#6B7280; font-size:12px; line-height:1.5;'>"
            'Jika tombol tidak berfungsi, salin dan tempel tautan berikut ke browser Anda:<br/>'
            f"<span style='word-break:break-all;'>{safe_cta_display}</span>"
            '</div>'
        )
    elif cta_url:
        safe_cta_href = html_lib.escape(_sanitize_http_url(cta_url), quote=True)
        safe_cta_display = html_lib.escape(str(cta_url), quote=True)
        cta_html = (
            "<div style='margin:18px 0 0 0; color:#111827; font-size:14px; line-height:1.6;'>"
            f"<a href='{safe_cta_href}' style='color:#2563EB; text-decoration:underline; word-break:break-all;'>{safe_cta_display}</a>"
            '</div>'
        )

    closing_html = (
        f"<p style='margin:16px 0 0 0; color:#111827; font-size:14px; line-height:1.7;'>{html_lib.escape(str(closing), quote=True)}</p>"
        if closing
        else ''
    )

    html_output = (
        "<div style='background:#F3F4F6; padding:24px 12px;'>"
        "<div style='max-width:640px; margin:0 auto; background:#ffffff; border:1px solid #E5E7EB; border-radius:12px; overflow:hidden;'>"
        f"<div style='padding:16px 20px; background:#111827; color:#ffffff; font-weight:700; font-size:16px;'>{safe_brand}</div>"
        "<div style='padding:22px 20px;'>"
        f"<div style='color:#111827; font-size:18px; font-weight:700; margin:0 0 10px 0;'>{safe_title}</div>"
        f"<p style='margin:0; color:#111827; font-size:14px; line-height:1.7;'>{safe_greet}</p>"
        f"<p style='margin:10px 0 0 0; color:#111827; font-size:14px; line-height:1.7;'>{safe_intro}</p>"
        f'{details_html}'
        f'{cta_html}'
        f'{closing_html}'
        '</div>'
        "<div style='padding:14px 20px; background:#F9FAFB; color:#6B7280; font-size:12px; line-height:1.6;'>"
        f"Butuh bantuan? Hubungi <a href='mailto:{safe_support}' style='color:#2563EB; text-decoration:none;'>{safe_support}</a>."
        '</div>'
        '</div>'
        '</div>'
    )
    return text, html_output


def compose_reset_password_email(reset_link: str) -> tuple[str, str, str]:
    subject = f'Reset Password Akun Anda — {_brand_name()}'
    ttl = int(current_app.config.get('PASSWORD_RESET_TOKEN_TTL', 900))
    ttl_min = max(1, ttl // 60)
    intro = 'Kami menerima permintaan untuk mereset password akun Anda. Silakan gunakan tautan berikut untuk melanjutkan proses reset.'
    text, html_output = _build_email(
        title='Reset Password',
        greeting_name=None,
        intro=intro,
        cta_text='Reset Password',
        cta_url=reset_link,
        details=[
            f'Tautan berlaku selama {ttl_min} menit.',
            'Jika Anda tidak merasa melakukan permintaan ini, Anda dapat mengabaikan email ini.',
        ],
    )
    return subject, text, html_output


def compose_application_accepted_email(name: str) -> tuple[str, str, str]:
    subject = f'Pendaftaran Diterima — {_brand_name()}'
    text, html_output = _build_email(
        title='Pendaftaran Anda Diterima',
        greeting_name=name,
        intro='Terima kasih telah mendaftar. Kami dengan senang hati menginformasikan bahwa pendaftaran Anda telah diterima.',
        details=[
            'Anda dapat melanjutkan proses onboarding sesuai arahan admin.',
            'Simpan email ini sebagai bukti status pendaftaran Anda.',
        ],
    )
    return subject, text, html_output


def compose_application_rejected_email(name: str, reason: str | None = None) -> tuple[str, str, str]:
    subject = f'Update Status Pendaftaran — {_brand_name()}'
    details = ['Terima kasih telah meluangkan waktu untuk mendaftar.']
    if reason:
        details.insert(0, f'Alasan: {reason}')
    text, html_output = _build_email(
        title='Informasi Status Pendaftaran',
        greeting_name=name,
        intro='Saat ini pendaftaran Anda belum dapat kami terima.',
        details=details,
        closing='Jika Anda memiliki pertanyaan, silakan balas email ini atau hubungi tim support kami.',
    )
    return subject, text, html_output


class EmailService:
    def send_reset_password(self, email: str, reset_link: str) -> None:
        raise NotImplementedError

    def send_email(
        self,
        to: str | list[str],
        subject: str,
        text: str,
        html: str | None = None,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
    ) -> None:
        raise NotImplementedError

    def send_application_accepted(self, email: str, name: str) -> None:
        subject, text, html_output = compose_application_accepted_email(name)
        self.send_email(email, subject, text, html_output)

    def send_application_rejected(self, email: str, name: str, reason: str | None = None) -> None:
        subject, text, html_output = compose_application_rejected_email(name, reason)
        self.send_email(email, subject, text, html_output)


class ConsoleEmailService(EmailService):
    def send_reset_password(self, email: str, reset_link: str) -> None:
        subject, text, html_output = compose_reset_password_email(reset_link)
        self.send_email(email, subject, text, html_output)

    def send_email(self, to, subject, text, html=None, cc=None, bcc=None) -> None:
        current_app.logger.info("[Email][DEV] to=%s subject='%s'", to, subject)


class SMTPEmailService(EmailService):
    def send_reset_password(self, email: str, reset_link: str) -> None:
        subject, text, html_output = compose_reset_password_email(reset_link)
        self.send_email(email, subject, text, html_output)

    def send_email(self, to, subject, text, html=None, cc=None, bcc=None) -> None:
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

        to_list = [to] if isinstance(to, str) else (to or [])
        cc_list = cc or []
        bcc_list = bcc or []

        msg = EmailMessage()
        msg['Subject'] = subject
        msg['From'] = f'{from_name} <{from_email}>'
        msg['To'] = ', '.join(to_list)
        if cc_list:
            msg['Cc'] = ', '.join(cc_list)
        if bcc_list:
            msg['Bcc'] = ', '.join(bcc_list)

        msg.set_content(text or '')
        if html:
            msg.add_alternative(html, subtype='html')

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
            current_app.logger.info("SMTP email sent: subject='%s' to=%s", subject, to_list)
        except (socket.timeout, smtplib.SMTPServerDisconnected):
            current_app.logger.error(
                'SMTP send failed: connection timed out or disconnected request_id=%s',
                get_request_id(),
                exc_info=True,
            )
        except Exception:
            current_app.logger.exception(
                'SMTP send failed request_id=%s',
                get_request_id(),
            )


def get_email_service() -> EmailService:
    if not has_app_context():
        return ConsoleEmailService()
    cfg = current_app.config
    if cfg.get('EMAIL_SENDER', 'console') == 'smtp' or cfg.get('SMTP_HOST'):
        return SMTPEmailService()
    return ConsoleEmailService()
