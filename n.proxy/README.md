# n.proxy 1.0 (Build 10)

English release notes: [CHANGELOG.en.md](CHANGELOG.en.md).

Shared HTTP/HTTPS proxy library for n.suite network applications. Uses only the Python 3.10+ standard library.

Suite overview: [../README.md](../README.md). Architecture: [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md). Installation: [../docs/INSTALL.md](../docs/INSTALL.md).

## Features

- HTTP proxy with HTTPS tunneling through CONNECT.
- Basic authentication with an optional username/password pair.
- Shared configuration for processes running as root and members of the nbots group.
- Atomic configuration writes with mode 640 and root:nbots ownership.
- Telegram Bot API connectivity check without requiring a bot token.
- SOCKS5 is not supported because the Python standard library does not include a SOCKS client.

## Configuration

Default file: /etc/n-suite/proxy.json. Set NPROXY_CONFIG to use a different path.

| Field | Value |
|---|---|
| enabled | true or false; the string "false" does not enable the proxy |
| host | Proxy address without a scheme or path |
| port | Integer from 1 to 65535 |
| username, password | Optional pair; both must be provided together |

Manage the proxy with sudo nbots proxy. The password is not passed as a command-line argument and is not displayed in the interface.

## API

| Object | Purpose |
|---|---|
| ProxyConfig | Proxy settings; validate() checks the values |
| ProxyError | Configuration or connection error |
| load_config(path=None) | Loads configuration; returns a disabled proxy if the file is missing |
| save_config(config, path=None) | Validates and atomically writes configuration |
| build_opener(config=None) | Returns a urllib opener configured for the proxy |
| test_proxy(config=None, timeout=15) | Tests Telegram connectivity through the proxy |

Example:

    from nproxy import build_opener

    opener = build_opener()
    with opener.open("https://api.telegram.org", timeout=15) as response:
        print(response.status)

## Tests

Run from the n.proxy directory:

    python3 -B -m unittest discover -s tests
