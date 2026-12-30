"""Exercise the requests adapter interface without network traffic."""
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


class TestRequestsIntegration(unittest.TestCase):
    def test_effective_routing_and_tls(self):
        response = requests.Response()
        response.status_code = 200
        response._content = b'{"origin":"203.0.113.25"}'
        response._content_consumed = True
        for enabled in (False, True):
            with self.subTest(enabled=enabled), patch.multiple(
                config, PROXY_ENABLED=enabled, PROXY_HOST="127.0.0.1",
                PROXY_PORT="8080", PROXY_USERNAME="", PROXY_PASSWORD="",
                PROXY_SCHEME="http", ALLOW_INSECURE_PROXY_AUTH=False,
            ), patch.dict(
                os.environ, {
                    "HTTP_PROXY": "http://invalid.example:1",
                    "HTTPS_PROXY": "http://invalid.example:1",
                    "ALL_PROXY": "http://invalid.example:1",
                    "NO_PROXY": "*",
                    "REQUESTS_CA_BUNDLE": "/nonexistent",
                },
            ), patch.object(
                requests.adapters.HTTPAdapter, "send", return_value=response
            ) as send, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(checker.check_connection(), 0)
                send.assert_called_once()
                kwargs = send.call_args.kwargs
                expected = {
                    "http": "http://127.0.0.1:8080",
                    "https": "http://127.0.0.1:8080",
                } if enabled else {}
                self.assertEqual(dict(kwargs["proxies"]), expected)
                self.assertIs(kwargs["verify"], True)
                self.assertIs(kwargs["stream"], True)

    def test_redirect_body_is_not_drained_by_requests(self):
        response = requests.Response()
        response.status_code = 302
        response.headers["Location"] = "https://example.invalid/"
        from unittest.mock import Mock
        response.raw = Mock()
        with patch.multiple(
            config, PROXY_ENABLED=False, PROXY_HOST="", PROXY_PORT="", PROXY_USERNAME="",
            PROXY_PASSWORD="",
        ), patch.object(
            requests.adapters.HTTPAdapter, "send", return_value=response
        ) as send, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(checker.check_connection(), 1)
        send.assert_called_once()
        response.raw.read.assert_not_called()

    def test_rejected_encoding_never_downloaded_by_requests(self):
        response = requests.Response()
        response.status_code = 200
        response.headers["Content-Encoding"] = "gzip"
        from unittest.mock import Mock
        response.raw = Mock()
        with patch.multiple(
            config, PROXY_ENABLED=False, PROXY_HOST="", PROXY_PORT="", PROXY_USERNAME="",
            PROXY_PASSWORD="",
        ), patch.object(
            requests.adapters.HTTPAdapter, "send", return_value=response
        ) as send, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(checker.check_connection(), 1)
        send.assert_called_once()
        response.raw.read.assert_not_called()
