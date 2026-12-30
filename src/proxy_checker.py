"""Run a bounded connectivity check without sending secrets to stdout."""
import contextlib
import json
import signal
import threading
import time
from ipaddress import ip_address

import requests

from proxy_config import TEST_URL, TIMEOUT, ProxyConfigError, get_proxy_url

MAX_RESPONSE_BYTES = 16 * 1024
IO_TIMEOUT = 5


class ResponseRejected(Exception):
    """Sanitized response errors with no remote data."""


class DeadlineExceeded(Exception):
    """The request has exceeded its time budget."""


def _check_deadline(deadline):
    if time.monotonic() >= deadline:
        raise DeadlineExceeded()


@contextlib.contextmanager
def _network_deadline(seconds):
    """Use a POSIX wall-clock alarm when available; otherwise check the deadline
    at network/read boundaries. Do not disturb another caller's existing timer.
    """
    deadline = time.monotonic() + seconds

    def expire(_signum, _frame):
        raise DeadlineExceeded()

    previous = None
    armed = False
    if (
        threading.current_thread() is threading.main_thread()
        and all(hasattr(signal, name) for name in ("SIGALRM", "ITIMER_REAL", "getitimer", "setitimer"))
    ):
        try:
            if signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0):
                previous = signal.signal(signal.SIGALRM, expire)
                signal.setitimer(signal.ITIMER_REAL, seconds)
                armed = True
        except (OSError, ValueError, NotImplementedError):
            if previous is not None:
                signal.signal(signal.SIGALRM, previous)
                previous = None
    try:
        yield deadline
        _check_deadline(deadline)
    finally:
        if armed:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)


def _validated_origin(data):
    if not isinstance(data, dict) or not isinstance(data.get("origin"), str):
        raise ValueError("Invalid IP response")
    values = data["origin"].split(",")
    if not 1 <= len(values) <= 8 or any("%" in value for value in values):
        raise ValueError("Invalid IP response")
    return ", ".join(str(ip_address(value.strip())) for value in values)


def _all_public(origin):
    ips = [ip_address(value.strip()) for value in origin.split(",")]
    return all(ip.is_global and not ip.is_multicast for ip in ips)


def _validate_headers(response, *args, **kwargs):
    # In Requests this response hook runs before redirect resolution, which can
    # otherwise consume a redirect's body even with allow_redirects=False.
    try:
        if not 200 <= response.status_code < 300:
            raise ResponseRejected("Unexpected HTTP status")
        encoding = response.headers.get("Content-Encoding", "identity")
        if encoding.strip().lower() != "identity":
            raise ResponseRejected("Unsupported response encoding")
        length = response.headers.get("Content-Length")
        if length is not None:
            if not length.isascii() or not length.isdecimal() or len(length) > 10:
                raise ResponseRejected("Invalid response length")
            if int(length) > MAX_RESPONSE_BYTES:
                raise ResponseRejected("Response too large")
    except ResponseRejected:
        response.close()
        raise
    return response


def _read_origin(response, deadline):
    _validate_headers(response)
    body = bytearray()
    # Small, uncompressed reads let us enforce the decoded-size cap and check
    # the elapsed budget frequently, including chunked/slow responses.
    for chunk in response.iter_content(chunk_size=1):
        _check_deadline(deadline)
        if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
            raise ResponseRejected("Response too large")
        body.extend(chunk)
    _check_deadline(deadline)
    try:
        # Avoid Requests' automatic, potentially unbounded JSON decoding path.
        data = json.loads(body)
        return _validated_origin(data)
    except (ValueError, RecursionError):
        raise ResponseRejected("Invalid IP response") from None


def check_connection():
    print()
    print("=== RZXXY PROXY TESTER ===")
    try:
        proxy_url = get_proxy_url()
    except ProxyConfigError as error:
        print("[-] Configuration Error:", str(error))
        return 2

    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else {}
    if proxy_url and proxy_url.startswith("http://"):
        print("[!] HTTP proxy transport is not encrypted.")
    try:
        with _network_deadline(TIMEOUT) as deadline, requests.Session() as session:
            session.trust_env = False
            with session.get(
                TEST_URL,
                proxies=proxies,
                timeout=(IO_TIMEOUT, IO_TIMEOUT),
                verify=True,
                allow_redirects=False,
                stream=True,
                headers={"Accept-Encoding": "identity"},
                hooks={"response": _validate_headers},
            ) as response:
                _check_deadline(deadline)
                origin = _read_origin(response, deadline)
                status = response.status_code
    except DeadlineExceeded:
        print("[-] Connection Error: deadline exceeded")
        return 1
    except ResponseRejected as error:
        print("[-]", str(error))
        return 1
    except requests.exceptions.RequestException as error:
        print("[-] Connection Error:", type(error).__name__)
        return 1

    print()
    print("[+] Connection Successful")
    if _all_public(origin):
        print("[+] Reported Public IP:", origin)
    else:
        print("[!] Reported IP (contains non-public address):", origin)
    print("[+] Status:", status)
    print("[+] Proxy Configured:", bool(proxy_url))
    return 0


if __name__ == "__main__":
    raise SystemExit(check_connection())
