"""Validated configuration for an authorized HTTP(S) proxy."""
import os
import re
from ipaddress import ip_address
from urllib.parse import quote

PROXY_ENABLED = os.getenv("PROXY_ENABLED")
PROXY_HOST = os.getenv("PROXY_HOST", "")
PROXY_PORT = os.getenv("PROXY_PORT", "")
PROXY_USERNAME = os.getenv("PROXY_USERNAME", "")
PROXY_PASSWORD = os.getenv("PROXY_PASSWORD", "")
PROXY_SCHEME = os.getenv("PROXY_SCHEME", "http")
ALLOW_INSECURE_PROXY_AUTH = os.getenv("ALLOW_INSECURE_PROXY_AUTH", "false")
TIMEOUT = 15
TEST_URL = "https://httpbin.org/ip"


class ProxyConfigError(ValueError):
    """Error messages deliberately contain no configuration values."""


def parse_bool(value, name):
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in {"true", "false"}:
        return value.lower() == "true"
    raise ProxyConfigError("Invalid " + name)


def validate_host(host):
    if not isinstance(host, str) or not host or len(host) > 253 or "%" in host:
        raise ProxyConfigError("Invalid proxy host")
    try:
        ip = ip_address(host)
    except ValueError:
        label = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
        if re.fullmatch(r"(?:[0-9]+|0[xX][0-9A-Fa-f]+)(?:\.(?:[0-9]+|0[xX][0-9A-Fa-f]+))*", host) or not all(
            re.fullmatch(label, part) for part in host.split(".")
        ):
            raise ProxyConfigError("Invalid proxy host") from None
        return host
    return f"[{ip}]" if ip.version == 6 else str(ip)


def validate_port(port):
    if not isinstance(port, str) or not re.fullmatch(r"[0-9]{1,5}", port):
        raise ProxyConfigError("Invalid proxy port")
    number = int(port)
    if not 1 <= number <= 65535:
        raise ProxyConfigError("Invalid proxy port")
    return str(number)


def validate_credentials(username, password):
    if not isinstance(username, str) or not isinstance(password, str):
        raise ProxyConfigError("Invalid proxy credentials")
    if bool(username) != bool(password):
        raise ProxyConfigError("Both proxy credentials are required")
    if not username:
        return False
    if ":" in username or any(
        ord(ch) < 32 or 127 <= ord(ch) < 160 or ord(ch) > 255
        for value in (username, password)
        for ch in value
    ):
        raise ProxyConfigError("Invalid proxy credentials")
    return True


def get_proxy_url():
    if PROXY_ENABLED is None:
        if any((PROXY_HOST, PROXY_PORT, PROXY_USERNAME, PROXY_PASSWORD)):
            raise ProxyConfigError("Explicit PROXY_ENABLED required when proxy settings are present")
        return None
    if not parse_bool(PROXY_ENABLED, "PROXY_ENABLED"):
        return None
    if not PROXY_HOST or not PROXY_PORT:
        raise ProxyConfigError("Missing proxy host or port")
    host = validate_host(PROXY_HOST)
    port = validate_port(PROXY_PORT)
    scheme = PROXY_SCHEME.lower() if isinstance(PROXY_SCHEME, str) else ""
    if scheme not in {"http", "https"}:
        raise ProxyConfigError("Invalid proxy scheme")
    has_auth = validate_credentials(PROXY_USERNAME, PROXY_PASSWORD)
    allow_insecure = parse_bool(ALLOW_INSECURE_PROXY_AUTH, "ALLOW_INSECURE_PROXY_AUTH")
    if has_auth:
        if scheme == "http" and not allow_insecure:
            raise ProxyConfigError("HTTP proxy authentication requires explicit opt-in")
        username = quote(PROXY_USERNAME, safe="")
        password = quote(PROXY_PASSWORD, safe="")
        return f"{scheme}://{username}:{password}@{host}:{port}"
    return f"{scheme}://{host}:{port}"
