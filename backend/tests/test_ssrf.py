import pytest

from app.core.errors import AppError
from app.core.ssrf import is_prohibited_ip, validate_safe_url


def test_prohibited_ips():
    assert is_prohibited_ip("127.0.0.1") is True
    assert is_prohibited_ip("127.0.0.2") is True
    assert is_prohibited_ip("10.0.0.1") is True
    assert is_prohibited_ip("172.16.0.1") is True
    assert is_prohibited_ip("192.168.1.1") is True
    assert is_prohibited_ip("169.254.169.254") is True  # Cloud metadata IP
    assert is_prohibited_ip("0.0.0.0") is True
    assert is_prohibited_ip("::1") is True
    assert is_prohibited_ip("fe80::1") is True

    # Public IP
    assert is_prohibited_ip("8.8.8.8") is False
    assert is_prohibited_ip("1.1.1.1") is False


def test_ssrf_rejects_localhost_and_internal_hosts():
    with pytest.raises(AppError) as exc:
        validate_safe_url("http://localhost:8000/secret")
    assert exc.value.code == "SSRF_BLOCKED"

    with pytest.raises(AppError) as exc:
        validate_safe_url("http://127.0.0.1:5432")
    assert exc.value.code == "SSRF_BLOCKED"

    with pytest.raises(AppError) as exc:
        validate_safe_url("http://169.254.169.254/latest/meta-data/")
    assert exc.value.code == "SSRF_BLOCKED"


def test_ssrf_rejects_credentials_and_schemes():
    with pytest.raises(AppError) as exc:
        validate_safe_url("ftp://example.com/file.txt")
    assert exc.value.code == "INVALID_URL_SCHEME"

    with pytest.raises(AppError) as exc:
        validate_safe_url("http://admin:password@example.com")
    assert exc.value.code == "INVALID_URL"
