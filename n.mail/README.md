# n.mail 1.0 (Build 12)

English release notes: [CHANGELOG.en.md](CHANGELOG.en.md).

A mail client with both a web interface and a terminal application (nmail). It works with an existing Postfix and Dovecot installation. It does not use a database or external Python packages.

Included in [n.suite](../README.md).

## Requirements

- Ubuntu 22.04 or 24.04, Python 3.10+, and sudo for installation.
- A working Dovecot IMAP service and Postfix submission service on port 587.
- nginx and a TLS certificate (for example, from certbot) for public web access.
- The installer can install dovecot-imapd and postfix with -y; their service configuration is a separate step.

## Installation

Recommended:

    sudo nsuite install mail

Direct installation:

    sudo bash install.sh               # Terminal client and n-mail service (127.0.0.1:8090)
    sudo bash install.sh --no-service  # Terminal client only
    sudo bash install.sh -y            # Also install missing packages through apt-get

After installation, run sudo nmail setup. The installer creates an example configuration for example.com; the client reports that setup is incomplete until a real domain is configured.

Running the installer again updates the application and preserves configuration. If the self-test fails, the previous release is restored.

Remove with sudo bash uninstall.sh. Add --purge to also remove /etc/n-mail.

See the suite [installation guide](../docs/INSTALL.md).

## Features

- Inbox, Sent, Spam and Trash folders.
- Read, reply, reply all, compose and send messages with attachments (20 MB default limit).
- Move messages to Trash; permanent deletion from Trash requires confirmation.
- Mark messages as read or unread; move messages to or from Spam.
- Sent messages are saved in the Sent folder.
- Keyboard shortcuts support the Russian keyboard layout; long fields wrap on narrow terminals.
- The terminal client loads approximately the latest 100 messages from a folder.

## Commands

| Command | Purpose |
|---|---|
| nmail | Two-pane terminal client |
| nmail setup | Initial setup; supports --domain, --users, --imap-host and --smtp-host |
| nmail web | Starts the web server (normally managed by n-mail.service) |
| nmail list [folder] [N] | Lists recent messages; folders: inbox, sent, junk, trash |
| nmail send -t RECIPIENT [-s SUBJECT] [-a FILE]... | Sends a message; body is read from standard input |
| nmail version | Shows version |
| nmail --selftest | Runs installation self-test |

### Terminal shortcuts

| Key | Action |
|---|---|
| Up / Down, J / K | Select a message; PgUp, PgDn and Space scroll the message |
| Tab, 1–4 | Switch folders |
| Enter | Open message (R to reply, A for attachments) |
| N / R / Shift+R | Compose / reply / reply all |
| D | Delete |
| M / S | Mark read or unread / move to or from Spam |
| A / U / Q | Save attachments / refresh / quit |

The password is requested at startup. It can be supplied through password or password_file in ~/.config/nmail/config.toml (file mode 600), or through NMAIL_PASSWORD. See packaging/config.example.toml.

## Configuration

Configuration layers, from lowest to highest priority:

1. Built-in defaults (example.com; no allowed users).
2. /etc/n-mail/config.json, or the path in NMAIL_CONFIG. Shared with the web client; see packaging/config.example.json.
3. ~/.config/nmail/config.toml. Per-user settings for the terminal client only.

Important settings include domain, from_name, imap_host and imap_port (default 127.0.0.1:993), smtp_host and smtp_port (default 127.0.0.1:587 with STARTTLS), imap_verify, smtp_verify, allowed_users, page_size, max_attachment_mb, listen_host, listen_port, secure_cookie and session_hours.

After editing the service configuration, restart it:

    sudo systemctl restart n-mail

Check status with systemctl status n-mail and logs with journalctl -u n-mail -f. The service uses DynamicUser and systemd sandboxing (packaging/n-mail.service).

## Publishing the web interface

Replace example.com with your domain.

1. Create a DNS A record for webmail pointing to the server.
2. Install the HTTP nginx configuration from packaging/nginx-webmail-http.conf in sites-available, enable it and reload nginx after nginx -t succeeds.
3. Obtain a certificate: sudo certbot certonly --webroot -w /var/www/letsencrypt -d webmail.example.com.
4. Switch to packaging/nginx-webmail.conf, which enables HTTPS, proxies to port 8090 and rate-limits /api/login. Validate and reload nginx.

These steps do not change the main website or the mail server configuration.

## Security

See the suite [security model](../docs/SECURITY.md). n.mail-specific safeguards:

- Login performs real authentication against Dovecot and is limited to allowed_users. An empty allowlist blocks login.
- Sessions use signed HttpOnly, Secure and SameSite=Strict cookies. The service keeps the password in memory only; users must sign in again after a restart.
- Five failed attempts trigger a 15-minute lockout by address and username; nginx adds another rate limit. POST requests require the X-NMail header and a matching Origin.
- Incoming HTML is sanitized with an allowlist and sandboxed. Scripts, forms and frames are removed; remote images are disabled by default.
- Attachments are downloaded rather than rendered in the browser. Terminal output strips control characters from messages.
- Outgoing mail uses localhost:587 with STARTTLS and authentication. Message bodies are encoded as 7-bit; addresses must be ASCII or IDN-compatible.

## Troubleshooting

| Symptom | Check |
|---|---|
| Setup is incomplete | Run sudo nmail setup and configure the domain and allowed users |
| Web login fails | Check journalctl -u n-mail -f, allowed_users and whether the service was restarted |
| IMAP or SMTP unavailable | Verify that Dovecot and Postfix are installed and running; check configured hosts and ports |
| Verify installation | Run nmail --selftest |

Tests use mocked IMAP and SMTP services:

    python3 -m unittest discover -s tests
    python3 tests/tui_smoke.py

Not currently supported: message search, drafts, multiple accounts or folders beyond the four listed.

Architecture: [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md). Suite overview: [../README.md](../README.md).
