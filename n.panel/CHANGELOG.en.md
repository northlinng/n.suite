# n.panel Changelog

## 1.0 (Build 18) — Initial public release

- The installer no longer deletes the freshly installed release when releases with the old numbering (1.x.y) are present.
- Added a browser-based server desktop with n.ui, Windows XP and Windows 98/ME-inspired themes, and mobile layouts.
- Added windows for system information, files, processes, command execution, services, users, network, logs, scheduling, packages, settings and n.watchdog session watching (live terminal view, commands, messages, ending sessions).
- Added Ed25519 challenge-response login and password login, HTTPS certificates and session controls.
- Added login throttling, CSRF protection, host validation and an audit log.
- Added safeguards including Trash, file backups, nginx rollback and SSH protection when enabling the firewall.
- Added the npanel CLI for account, key, password and certificate management.
- Added nsuite installation and rollback after failed self-tests.
