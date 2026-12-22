# n.suite Changelog

Version format: VERSION (Build N). Public suite numbering starts at 1.0. Each application's build number is derived from its previous version by removing dots and integer-dividing by 10. Development history from before the numbering reset is preserved in the prototype branch.

## 1.0 — Initial public release

| Component | Version | Build | Previous version |
|---|---:|---:|---:|
| n.proxy | 1.0 | 10 | 1.0.1 |
| n.ui | 1.0 | 20 | 1.4.3 |
| n.core | 1.0 | 20 | 1.4.0 |
| n.exp | 1.0 | 11 | 1.0.0 |
| n.panel | 1.0 | 18 | 1.3.3 |
| n.stk | 1.0 | 25 | 2.5.2 |
| n.mail | 1.0 | 12 | 1.2.0 |
| n.bots | 1.0 | 16 | 1.5.1 |
| n.watchdog | 1.0 | 5 | new application |

### Suite

- Added the unified nsuite manager for installation, updates, removal, status, dependency checks and the nhelp reference.
- Added the nsuite setup wizard with component presets, JSON profiles and --dry-run support.
- Added shared configuration for the domain, administrator and notifications.
- Added installation without cloning through get.sh.
- Added shared interface configuration, component manifest, installed-program registry and event queue.
- Added automated tests and GitHub Actions release workflows.

See the individual component README and CHANGELOG files for component-level details.
