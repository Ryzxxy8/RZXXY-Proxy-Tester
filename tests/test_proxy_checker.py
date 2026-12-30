import contextlib
import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import proxy_checker as checker
import proxy_config as config


class TestProxyChecker(unittest.TestCase):
    def setUp(self):
        settings = patch.multiple(
            config,
            PROXY_ENABLED=True,
            PROXY_HOST="127.0.0.1",
            PROXY_PORT="8080",
            PROXY_USERNAME="",
            PROXY_PASSWORD="",
            PROXY_SCHEME="http",
            ALLOW_INSECURE_PROXY_AUTH=False,
        )
        settings.start()
        self.addCleanup(settings.stop)
        sessions = patch.object(checker.requests, "Session")
        self.factory = sessions.start()
        self.addCleanup(sessions.stop)
        self.session = self.factory.return_value.__enter__.return_value
        self.response = self.session.get.return_value.__enter__.return_value
        self.response.status_code = 200
        self.response.headers = {}
        self.response.iter_content.return_value = [b'{"origin":"203.0.113.25"}']

    def run_check(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = checker.check_connection()
        return status, output.getvalue()

    def test_missing_configuration_never_starts_session(self):
        config.PROXY_PORT = ""
        status, _ = self.run_check()
        self.assertEqual(status, 2)
        self.factory.assert_not_called()

    def test_invalid_boolean_never_starts_session(self):
        config.PROXY_ENABLED = "tru"
        status, _ = self.run_check()
        self.assertEqual(status, 2)
        self.factory.assert_not_called()

    def test_invalid_host_never_starts_session(self):
        config.PROXY_HOST = "host/path"
        status, _ = self.run_check()
        self.assertEqual(status, 2)
        self.factory.assert_not_called()

    def test_direct_mode_ignores_environment(self):
        config.PROXY_ENABLED = False
        with patch.dict(
            os.environ,
            {"HTTP_PROXY": "http://invalid.example:1", "HTTPS_PROXY": "http://invalid.example:1",
             "ALL_PROXY": "http://invalid.example:1", "NO_PROXY": "*"},
        ):
            status, _ = self.run_check()
        self.assertEqual(status, 0)
        self.assertIs(self.session.trust_env, False)
        self.session.get.assert_called_once_with(
            config.TEST_URL, proxies={}, timeout=(5, 5), verify=True, allow_redirects=False, stream=True,
            headers={"Accept-Encoding": "identity"}, hooks={"response": checker._validate_headers}
        )

    def test_enabled_mode_explicit_proxy_and_tls(self):
        status, _ = self.run_check()
        self.assertEqual(status, 0)
        self.assertIs(self.session.trust_env, False)
        proxy = "http://127.0.0.1:8080"
        self.session.get.assert_called_once_with(
            config.TEST_URL, proxies={"http": proxy, "https": proxy},
            timeout=(5, 5), verify=True, allow_redirects=False, stream=True,
            headers={"Accept-Encoding": "identity"}, hooks={"response": checker._validate_headers}
        )

    def test_connection_error_does_not_fallback_or_echo(self):
        self.session.get.side_effect = requests.exceptions.ProxyError("private-canary")
        status, output = self.run_check()
        self.assertEqual(status, 1)
        self.assertNotIn("private-canary", output)
        self.session.get.assert_called_once()

    def test_invalid_json_type(self):
        self.response.iter_content.return_value = [b"[]"]
        status, _ = self.run_check()
        self.assertEqual(status, 1)

    def test_invalid_response_redaction(self):
        self.response.iter_content.return_value = [b'{"origin":"not-an-ip private-canary"}']
        status, output = self.run_check()
        self.assertEqual(status, 1)
        self.assertNotIn("private-canary", output)

    def test_scoped_ipv6_response_redaction(self):
        self.response.iter_content.return_value = [b'{"origin":"fe80::1%private-canary"}']
        status, output = self.run_check()
        self.assertEqual(status, 1)
        self.assertNotIn("private-canary", output)

    def test_redirect_not_followed_or_successful(self):
        self.response.status_code = 302
        status, _ = self.run_check()
        self.assertEqual(status, 1)

    def test_tls_error(self):
        self.session.get.side_effect = requests.exceptions.SSLError("private-canary")
        status, output = self.run_check()
        self.assertEqual(status, 1)
        self.assertNotIn("private-canary", output)

    def test_success_public_ip(self):
        status, output = self.run_check()
        self.assertEqual(status, 0)
        self.assertIn("203.0.113.25", output)

    def test_http_auth_blocked_before_network(self):
        config.PROXY_USERNAME = "synthetic-user"
        config.PROXY_PASSWORD = "private-canary"
        status, output = self.run_check()
        self.assertEqual(status, 2)
        self.assertNotIn("private-canary", output)
        self.factory.assert_not_called()


    def test_implicit_direct_mode_with_proxy_configuration_blocked(self):
        config.PROXY_ENABLED = None
        status, _ = self.run_check()
        self.assertEqual(status, 2)
        self.factory.assert_not_called()

    def test_oversized_content_length_rejected_before_read(self):
        self.response.headers = {"Content-Length": str(checker.MAX_RESPONSE_BYTES + 1)}
        status, _ = self.run_check()
        self.assertEqual(status, 1)
        self.response.iter_content.assert_not_called()
        self.response.close.assert_called()

    def test_compression_rejected_before_read(self):
        self.response.headers = {"Content-Encoding": "gzip"}
        status, _ = self.run_check()
        self.assertEqual(status, 1)
        self.response.iter_content.assert_not_called()

    def test_invalid_content_length_rejected(self):
        self.response.headers = {"Content-Length": "8, 100"}
        status, _ = self.run_check()
        self.assertEqual(status, 1)
        self.response.iter_content.assert_not_called()

    def test_streamed_overflow_rejected(self):
        self.response.iter_content.return_value = [b"a" * checker.MAX_RESPONSE_BYTES, b"x"]
        status, output = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("Response too large", output)

    def test_deep_json_does_not_escape(self):
        self.response.iter_content.return_value = [b"[" * 6000, b"0", b"]" * 6000]
        status, output = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("Invalid IP response", output)

    def test_monotonic_deadline_during_body(self):
        with patch.object(checker.time, "monotonic", side_effect=[0, 1, 16]):
            status, output = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("deadline exceeded", output)

    def test_private_and_special_ips_not_labeled_public(self):
        for address in ("127.0.0.1", "192.168.1.1", "224.0.0.1", "203.0.113.25"):
            with self.subTest(address=address):
                self.response.iter_content.return_value = [b'{"origin":"' + address.encode() + b'"}']
                status, output = self.run_check()
                self.assertEqual(status, 0)
                self.assertIn("non-public", output)
                self.assertNotIn("Reported Public IP", output)

    def test_global_ip_labeled_reported_public(self):
        self.response.iter_content.return_value = [b'{"origin":"8.8.8.8"}']
        status, output = self.run_check()
        self.assertEqual(status, 0)
        self.assertIn("Reported Public IP: 8.8.8.8", output)


if __name__ == "__main__":
    unittest.main()
