# n.bots Changelog

## 1.0 (Build 16) — Initial public release

- The installer no longer deletes the freshly installed release when releases with the old numbering (1.x.y) are present.
- Added the nbots manager for tokens, settings, service control, logs, connection tests and custom bots.
- Added Sentinel server monitoring, health summaries, alerts, quiet hours, morning reports and administrator-approved service restarts through polkit.
- Added delivery of suite-wide events, including STK backup and installer events.
- Added Notes for text, files, photos, voice messages, tags, search and recurring reminders.
- Added n.music for album artwork, lyric links, short previews and YouTube audio search and delivery.
- Added the Website bot for publishing artwork, photos and music to a GitHub-hosted static site in a single commit.
- Added the shared HTTP proxy with HTTPS CONNECT support.
- Added systemd service isolation and restricted token file permissions.
- Added installer self-tests, rollback and automatic restart of running bots after updates.
