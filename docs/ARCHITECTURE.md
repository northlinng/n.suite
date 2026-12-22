# Architecture

## Components

n.suite consists of eight Python packages that use the standard library only.

| Component | Package | Type | Purpose |
|---|---|---|---|
| n.ui | nui | Library | Terminal UI, suite manifest, registry, shared configuration and event queue |
| n.proxy | nproxy | Library | Shared HTTP/HTTPS proxy for network modules |
| n.core | nsuite | Application | Suite manager: install, update, remove, status, nhelp, nsuite setup and nsuite config |
| n.stk | stk | Application | Server control: nginx, services, ports, backups, firewall and users |
| n.exp | nexp | Application | Terminal file manager |
| n.watchdog | nwatch | Application | Запись и просмотр терминальных сеансов SSH |
| n.mail | nmail | Application | Terminal and web mail client |
| n.bots | nbots | Application | Telegram bots: Sentinel, n.music, Notes and website uploader |
| n.panel | npanel | Application | Web-based server control panel |

Each application works independently. The shared layer consists of the interface library, manifest, registry and configuration.

## Repository layout

    n.ui/       Interface library (nui) and n.ui/nui/suite.json manifest
    n.proxy/    Proxy library (nproxy)
    n.core/     Suite manager (nsuite)
    n.stk/      n.exp/      n.mail/      n.bots/      n.panel/      n.watchdog/
    tools/      Test runner and release helpers
    get.sh      install.sh  Installation entry points
    VERSION     Suite version

Each application directory contains install.sh, its package, tests/, README.md and CHANGELOG.md.

## n.ui is embedded in every application

Each application installer copies nui into its release directory at /opt/<name>/releases/<version>/nui. Applications do not depend on a system-wide n.ui installation, and updating one application does not affect the others. Installers stop with an error if n.ui is missing.

## Suite manifest

n.ui/nui/suite.json describes each component: name, type (lib or app), directory, package, installation root, commands, systemd services, component dependencies (requires), system dependencies (deps), installation options and nhelp reference entries.

Versions are not stored in the manifest. The package __init__.py is the single source of version information.

Installation order is resolved by suite.resolve, which expands component dependencies.

## Registry and shared configuration

- /etc/n-suite/installed.json — installed-program registry, including version and installation time.
- /etc/n-suite/config.json — shared non-secret settings (domain, admin and notify).
- NSUITE_ETC changes the n-suite configuration directory; NSUITE_ROOT changes the filesystem root and is used by tests.

The suite.detect function determines actual installation state by checking /opt/<name>/current and the installed release source, not only the registry.

## Event queue

nui.events implements an event queue under /var/lib/n-suite/events, with queue, log and state subdirectories.

Programs publish events through events.emit(source, message, level, key, every). Supported levels are info, warn and crit. The key and every parameters limit repeated notifications. When notify=off is set in the shared configuration, events are not written. The queue is limited to 500 events, and emit does not raise exceptions.

Only n.bots stores the Telegram bot token. Sentinel reads the queue and delivers events to the administrator. STK and the suite manager publish installation and change events.

## Version scheme

The suite starts public version numbering at 1.0. Each application has a version and a separate build number:

    __version__ = "1.0"
    __build__ = 25
    __label__ = f"{__version__} (Build {__build__})"

- User-facing version: 1.0 (Build 25).
- Machine-readable version (release directories, registry and comparisons): 1.0+25.
- The build number is derived from the previous application version by removing dots and integer-dividing by 10. For example, 2.5.2 becomes 252, then Build 25; 1.4.3 becomes 143, then Build 14.
- suite.version_key compares 1.0+N values by (version, build) and treats them as newer than legacy x.y.z values.

| Application | Build | Previous version |
|---|---:|---|
| n.proxy | 10 | 1.0.1 |
| n.ui | 19 | 1.4.3 |
| n.core | 18 | 1.4.0 |
| n.exp | 10 | 1.0.0 |
| n.watchdog | 2 | новая программа |
| n.panel | 17 | 1.3.3 |
| n.stk | 25 | 2.5.2 |
| n.mail | 12 | 1.2.0 |
| n.bots | 15 | 1.5.1 |

## Releases and installation rollback

An application installer creates /opt/<name>/releases/<version>, then atomically switches the current symlink. If the new release fails its self-test, the symlink is restored to the previous release. Previous releases remain on disk.
