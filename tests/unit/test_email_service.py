import smtplib
import socket

import pytest
from flask import Flask

from app.utils.email_service import (
    ConsoleEmailService,
    EmailService,
    SMTPEmailService,
    _build_email,
    compose_application_accepted_email,
    compose_application_rejected_email,
    compose_reset_password_email,
    get_email_service,
)

pytestmark = pytest.mark.unit


def _make_email_app(**overrides):
    mini_app = Flask(__name__)
    mini_app.config.update(
        SMTP_FROM_NAME='Test Org',
        SMTP_FROM_EMAIL='noreply@test.local',
        PASSWORD_RESET_TOKEN_TTL=900,
        EMAIL_SENDER='console',
        SMTP_HOST='',
    )
    mini_app.config.update(overrides)
    return mini_app


def test_build_email_escapes_html_and_neutralizes_unsafe_urls():
    mini_app = _make_email_app()
    with mini_app.app_context():
        text, html_out = _build_email(
            title='<script>alert(1)</script>',
            greeting_name='<img src=x onerror=alert(1)>',
            intro='Intro <b>bold</b>',
            cta_text='Klik <script>',
            cta_url='javascript:alert(1)',
            details=['Detail <svg onload=alert(1)>'],
            closing='Tutup <iframe src=x>',
        )

    assert '<script>' not in html_out
    assert '<img ' not in html_out
    assert '<svg ' not in html_out
    assert '<iframe ' not in html_out
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html_out
    assert "href='#'" in html_out
    assert 'Halo <img src=x onerror=alert(1)>,' in text


def test_build_email_allows_https_cta_without_button_text():
    mini_app = _make_email_app()
    with mini_app.app_context():
        text, html_out = _build_email(
            title='Notice',
            greeting_name=None,
            intro='Info',
            cta_url='https://example.test/reset?token=abc',
        )

    assert "href='https://example.test/reset?token=abc'" in html_out
    assert 'Tautan: https://example.test/reset?token=abc' in text


def test_compose_email_templates():
    mini_app = _make_email_app(PASSWORD_RESET_TOKEN_TTL=1200)
    with mini_app.app_context():
        subj_r, text_r, html_r = compose_reset_password_email('https://app.test/reset?token=xyz')
        subj_a, _text_a, html_a = compose_application_accepted_email('Budi')
        subj_rej, text_rej, html_rej = compose_application_rejected_email('Siti', 'Berkas belum lengkap')

    assert 'Reset Password' in subj_r
    assert '20 menit' in text_r
    assert "href='https://app.test/reset?token=xyz'" in html_r
    assert 'Diterima' in subj_a
    assert 'Halo Budi,' in html_a
    assert 'Update Status' in subj_rej
    assert 'Alasan: Berkas belum lengkap' in text_rej
    assert 'Alasan: Berkas belum lengkap' in html_rej


def test_console_email_service_and_base_interface(caplog):
    mini_app = _make_email_app()
    base = EmailService()
    with pytest.raises(NotImplementedError):
        base.send_reset_password('a@b.c', 'http://x')
    with pytest.raises(NotImplementedError):
        base.send_email('a@b.c', 'sub', 'txt')

    svc = ConsoleEmailService()
    with mini_app.app_context(), caplog.at_level('INFO'):
        svc.send_reset_password('a@b.c', 'https://app.test/r')
        svc.send_application_accepted('a@b.c', 'Andi')
        svc.send_application_rejected('a@b.c', 'Andi', 'Full')

    assert caplog.text.count('[Email][DEV]') == 3


def test_smtp_email_service_paths(mocker, caplog):
    mini_app = _make_email_app(
        EMAIL_SENDER='smtp',
        SMTP_HOST='',
        SMTP_PORT=587,
        SMTP_USERNAME='mailer',
        SMTP_PASSWORD='ab cd ef',
        SMTP_USE_TLS=True,
        SMTP_USE_SSL=False,
    )
    svc = SMTPEmailService()

    # Incomplete config logs error and exits cleanly
    with mini_app.app_context(), caplog.at_level('ERROR'):
        svc.send_email('to@test.local', 'Subject', 'Body')
    assert 'SMTP configuration incomplete' in caplog.text

    # Successful STARTTLS send with spaces stripped from SMTP_PASSWORD
    mini_app.config['SMTP_HOST'] = 'smtp.test.local'
    smtp_instance = mocker.MagicMock()
    smtp_cm = mocker.MagicMock()
    smtp_cm.__enter__.return_value = smtp_instance
    smtp_cm.__exit__.return_value = False
    smtp_cls = mocker.patch.object(smtplib, 'SMTP', return_value=smtp_cm)

    with mini_app.app_context():
        svc.send_reset_password('u@test.local', 'https://app.test/r')
        svc.send_email(['u1@test.local', 'u2@test.local'], 'Sub', 'Txt', html='<b>Hi</b>', cc=['c@test.local'], bcc=['b@test.local'])

    assert smtp_cls.call_count == 2
    smtp_instance.starttls.assert_called()
    smtp_instance.login.assert_called_with('mailer', 'abcdef')
    assert smtp_instance.send_message.call_count == 2

    # SSL send + timeout/disconnect/generic error handling
    mini_app.config['SMTP_USE_SSL'] = True
    ssl_cls = mocker.patch.object(smtplib, 'SMTP_SSL', return_value=smtp_cm)
    with mini_app.app_context():
        svc.send_email('u@test.local', 'SSL', 'Txt')
    ssl_cls.assert_called_once()

    mocker.patch.object(smtplib, 'SMTP_SSL', side_effect=socket.timeout('timed out'))
    with mini_app.app_context(), caplog.at_level('ERROR'):
        svc.send_email('u@test.local', 'Timeout', 'Txt')
    assert 'connection timed out or disconnected' in caplog.text

    mocker.patch.object(smtplib, 'SMTP_SSL', side_effect=RuntimeError('unexpected'))
    with mini_app.app_context(), caplog.at_level('ERROR'):
        svc.send_email('u@test.local', 'Fail', 'Txt')
    assert 'SMTP send failed' in caplog.text


def test_get_email_service_selection():
    assert isinstance(get_email_service(), ConsoleEmailService)

    console_app = _make_email_app(EMAIL_SENDER='console', SMTP_HOST='')
    with console_app.app_context():
        assert isinstance(get_email_service(), ConsoleEmailService)

    smtp_app = _make_email_app(EMAIL_SENDER='smtp', SMTP_HOST='smtp.test.local')
    with smtp_app.app_context():
        assert isinstance(get_email_service(), SMTPEmailService)
