"""Run a connectivity check without sending secrets to stdout."""
from ipaddress import ip_address

import requests

from proxy_config import TEST_URL, TIMEOUT, ProxyConfigError, get_proxy_url


def _validated_origin(data):
    if not isinstance(data, dict) or not isinstance(data.get("origin"), str):
        raise ValueError("Invalid IP response")
    values = data["origin"].split(",")
    if not 1 <= len(values) <= 8:
        raise ValueError("Invalid IP response")
    if any("%" in value for value in values):
        raise ValueError("Invalid IP response")
    return ", ".join(str(ip_address(value.strip())) for value in values)


def check_connection():
    print()
    print("=== RZXXY PROXY TESTER ===")
    try:
        proxy_url = get_proxy_url()
    except ProxyConfigError as error:
        print("[-] Configuration Error:", str(error))
        return 2

    # Never inherit HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, NO_PROXY or netrc.
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else {}
    if proxy_url and proxy_url.startswith("http://"):
        print("[!] HTTP proxy transport is not encrypted.")
    try:
        with requests.Session() as session:
            session.trust_env = False
            response = session.get(
                TEST_URL,
                proxies=proxies,
                timeout=TIMEOUT,
                verify=True,
                allow_redirects=False,
            )
            response.raise_for_status()
            if not 200 <= response.status_code < 300:
                print("[-] Unexpected HTTP status")
                return 1
            try:
                public_ip = _validated_origin(response.json())
            except ValueError:
                print("[-] Invalid IP response")
                return 1
    except requests.exceptions.RequestException as error:
        print("[-] Connection Error:", type(error).__name__)
        return 1

    print()
    print("[+] Connection Successful")
    print("[+] Public IP:", public_ip)
    print("[+] Status:", response.status_code)
    print("[+] Proxy Configured:", bool(proxy_url))
    return 0


if __name__ == "__main__":
    raise SystemExit(check_connection())
