# Installation and Updates

This guide covers installing n.suite on a server, initial setup, updates and removal.

## Requirements

- Ubuntu 22.04 or 24.04.
- Python 3.10 or newer (included with the system).
- sudo privileges (root).
- For installation without cloning: git and ca-certificates. When get.sh runs on an apt-get-based server, missing packages are installed automatically.

No external Python packages are required. Optional system packages (nginx, certbot, ufw, ffmpeg and others) are listed in the suite manifest and checked by nsuite doctor.

## Method 1: Install without cloning (get.sh)

Only the selected components are downloaded. Source files are cached in /var/cache/n-suite/src; set NSUITE_SRC to change this path.

    # Selected programs
    curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash -s -- mail bots

    # All programs
    curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash -s -- --all

    # No arguments: launch the server setup wizard (requires a terminal)
    curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash

The script:

1. Installs git, ca-certificates and python3 if required.
2. Fetches the repository with --depth 1 --filter=blob:none --sparse and adds n.ui and n.core.
3. Resolves the directories required by the selected programs and downloads only those directories.
4. Installs the nsuite manager.
5. Runs nsuite install PROGRAMS or, when no arguments were supplied, nsuite setup.

Override the repository URL with NSUITE_URL.

## Method 2: Install from a clone

    git clone https://github.com/northlinng/n.suite
    cd n.suite
    sudo ./install.sh                # Interactive program selection
    sudo ./install.sh mail bots      # Selected programs
    sudo ./install.sh --all          # All programs
    ./install.sh status              # Installed programs and versions
    ./install.sh list                # Available suite components

Component dependencies are resolved automatically. For example, installing bots also installs n.ui and n.proxy.

## New-server setup wizard (nsuite setup)

The wizard selects programs and basic server settings, displays a plan and then applies it.

| Preset | Components |
|---|---|
| Minimal (min) | stk, exp |
| Web server (web) | stk, exp, panel |
| Everything (all) | stk, exp, mail, bots, panel, watchdog |

Server settings include ufw (the SSH port is opened first), fail2ban, unattended security updates, ports 80 and 443, hostname, timezone, domain, administrator name and a 1–16 GB swap file. The domain and administrator name are stored in /etc/n-suite/config.json.

Answers can be saved to a JSON profile and applied to another server:

    sudo nsuite setup --config profile.json
    sudo nsuite setup -y --config profile.json
    sudo nsuite setup --dry-run

Profiles are validated before application. Unknown fields, programs and options are rejected. If a step fails, the remaining commands in that step are not executed, including enabling ufw.

## Shared settings (nsuite config)

    nsuite config
    nsuite config get domain
    sudo nsuite config set domain example.com
    sudo nsuite config unset domain

Supported keys: domain, admin and notify (on or off; controls suite events delivered by Sentinel).

## Installing individual programs

    sudo nsuite install stk exp
    sudo nsuite install panel -o local-only
    sudo nsuite install mail -o no-service
    sudo nsuite install --all --dry-run

The -y option skips dependency-installation prompts. Program options are defined in the manifest: n.mail supports no-service; n.panel supports no-service and local-only.

## File locations

| Path | Purpose |
|---|---|
| /opt/<name>/releases/<version> | Installed program release (for example, 1.0+25) |
| /opt/<name>/current | Symlink to the active release |
| /usr/local/bin/<command> | Command launchers |
| /etc/n-suite/config.json | Shared suite configuration |
| /etc/n-suite/installed.json | Installed-program registry |
| /var/cache/n-suite/src | Source cache for installation and updates |
| /var/lib/n-suite/events | Event queue for Sentinel |

Application directories include /opt/n-core, /opt/n-vps-stk, /opt/n-exp, /opt/n-mail, /opt/n-suite (n.bots), /opt/n-panel and /opt/n-watchdog. If a command with the same name already exists and is not owned by the suite, the installer exits without making changes.

Installation state is determined from /opt/<name>/current, not only from the registry. Programs installed before the unified installer are therefore detected as well.

## Updating

    sudo nsuite update
    sudo nsuite update mail
    sudo nsuite update --main
    sudo nsuite update --dry-run

- By default, the latest GitHub release tag is used. If no releases exist yet, the main branch is used. If GitHub cannot be reached, the command fails instead of replacing a release with unverified main-branch contents.
- Only programs with a source version newer than the installed version are updated. Downgrades are not performed.
- Each version is installed into its own releases/<version> directory. The current symlink is switched atomically; if the self-test fails, the previous release is restored.

## Dependency checks

    nsuite doctor
    sudo nsuite doctor --fix -y

The --fix option installs missing system packages through apt-get.

## Removal

    sudo nsuite remove mail
    sudo nsuite remove mail --purge

The suite manager is removed with n.core/uninstall.sh. It removes /opt/n-core and the nsuite and nhelp commands, but does not remove other suite applications. The --purge option also removes /etc/n-suite and /var/cache/n-suite.
