# Security

## Threat model

n.suite is designed for a single small server managed by trusted administrators.

- STK and nsuite run with root privileges. Do not grant sudo access to people you do not trust.
- Network-facing components (the web panel, n.mail web interface and bots) are designed to run behind nginx with HTTPS or to be accessed through an SSH tunnel.
- The security model addresses operator mistakes and common network attacks such as password guessing and request forgery. Compromise of root access or the server itself is outside its scope.

## File permissions

- Installed releases are owned by root:root and are not writable by group or other users.
- n.bots configuration directories use mode 750; token files use mode 640 and root:nbots ownership. The service runs as the nbots system user without a home directory or login shell (/usr/sbin/nologin).
- n.bots and n.proxy proxy settings use mode 640 and root:nbots ownership. n.music state uses mode 700; its cookies file uses mode 600.
- STK data (/var/lib/n-vps-stk) uses mode 700. n.panel configuration (/etc/n-panel) uses directory mode 750 and file mode 640.
- The event queue (/var/lib/n-suite/events) uses mode 2770.
- Configuration writes are atomic: data is written to a temporary file and then replaced.
- Tokens are not printed in logs or displayed in plaintext by the interface. Do not commit YouTube cookies to the repository.

## Bots

- Bots operate in private chats and restrict access by Telegram user ID.
- Sentinel is read-only except for restarting explicitly allowed services. Only root can change the allowlist with sudo nbots sentinel allow SERVICE.
- The polkit rule at /etc/polkit-1/rules.d/49-n-bots-sentinel.rules allows the nbots user to perform only the restart action for listed services.
- Restarting SSH, systemd-*, dbus, polkit, getty, user@ and Sentinel itself is prohibited regardless of the allowlist.
- The website uploader can write only a fixed set of data files and the uploads directory.

## n.panel web panel

- By default, the panel listens on 127.0.0.1. local-only mode keeps it accessible only from the server; use an SSH tunnel (see nsuite info).
- Passwords are stored as PBKDF2-SHA256 hashes with individual salts.
- Sessions use random cookie identifiers with HttpOnly and SameSite=Strict; Secure is enabled under HTTPS. Mutating requests require an X-CSRF-Token header and origin validation.
- Repeated failed login attempts from one address are rate-limited.

## n.mail web client

- The web interface listens on a local address behind nginx. Sessions are signed and cookies use HttpOnly and SameSite=Strict.
- The password is held only in process memory; users must sign in again after the service restarts.
- POST requests require an X-NMail header and a matching Origin to mitigate CSRF.
- Login is restricted by allowed_users and protected against password guessing. Incoming HTML is sanitized and remote images are disabled.

## STK safeguards

- nginx configuration changes are validated with nginx -t; the previous configuration is restored automatically if validation fails.
- Firewall changes cannot block the SSH port.
- SSH configuration is checked with sshd -t before applying changes. Key setup and password-login changes are handled by the wizard.
- System directories are protected against recursive permission changes. A snapshot is created before changes (the latest 20 are retained), and exact commands are previewed before execution.
- SSH is protected against accidental service stops. apt upgrade does not reboot the server.

## Operational recommendations

- Put n.panel and the n.mail web interface behind nginx with HTTPS, or use an SSH tunnel.
- Enable the firewall and fail2ban; the nsuite setup wizard can configure them.
- Use a separate account for the YouTube account accessed by n.music.
- Keep the suite updated with sudo nsuite update.

## Reporting vulnerabilities

Do not disclose vulnerability details in public issues. Use GitHub's private security advisory flow: open the repository Security tab, choose Advisories and select Report a vulnerability (https://github.com/northlinng/n.suite/security/advisories/new).

Include the affected program and version (1.0 (Build N)), reproduction steps and expected impact. Fixes are shipped in a subsequent release.
