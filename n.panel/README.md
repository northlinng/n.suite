# n.panel 1.0 (Build 18)

English release notes: [CHANGELOG.en.md](CHANGELOG.en.md).

A web-based server control panel designed as a desktop environment. The default theme uses the n.ui palette; Windows XP and Windows 98/ME-inspired themes are also available.

The panel uses only the Python standard library, loads no external assets and makes no requests to third-party services. It works in desktop and mobile browsers, with maximized windows, large controls and long-press support.

Included in [n.suite](../README.md).

## Requirements

- Debian or Ubuntu, Python 3.10+ and sudo.
- apt is used by the updates section.
- Optional tools: iproute2 (ss) for network information, ufw for firewall management and cron for scheduled tasks.
- Install missing suite dependencies with sudo nsuite doctor --fix.

## Installation

    sudo nsuite install panel

Direct installation:

    sudo bash install.sh

Options include -y (no prompts; creates an admin account with a random password), --no-service (no systemd service), --ip ADDRESS (external address for the certificate) and --local-only (bind to 127.0.0.1 without HTTPS).

The installer places the application in /opt/n-panel, creates the n-panel service, runs a self-test and restores the previous release if the test fails. If no panel accounts exist, it offers to create the first one. Later, use sudo npanel passwd USER.

See the suite [installation guide](../docs/INSTALL.md).

## Access

By default, the installer configures HTTPS on port 8765 with a self-signed certificate. Open https://SERVER_ADDRESS:8765.

On first access, the browser warns about the certificate. Verify its SHA-256 fingerprint using the value shown by the installer, or run:

    openssl x509 -in /etc/n-panel/tls/cert.pem -noout -fingerprint -sha256

If the server is hosted in a cloud provider, allow inbound TCP port 8765 in the provider security group. The installer configures ufw on the server.

### SSH key login

Choose an Ed25519 private key file (id_ed25519) on the login page. The server sends a one-time challenge; the browser signs it locally, and the server verifies the signature against the account's public keys. The private key is never uploaded or stored on the server.

- The installer imports Ed25519 keys from /root/.ssh/authorized_keys for the first account and disables password login.
- Encrypted private keys are not supported by the browser login flow. Create a dedicated key if needed and add its public key with sudo npanel addkey admin panel_key.pub.
- Password login can be toggled with sudo npanel password on|off or in panel settings. If access is lost, connect over SSH and run sudo npanel password on.
- Challenges expire after 60 seconds. Five failed attempts trigger an increasing lockout.

### Session lifetime

Sessions expire after 10 minutes of inactivity and 60 seconds after the browser tab is closed. User input and touch interactions count as activity; background graph updates do not. Settings are idle_minutes and leave_seconds.

### Local-only access

Install with --local-only to bind to 127.0.0.1 without HTTPS. Use an SSH tunnel:

    ssh -L 8765:127.0.0.1:8765 USER@SERVER

Then open http://127.0.0.1:8765. SSH key login is available only over HTTPS or localhost; local-only mode uses password login.

### Custom domain and certificate

You can place nginx in front of the panel and use a certbot-issued certificate. Proxy requests to 127.0.0.1:8765, forward the Host and X-Forwarded-For headers, set X-Forwarded-Proto to https and allow uploads up to the configured size.

Add the public panel domain to the **Allowed server names** setting in the panel. You can also restrict access by IP or protect the endpoint with nginx authentication.

## Features

| Window | Purpose |
|---|---|
| My Computer | System information, memory, disks, load, network and logged-in users |
| File Explorer | Browse and edit text files, upload, download, copy, move, manage permissions, create archives, search and use Trash |
| Task Manager | Processes, signals (terminate, force, pause) and graphs |
| Command Line | Run administrator commands with live output, history, stop control and presets |
| Services | Manage systemd services, autostart, status and logs |
| Users and Groups | Create, password, lock and remove users; manage groups and SSH keys |
| Network and Security | Listening ports, connections, interfaces, ufw, ping and DNS |
| Event Viewer | journalctl and /var/log files, filters, error highlighting, panel audit log and login history |
| Task Scheduler | User cron jobs, system jobs and timers |
| Watch | n.watchdog sessions: live terminal view, typed commands, message to the user, end session, who is monitored |
| Programs and Updates | apt updates, installation and removal with live output; nginx sites with validation and rollback |
| n.suite Set | Installed programs and versions, update check, one-click install and update (runs as a separate service, so a panel restart does not interrupt it) |
| Control Panel | Theme, session, password, panel accounts, audit log, reboot and shutdown |

## Commands

| Command | Purpose |
|---|---|
| npanel serve [--host ADDRESS] [--port PORT] | Start the panel (normally managed by n-panel.service) |
| npanel passwd USER | Create an account or change its password |
| npanel users | List panel accounts |
| npanel remove USER | Remove an account |
| npanel addkey USER [FILE.pub] | Add an Ed25519 public key |
| npanel keys USER | List account keys |
| npanel delkey USER NUMBER | Remove a key |
| npanel password on|off | Enable or disable password login; disabling requires an SSH key |
| npanel cert [ADDRESS...] | Create a self-signed certificate and show its fingerprint |
| npanel info | Show address, settings and service status |
| npanel --version / --selftest | Version / installation self-test |

## Configuration and paths

| Path | Contents |
|---|---|
| /opt/n-panel | Application files |
| /etc/n-panel/config.json | Configuration |
| /etc/n-panel/tls/ | HTTPS certificate and key |
| /var/lib/n-panel/ | Accounts and file backups |
| /var/log/n-panel/audit.log | Audit log |

Important settings include host (default 127.0.0.1), port (8765), tls, allow_password, idle_minutes (10), leave_seconds (60), allowed_hosts, max_upload_mb (512), shell_timeout (600) and theme.

After changing host or port, restart the service:

    sudo systemctl restart n-panel

## Security

The panel runs with administrator (root) privileges. Every panel account therefore has full server access. Do not create accounts for untrusted users.

See the suite [security model](../docs/SECURITY.md). Panel safeguards include:

- Ed25519 challenge-response login or password login. Passwords are stored as PBKDF2-SHA256 hashes with a minimum length of 10 characters.
- Increasing lockout after repeated failed logins.
- HttpOnly and SameSite=Strict session cookies; mutating requests require a CSRF token and Origin validation.
- Requests with unknown Host values are rejected to mitigate DNS rebinding.
- Every action is written to /var/log/n-panel/audit.log with the user, address and action.
- Critical system directories cannot be deleted or renamed. Deleted files go to Trash first; file edits create backups.
- SSH is allowed before enabling the firewall. nginx configuration is validated and rolled back if invalid.
- The last administrator, users with running processes and the current account cannot be removed.

## Troubleshooting

| Symptom | Check |
|---|---|
| Page does not open | sudo npanel info, systemctl status n-panel, port 8765 in host and cloud firewalls |
| SSH key login unavailable | Use HTTPS or localhost; use an unencrypted Ed25519 key and verify it is installed with sudo npanel keys USER |
| Locked out with password login disabled | Connect over SSH and run sudo npanel password on |
| Unknown server name | Add the hostname to Allowed server names (allowed_hosts) |
| Verify installation | npanel --selftest |

The command-line window does not support interactive terminal programs such as nano, top or less. Use File Explorer for editing; use top -bn1 for a non-interactive process snapshot.

Run tests with python3 -m unittest discover -s tests.

Architecture: [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md). Suite overview: [../README.md](../README.md).
