import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import proxy_config


class TestProxyConfig(unittest.TestCase):
    def setUp(self):
        patcher = patch.multiple(
            proxy_config,
            PROXY_ENABLED=True,
            PROXY_HOST="127.0.0.1",
            PROXY_PORT="8080",
            PROXY_USERNAME="",
            PROXY_PASSWORD="",
            PROXY_SCHEME="http",
            ALLOW_INSECURE_PROXY_AUTH=False,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_proxy_disabled(self):
        proxy_config.PROXY_ENABLED = False
        self.assertIsNone(proxy_config.get_proxy_url())

    def test_missing_host(self):
        proxy_config.PROXY_HOST = ""
        with self.assertRaises(proxy_config.ProxyConfigError):
            proxy_config.get_proxy_url()

    def test_missing_port(self):
        proxy_config.PROXY_PORT = ""
        with self.assertRaises(proxy_config.ProxyConfigError):
            proxy_config.get_proxy_url()

    def test_proxy_without_auth(self):
        self.assertEqual(proxy_config.get_proxy_url(), "http://127.0.0.1:8080")

    def test_credentials_are_encoded(self):
        proxy_config.PROXY_SCHEME = "https"
        proxy_config.PROXY_USERNAME = "user@name"
        proxy_config.PROXY_PASSWORD = "pass:word"
        self.assertEqual(
            proxy_config.get_proxy_url(),
            "https://user%40name:pass%3Aword@127.0.0.1:8080",
        )

    def test_hosts_valid(self):
        for raw, expected in [
            ("127.0.0.1", "127.0.0.1"),
            ("localhost", "localhost"),
            ("proxy.example.com", "proxy.example.com"),
            ("::1", "[::1]"),
            ("2001:db8::1", "[2001:db8::1]"),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(proxy_config.validate_host(raw), expected)

    def test_hosts_invalid(self):
        for raw in [
            "", "999.999.999.999", "http://example.com", "user@host",
            "invalid host", "a/b", "-host", "host..com", "a" * 254,
            "host\r\n", "fe80::1%eth0", "example.com:80", "éxample.com",
        ]:
            with self.subTest(raw=raw):
                with self.assertRaises(proxy_config.ProxyConfigError):
                    proxy_config.validate_host(raw)

    def test_host_validation_integrated(self):
        proxy_config.PROXY_HOST = "user@host"
        with self.assertRaises(proxy_config.ProxyConfigError):
            proxy_config.get_proxy_url()

    def test_ipv6_url(self):
        proxy_config.PROXY_HOST = "::1"
        self.assertEqual(proxy_config.get_proxy_url(), "http://[::1]:8080")

    def test_port_boundaries(self):
        for raw in ["1", "65535"]:
            with self.subTest(raw=raw):
                self.assertEqual(proxy_config.validate_port(raw), raw)

    def test_ports_invalid(self):
        for raw in ["0", "65536", "-1", "abc", "80/abc", " 80", "٨٠", "9" * 100]:
            with self.subTest(raw=raw):
                with self.assertRaises(proxy_config.ProxyConfigError):
                    proxy_config.validate_port(raw)

    def test_port_validation_integrated(self):
        proxy_config.PROXY_PORT = "65536"
        with self.assertRaises(proxy_config.ProxyConfigError):
            proxy_config.get_proxy_url()

    def test_partial_credentials_rejected(self):
        for user, password in [("user", ""), ("", "password")]:
            with self.subTest(username_present=bool(user)):
                proxy_config.PROXY_USERNAME = user
                proxy_config.PROXY_PASSWORD = password
                with self.assertRaises(proxy_config.ProxyConfigError):
                    proxy_config.get_proxy_url()

    def test_credential_control_and_colon_rejected(self):
        for username, password in [("a:b", "pw"), ("a", "p\r\nw"), ("a", "☃")]:
            with self.assertRaises(proxy_config.ProxyConfigError):
                proxy_config.validate_credentials(username, password)

    def test_http_auth_rejected_by_default(self):
        proxy_config.PROXY_USERNAME = "user"
        proxy_config.PROXY_PASSWORD = "password"
        with self.assertRaises(proxy_config.ProxyConfigError):
            proxy_config.get_proxy_url()

    def test_http_auth_explicit_opt_in(self):
        proxy_config.PROXY_USERNAME = "user"
        proxy_config.PROXY_PASSWORD = "password"
        proxy_config.ALLOW_INSECURE_PROXY_AUTH = "true"
        self.assertEqual(proxy_config.get_proxy_url(), "http://user:password@127.0.0.1:8080")

    def test_invalid_proxy_boolean(self):
        for value in ["yes", "1", "", "tru", " false"]:
            proxy_config.PROXY_ENABLED = value
            with self.assertRaises(proxy_config.ProxyConfigError):
                proxy_config.get_proxy_url()

    def test_case_insensitive_boolean(self):
        proxy_config.PROXY_ENABLED = "TrUe"
        self.assertEqual(proxy_config.get_proxy_url(), "http://127.0.0.1:8080")

    def test_invalid_http_auth_boolean(self):
        proxy_config.ALLOW_INSECURE_PROXY_AUTH = "yes"
        with self.assertRaises(proxy_config.ProxyConfigError):
            proxy_config.get_proxy_url()

    def test_invalid_scheme(self):
        proxy_config.PROXY_SCHEME = "ftp"
        with self.assertRaises(proxy_config.ProxyConfigError):
            proxy_config.get_proxy_url()

    def test_config_error_does_not_echo_values(self):
        proxy_config.PROXY_HOST = "not a host private-canary"
        with self.assertRaises(proxy_config.ProxyConfigError) as ctx:
            proxy_config.get_proxy_url()
        self.assertNotIn("private-canary", str(ctx.exception))


    def test_unset_flag_with_proxy_config_fails(self):
        proxy_config.PROXY_ENABLED = None
        with self.assertRaises(proxy_config.ProxyConfigError):
            proxy_config.get_proxy_url()

    def test_unset_flag_without_proxy_settings_remains_direct(self):
        proxy_config.PROXY_ENABLED = None
        proxy_config.PROXY_HOST = ""
        proxy_config.PROXY_PORT = ""
        self.assertIsNone(proxy_config.get_proxy_url())

    def test_explicit_disabled_with_proxy_settings_remains_direct(self):
        proxy_config.PROXY_ENABLED = "false"
        self.assertIsNone(proxy_config.get_proxy_url())

    def test_legacy_numeric_ip_forms_rejected(self):
        for host in ("0x7f000001", "0x7f.0.0.1", "0177.0.0.1", "2130706433", "127.1"):
            with self.subTest(host=host):
                with self.assertRaises(proxy_config.ProxyConfigError):
                    proxy_config.validate_host(host)


if __name__ == "__main__":
    unittest.main()
