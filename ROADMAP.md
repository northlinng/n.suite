# n.suite Roadmap

This document describes the current state and planned development areas. No delivery dates are promised. Items within each stage are listed in priority order.

Current version: public release 1.0. See CHANGELOG.en.md.

## Completed in version 1.0

- Shared n.ui interface library, embedded into each application during installation.
- Suite manifest, installed-program registry and shared configuration (nui.suite).
- nsuite manager: install, update, remove, status, dependency checks (doctor), shared settings (config), new-server setup wizard (setup) and nhelp reference.
- Installation without cloning the repository (get.sh); updates from the latest GitHub release or the main branch.
- Event queue: STK and the suite manager publish events; Sentinel (n.bots) delivers them to Telegram.
- Terminal UI that adapts to narrow windows, including mobile SSH clients.
- Applications: n.stk, n.exp, n.mail, n.bots and n.panel, plus the n.proxy library.
- Automated tests, CI checks for emoji-free documentation and release builds through GitHub Actions.

## Stage 1 — Near-term work

1. **One-command web setup.** nsuite install mail --domain DOMAIN creates an nginx site and obtains a certificate through STK.
2. **Shared n.ui web styling.** A common CSS layer for the n.mail and n.panel web interfaces.
3. **Suite backups.** An STK profile for /etc/n-suite, /etc/n-mail and /etc/n-bots.
4. **n.mail.** Search, drafts and an expanded folder set.
5. **n.bots.** Batch image uploads and expanded website-bot capabilities.

## Stage 2 — New capabilities

- **Scheduled backups.** A systemd timer managed by STK, SFTP copies to another server and restore verification.
- **Website monitoring.** Availability, response time and certificate expiry, with notifications through the event queue.
- **Server migration.** nsuite export and nsuite import for settings, websites and users, building on nsuite setup.
- **Application rollback.** nsuite rollback PROGRAM restores the previous release from /opt/<name>/releases.
- **Ready-to-use applications.** Install Nextcloud, WireGuard and databases with nginx and backup configuration.
- **Audit log.** A shared log of changes made through STK and n.panel.

## Stage 3 — Other operating systems

The current release targets Ubuntu 22.04 and 24.04. The interface uses Linux-specific APIs such as termios, pwd and grp; service, firewall and package management rely on systemd, ufw and apt.

### Windows Server

1. Introduce a platform abstraction for services, users, firewall, packages and paths. Move Linux to this abstraction first without changing behavior.
2. Replace termios input and terminal-size handling with Windows console, Windows Terminal and OpenSSH support.
3. Add a read-only mode for server state, disks, ports, services and event logs; adapt n.exp to work without Unix permissions.
4. Add management for Windows services, Windows Firewall, local users, NTFS permissions and IIS websites.
5. Provide install.ps1, winget dependencies and service support for bots and the web panel.

n.mail is not directly portable because it depends on Postfix and Dovecot. nginx-specific sections and Unix ACL handling also require separate implementations.

### Other Linux distributions

Evaluate Fedora and Arch after the platform layer is stable. Package-manager and firewall differences must be isolated rather than spread across application code.
