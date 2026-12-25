"""
Tests sobre src/core/link_checker.py: que codigo HTTP cuenta como link roto.
Sin red -- se mockea requests.head, porque lo que se esta anclando es la
politica (401 vive, 404 muerto, 503 solo si persiste), no archive.org.
"""

from unittest.mock import patch

import pytest

from src.core import link_checker


class _Response:
    def __init__(self, status_code: int):
        self.status_code = status_code


def _with_statuses(*statuses):
    """Mockea head() devolviendo un status distinto por llamada (el ultimo se repite)."""
    seq = list(statuses)
    return patch.object(
        link_checker.requests,
        "head",
        side_effect=lambda *a, **k: _Response(seq.pop(0) if len(seq) > 1 else seq[0]),
    )


@pytest.mark.parametrize("status", [404, 410])
def test_not_found_is_a_failure(status):
    with _with_statuses(status):
        assert link_checker.download_url_failure("http://x", retries=2) == str(status)


def test_login_required_is_not_a_failure():
    # archive.org responde 401 en items access-restricted: el archivo existe.
    with _with_statuses(401):
        assert link_checker.download_url_failure("http://x", retries=2) is None


def test_persistent_503_is_a_failure():
    # Un archivo inexistente DENTRO de un zip (view_archive.php) da 503, no 404.
    with _with_statuses(503):
        assert link_checker.download_url_failure("http://x", retries=2) == "503"


def test_transient_503_is_tolerated():
    # Rate-limit de archive.org en un chequeo masivo (issue #100): se recupera.
    with _with_statuses(503, 200):
        assert link_checker.download_url_failure("http://x", retries=2) is None


def test_network_error_reports_the_exception_name():
    with patch.object(link_checker.requests, "head", side_effect=link_checker.requests.ReadTimeout()):
        assert link_checker.download_url_failure("http://x", retries=1) == "ReadTimeout"
