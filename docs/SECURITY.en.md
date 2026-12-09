# Security

## Threat model

n.suite is designed for one small server administered by trusted operators.

- STK and `nsuite` run with root privileges. Do not grant `sudo` access to people you do not trust.
- Network-facing components (the web control panel, the n.mail web interface and bots) are intended to run behind nginx with HTTPS or to be accessed through an SSH tunnel.
- The security model addresses operator mistakes and common network attacks such as password guessing and request forgery. Compromise of root access or the server itself is outside its scope.

## File permissions

- Installed releases are owned by `root:root`; group and other users have no write access.
- n.bots configuration directories use mode `750`; token files use `640` and are owned by `root:nbots`. The service runs as the `nbots` system user without a home directory or login shell (`/usr/sbin/nologin`).
- n.bots and n.proxy proxy settings use `640 root:nbots`. The n.music state directory uses mode `700`, and its cookies file uses mode `600`.
- STK data (`/var/lib/n-vps-stk`) uses mode `700`. n.panel configuration (`/etc/n-panel`) uses directory mode `750` and file mode `640`.
- The event queue (`/var/lib/n-suite/events`) uses mode `2770`.
- Configuration writes are atomic: data is written to a temporary file and then replaced.
- Tokens are masked in logs and interfaces. Do not add a YouTube cookies file to the repository.

## Bots

- Bots operate only in private chats. Access is restricted to an allowlist of Telegram IDs.
- Sentinel only reads server state, except for restarting services explicitly allowlisted by root with `sudo nbots sentinel allow <service>`.
- The polkit rule at `/etc/polkit-1/rules.d/49-n-bots-sentinel.rules` allows the `nbots` user to perform only the `restart` action for listed services.
- SSH, `systemd-*`, `dbus`, `polkit`, `getty`, `user@` and Sentinel itself cannot be restarted through this mechanism, regardless of the allowlist.
- The website uploader bot can write only to a fixed set of data files and the uploads directory.

## n.panel web control panel

- By default, n.panel listens on `127.0.0.1`. The `local-only` mode restricts access to the server itself; use an SSH tunnel and `npanel info`.
- Passwords are stored with PBKDF2-SHA256 and an individual salt.
- Sessions use random cookie identifiers with `HttpOnly` and `SameSite=Strict` attributes (plus `Secure` under HTTPS). Mutating requests require an `X-CSRF-Token` header and an Origin check.
- Repeated failed login attempts from one address are rate-limited.

## n.mail web client

- The web interface listens on a local address behind nginx. Sessions are signed, and cookies use `HttpOnly` and `SameSite=Strict`.
- The password is kept only in process memory; signing in again is required after the service restarts.
- All POST requests require an `X-NMail` header and a matching Origin to protect against CSRF.
- Sign-in is restricted by `allowed_users` and protected against password guessing. Incoming HTML is sanitized, and remote images are disabled.

## STK safeguards

- nginx configuration changes are checked with `nginx -t`; the previous configuration is restored automatically if validation fails.
- Firewall changes cannot block the SSH port, preventing accidental loss of access.
- SSH configuration is validated with `sshd -t` before applying changes. Key setup and password-login changes are handled by a guided workflow.
- System directories are protected against recursive permission changes. A snapshot is created before changes (the latest 20 are retained), and the exact commands are previewed before execution.
- SSH is protected against accidental service stops. `apt upgrade` does not reboot the server.

## Operational recommendations

- Put the web control panel and n.mail web interface behind nginx with HTTPS, or use an SSH tunnel.
- Enable the firewall and fail2ban; the `nsuite setup` wizard can configure them.
- Use a separate YouTube account for n.music.
- Keep the suite updated with `sudo nsuite update`.

## Reporting vulnerabilities

Do not disclose vulnerability details in public issues. Use GitHub's private security advisory flow: open the repository's **Security** tab, select **Advisories**, then choose **Report a vulnerability**: https://github.com/northlinng/n.suite/security/advisories/new.

Include the affected application and version (in `1.0 (Build N)` format), reproduction steps and expected impact. Fixes are included in a subsequent release.
