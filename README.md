<p align="center"><img src="banner.svg" alt="n.suite project banner" width="100%"></p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-8686fe?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Platform-Ubuntu-ae86fe?style=flat-square&logo=ubuntu&logoColor=white" alt="Ubuntu">
  <img src="https://img.shields.io/badge/Dependencies-Standard%20Library-86aefe?style=flat-square" alt="Standard library">
</p>

# n.suite

A self-hosted toolkit for a single VPS: terminal and web control panels, nginx manager, file manager, mail client and Telegram bots.

```bash
curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash
```

The command starts the setup wizard. Details: [Quick installation](#quick-installation).

Python 3.10+ | standard library only | Ubuntu 22.04 / 24.04 | License: PolyForm Noncommercial 1.0.0

[Русский](README.ru.md)

![n.suite component architecture](assets/component-map.svg)

## Contents

- [Overview](#overview)
- [Components](#components)
- [Requirements](#requirements)
- [Quick installation](#quick-installation)
- [Managing the suite](#managing-the-suite)
- [Architecture in brief](#architecture-in-brief)
- [Documentation](#documentation)
- [License](#license)

## Overview

n.suite is a set of programs for administering one small server. Each program works on its own; together they share one
interface library, one configuration layer and one installer. There are no external Python packages: only the standard
library is used.

## Components

| Program | What it does | Version | Build |
|---|---|---|---|
| [n.proxy](n.proxy/README.md) | Shared HTTP/HTTPS proxy library for network modules | 1.0 | 10 |
| [n.ui](n.ui/README.md) | Shared library: terminal UI, suite manifest, shared config | 1.0 | 18 |
| [n.core](n.core/README.md) (`nsuite`) | Suite manager: install, update, remove, status, dependency check, `nhelp` | 1.0 | 17 |
| [n.exp](n.exp/README.md) (`nexp`) | Terminal file manager: browse, copy, move, trash, archives, permissions; touch-friendly | 1.0 | 10 |
| [n.panel](n.panel/README.md) (`npanel`) | Web control panel for the server: files, services, processes, users, network, logs | 1.0 | 16 |
| [n.watchdog](n.watchdog/README.md) (`nwatch`) | Records SSH terminal sessions of chosen users and shows them live: who is connected, what they type and what the terminal prints | 1.0 | 1 |
| [n.stk](n.stk/README.md) (VPS STK 2) | Server control panel: nginx, services, ports, backups, firewall, users and SSH, diagnostics | 1.0 | 25 |
| [n.mail](n.mail/README.md) | Mail client (terminal and web) on top of Postfix and Dovecot | 1.0 | 12 |
| [n.bots](n.bots/README.md) | Telegram bots: Sentinel (server watcher), n.music, Notes, website uploader | 1.0 | 15 |

In the command line and in version checks a program is written as `1.0 (Build 25)`; internally the version is stored as `1.0+25`.

## Requirements

- Ubuntu 22.04 or 24.04
- Python 3.10 or newer (preinstalled)
- `sudo`
- Optional extras are named in the documentation of the program that uses them (`certbot`, `ufw`, `ffmpeg` and
  `yt-dlp`, Pillow).

## Quick installation

Without cloning the repository. Only the selected programs are downloaded (git sparse-checkout):

```bash
curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash -s -- mail bots
```

Without arguments the command starts the setup wizard for a new server. The wizard selects programs and their options
and applies basic server settings (ufw, fail2ban, security updates, swap, hostname, timezone). Answers can be saved to
a profile and replayed on another server:

```bash
curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash
sudo nsuite setup --config /root/nsuite-setup.json --dry-run   # print the plan only
sudo nsuite setup --config /root/nsuite-setup.json -y          # apply without questions
```

From a clone of the repository:

```bash
git clone https://github.com/northlinng/n.suite && cd n.suite
sudo ./install.sh                 # interactive selection
sudo ./install.sh mail bots       # selected programs only
sudo ./install.sh --all           # everything
```

Dependencies between programs (n.ui, n.proxy) are resolved automatically. The installer stops at the first error, and the
installer of each program rolls back to the previous release if its self-test fails. Running an installer again is an
update; configuration is kept. Details and all options: [docs/INSTALL.en.md](docs/INSTALL.en.md).

## Managing the suite

After installation the `nsuite` command is available.

| Command | Action |
|---|---|
| `nsuite` | interactive selection |
| `nsuite setup` | new-server setup wizard |
| `nsuite config` | shared settings: domain, administrator, notifications |
| `nsuite status` / `nsuite list` | installed versions / contents of the suite |
| `nsuite install mail bots` / `--all` | install selected programs / everything |
| `nsuite update [programs]` | update installed programs to the latest release (`--main`: from the current `main` branch) |
| `nsuite remove mail [--purge]` | remove a program (`--purge` also removes its configuration) |
| `nsuite doctor [--fix] [-y]` | check program dependencies; `--fix` installs missing packages through apt-get |
| `nhelp [program]` | short reference of all commands of the suite |

Options for `install` and `update`: `-o mail:no-service` (terminal client only, no web service), `-y` (no questions),
`--dry-run` (print the plan only).

An update replaces a program only when the version in the source is newer than the installed one. After an n.bots update,
running bots are restarted automatically; stopped bots are left alone. Programs installed manually before `nsuite` existed
are detected through `/opt/<program>/current`.

## Works with TuffOS

[TuffOS](https://github.com/northlinng/tuffos) is a separate project, a desktop in the terminal. Neither needs the other, but they fit together:

- Its Store (tab **n.suite**, Ubuntu) installs, updates and removes programs through the ordinary `nsuite install|update|remove ID`, so nothing special is required here.
- `stk`, `nexp`, `nmail` and `nbots` appear in its app list; its terminal windows pass mouse clicks and truecolor to our interfaces.
- If `tuffos` is installed, `nsuite status` mentions it.
- On wide screens mouse clicks in our interfaces are enabled when the `TUFFOS` environment variable is set (TuffOS terminal windows set it); `NUI_MOUSE=1` does the same anywhere, `NUI_MOUSE=0` turns the mouse off.

## Architecture in brief

- **Shared libraries.** n.ui and n.proxy are copied by the installers into each release of every program, so each program
  is self-contained.
- **Manifest.** `n.ui/nui/suite.json` describes the programs; versions are read from the packages themselves.
- **Shared configuration.** `/etc/n-suite/config.json` holds non-secret values (`domain`, `admin`, `notify`). A program's own
  configuration always takes precedence. Proxy secrets are stored separately in `/etc/n-suite/proxy.json`
  (mode `640`, owner `root:nbots`).
- **Registry of installed programs.** `/etc/n-suite/installed.json`.
- **Event bus.** Programs publish events (installer results, STK diagnostics); the Sentinel bot delivers them to
  Telegram unless notifications are switched off with `nsuite config`.
- **Interface variables.** `NUI_MODE`, `NUI_ASCII`, `NUI_TRUECOLOR`, `NUI_MOUSE` (the legacy `STK_*` names are still accepted).

A fuller description is in [docs/ARCHITECTURE.en.md](docs/ARCHITECTURE.en.md).

## Documentation

| Document | Contents |
|---|---|
| [docs/INSTALL.en.md](docs/INSTALL.en.md) | Installation, options, updates, removal |
| [docs/ARCHITECTURE.en.md](docs/ARCHITECTURE.en.md) | Structure of the suite and interaction of programs |
| [docs/SECURITY.en.md](docs/SECURITY.en.md) | Security model of the suite |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development, tests, commit and version conventions |
| [ROADMAP.md](ROADMAP.md) | Development plan |
| [CHANGELOG.en.md](CHANGELOG.en.md) | Change history |

Each program has its own README and changelog in its directory (see the table of components).

## License

PolyForm Noncommercial License 1.0.0. See [LICENSE.md](LICENSE.md).
