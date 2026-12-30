"""The e-mails of the server: the name of the recipient is written by whoever asks.

Two public forms (the request of the guide and the registration) send an e-mail with the
name just typed. Until 28 December 2026 a stranger could put a link of their own in it.
"""

import pytest

from src.email_client import (
    _codex_email_html,
    _password_reset_email_html,
    _verification_email_html,
)

NAME = 'Anna <a href="https://example.org/">apri qui</a>'


@pytest.mark.parametrize(
    "html",
    [
        _codex_email_html(NAME, "https://normaai.org/codex.pdf"),
        _verification_email_html(NAME, "https://normaai.org/verify", 24),
        _password_reset_email_html(NAME, "https://normaai.org/reset", 60),
    ],
    ids=["codex", "verification", "password reset"],
)
def test_the_name_of_the_recipient_is_never_markup(html):
    assert 'href="https://example.org/"' not in html
    assert "Anna &lt;a href=" in html


def test_without_a_name_the_e_mail_greets_all_the_same():
    assert "Ciao ciao" in _verification_email_html("", "https://normaai.org/verify", 24)
