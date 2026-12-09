# n.mail Changelog

## 1.0 (Build 12) — Initial public release

- Added the two-pane nmail terminal client and web interface on top of Dovecot and Postfix.
- Added first-run configuration through nmail setup.
- Added Inbox, Sent, Spam and Trash folders, replies, attachments, message flags and spam handling.
- Added nmail list and nmail send commands for scripts and cron.
- Added Dovecot-backed web authentication, an allowlist, signed sessions, login throttling and CSRF protection.
- Added sanitized HTML rendering with sandboxing and remote images disabled by default.
- Added the isolated n-mail systemd service and nginx HTTPS configuration examples.
- Added nsuite installation and rollback after failed self-tests.
