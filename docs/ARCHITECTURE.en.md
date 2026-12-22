# Architecture

## Components

n.suite consists of eight Python packages that use only the Python standard library.

| Component | Package | Type | Purpose |
|---|---|---|---|
| n.ui | `nui` | Library | Terminal interface, suite manifest, registry, shared configuration and event queue |
| n.proxy | `nproxy` | Library | Shared HTTP/HTTPS proxy for network modules |
| n.core | `nsuite` | Application | Suite manager: installation, updates, removal, status, `nhelp`, `nsuite setup` and `nsuite config` |
| n.stk | `stk` | Application | Server control toolkit for nginx, services, ports, backups, firewall and users |
| n.exp | `nexp` | Application | Terminal file manager |
| n.watchdog | `nwatch` | Application | Recording and live viewing of users' SSH terminal sessions |
| n.mail | `nmail` | Application | Terminal and web mail client |
| n.bots | `nbots` | Application | Telegram bots: Sentinel, n.music, Notes and website uploads |
| n.panel | `npanel` | Application | Web-based server control panel |

Each application can run independently. Shared infrastructure is limited to the interface layer, manifest, registry and configuration.

## Repository layout

```text
n.ui/       Interface library (nui) and n.ui/nui/suite.json manifest
n.proxy/    Proxy library (nproxy)
n.core/     Suite manager (nsuite)
n.stk/      Server toolkit
n.exp/      Terminal file manager
n.mail/     Mail client
n.bots/     Telegram bots
n.panel/    Web control panel
n.watchdog/ Session recorder and viewer
tools/      run_tests.sh, noemoji.py, build_release.py
get.sh      Standalone installer entry point
install.sh Repository installer entry point
VERSION     Suite version
```

Each application directory contains its installer, package, tests, README and changelog.

## n.ui is embedded into each application

Every application installer copies `nui` into that application's release directory (`/opt/<name>/releases/<version>/nui`). Applications do not depend on a system-wide n.ui package, and updating one application does not affect the others. Installers stop with an error if n.ui is unavailable.

## Suite manifest

`n.ui/nui/suite.json` describes each component: name, type (`lib` or `app`), directory, package, installation prefix, commands, systemd services, component dependencies (`requires`), system dependencies (`deps`), installation options and commands exposed through `nhelp`. Versions are not stored in the manifest; each package's `__init__.py` is the single source of version information.

Installation order is resolved by `suite.resolve`, which expands component dependencies.

## Registry and shared configuration

- `/etc/n-suite/installed.json` stores each application's installed version and installation time.
- `/etc/n-suite/config.json` stores shared settings (`domain`, `admin`, `notify`).
- `NSUITE_ETC` can relocate the configuration directory; `NSUITE_ROOT` can override the filesystem root for tests.

The actual installation state is determined by `suite.detect`. It checks `/opt/<name>/current` and the version in the installed release source, rather than relying on the registry alone.

## Event queue

`nui.events` implements an event queue under `/var/lib/n-suite/events`, with `queue`, `log` and `state` subdirectories. Applications call `events.emit(source, text, level, key, every)`. Supported levels are `info`, `warn` and `crit`. The `key` and `every` parameters limit repeated events. When shared configuration sets `notify=off`, events are not written. The queue is limited to 500 events, and `emit` does not raise exceptions.

Only n.bots stores a Telegram token. Its Sentinel bot reads the queue and delivers events to the administrator. STK and the suite manager publish events about installations and changes.

## Version scheme

The suite starts its public version numbering at 1.0. Each application has a version and an independent build number:

```python
__version__ = "1.0"
__build__ = 25
__label__ = f"{__version__} (Build {__build__})"
```

- User-facing version: `1.0 (Build 25)`.
- Machine-readable version used in release directories, the registry and comparisons: `1.0+25`.
- Build numbers are derived from the previous application version by removing dots and integer-dividing by 10. For example, 2.5.2 becomes 252, then Build 25; 1.4.3 becomes 143, then Build 14.
- `suite.version_key` compares `1.0+N` entries by version and build and treats them as newer than legacy `x.y.z` entries.

| Application | Build | Previous version |
|---|---:|---|
| n.proxy | 10 | 1.0.1 |
| n.ui | 20 | 1.4.3 |
| n.core | 19 | 1.4.0 |
| n.exp | 10 | 1.0.0 |
| n.watchdog | 4 | new application |
| n.panel | 17 | 1.3.3 |
| n.stk | 25 | 2.5.2 |
| n.mail | 12 | 1.2.0 |
| n.bots | 15 | 1.5.1 |

## Releases and installation rollback

An application installer creates `/opt/<name>/releases/<version>`, then atomically switches the `current` symlink. If the new release fails its self-test, the symlink is restored to the previous release. Previous releases remain on disk.
