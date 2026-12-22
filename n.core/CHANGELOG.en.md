# n.core Changelog

## 1.0 (Build 20) — Initial public release

- The installer no longer deletes the freshly installed release when releases with the old numbering (1.x.y) are present.
- Added nsuite install, update, remove, status and list commands.
- Added interactive program selection, automatic dependency resolution and sparse downloads.
- Added the nsuite setup wizard with presets, server options, JSON profiles and profile reapplication.
- Added shared configuration for domain, administrator and notifications.
- Added dependency checks and repair through nsuite doctor --fix.
- Added updates from the latest GitHub release and explicit updates from main.
- Added 1.0 (Build N) versioning with compatibility for legacy x.y.z records.
- Added the installed-program registry and actual installation detection through /opt/<program>/current.
- Added suite events and the manifest-driven nhelp reference.
