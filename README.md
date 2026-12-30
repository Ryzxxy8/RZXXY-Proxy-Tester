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

- Python 3.9+
- requests

## Installation

git clone https://github.com/Ryzxxy8/RZXXY-Proxy-Tester.git

cd RZXXY-Proxy-Tester

python3 -m pip install requests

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
| PROXY_ENABLED | false; true or false (case insensitive) |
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
