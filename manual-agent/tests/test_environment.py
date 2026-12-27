import pytest

from agent.environment import NOT_FOUND, STATUSES, list_status_class, lookup_http_status


def test_existing_code():
    assert lookup_http_status("404").startswith("404 Not Found:")


@pytest.mark.parametrize("raw", [" 404 ", "HTTP 404", "404 Not Found", "not-found", "код 404"])
def test_code_is_normalized(raw):
    assert lookup_http_status(raw).startswith("404 Not Found:")


@pytest.mark.parametrize("raw", ["418", "4040", "", "400 401"])
def test_unknown_code(raw):
    assert lookup_http_status(raw).startswith(NOT_FOUND)


def test_environment_size():
    assert 5 <= len(STATUSES) <= 10


def test_status_class_lists_only_its_codes():
    result = list_status_class("3XX")
    assert "301 Moved Permanently, 304 Not Modified" in result
    assert "404" not in result


def test_unknown_class():
    assert list_status_class("9xx").startswith(NOT_FOUND)
