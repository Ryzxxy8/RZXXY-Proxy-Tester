# RZXXY Proxy Tester

A lightweight Python tool for testing internet
connectivity and HTTP proxy configuration.

## Features

- Check internet connectivity
- Display public IP information
- Check HTTP response status
- Enable or disable proxy configuration
- Read proxy settings from environment variables

## Requirements

- Python 3.10+
- requests

## Installation

git clone https://github.com/Ryzxxy8/RZXXY-Proxy-Tester.git

cd RZXXY-Proxy-Tester

python3 -m pip install --only-binary=:all: --require-hashes -r requirements.txt

## Usage

python3 src/proxy_checker.py

## Testing

python3 -m unittest discover -s tests -v

## Security

Never commit proxy credentials or .env files.

## Project Status

Development in progress.

## Developer

RZXXY

## Phase 1 Security Configuration

Use only proxies you are authorized to access. The defaults make a direct
HTTPS request. Set `PROXY_ENABLED=true` to require a proxy; invalid or incomplete
enabled settings stop the request rather than falling back to a direct connection.

| Environment variable | Default / supported value |
| --- | --- |
| PROXY_ENABLED | unset permits direct mode only if no proxy settings exist; explicitly true or false (case insensitive) |
| PROXY_HOST | hostname, IPv4, or unbracketed IPv6 |
| PROXY_PORT | 1–65535 |
| PROXY_USERNAME, PROXY_PASSWORD | empty; supply both or neither |
| PROXY_SCHEME | http; http or https (scheme of the proxy itself) |
| ALLOW_INSECURE_PROXY_AUTH | false; only explicit true permits credentials over an unencrypted HTTP proxy |

Choose an HTTPS proxy for authenticated connections whenever supported.
The HTTPS test endpoint does not itself encrypt authentication to an HTTP
proxy. An HTTP proxy must be trusted even when the target uses HTTPS.
Proxy credentials belong in a private runtime environment, never in code,
command history, logs or GitHub. The checker does not inherit environment
proxy variables or netrc credentials, verifies TLS certificates and does
not follow redirects. "Proxy Configured" is not independent proof of the
network route. Exit codes: 0 success; 1 connection or response error;
2 invalid configuration. Offline unit tests use mocked requests.


## Phase 1.1 safeguards

- If any proxy host, port or authentication value is configured, explicitly set
  `PROXY_ENABLED=true` to require the proxy or `PROXY_ENABLED=false` to consciously
  request direct mode. Missing flags with proxy settings fail before networking.
- Response bodies are streamed and capped at 16 KiB; compressed responses and
  invalid/oversized Content-Length are rejected before consumption. Redirects
  are rejected before Requests' redirect preparation can drain their body.
- The network budget is 15 seconds, with 5-second connect/read inactivity
  timeouts and a monotonic elapsed budget. A POSIX alarm enforces the wall-clock
  deadline in a CLI main thread where supported; other runtimes check time at
  network/read boundaries and may exceed the budget during blocking DNS or
  response-header reads. No unsupported hard-timeout guarantee is made.
- The reported address comes from the HTTPS endpoint. Private, reserved and
  multicast addresses are not labeled public. It is not independent proof of
  the IP route.
- Runtime dependencies and portable wheels are version/hash pinned. CI runs
  Python regression tests, a dependency advisory audit and a redacted Gitleaks
  history scan. Review and refresh pins when security updates are released.
- Use offline tests before any authorized real proxy test; never paste credentials
  into a public issue or terminal history.
