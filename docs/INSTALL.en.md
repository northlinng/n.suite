# Installation and updates

This guide covers installing n.suite on a server, initial configuration, updates and removal.

## Requirements

- Ubuntu 22.04 or 24.04.
- Python 3.10 or newer (included with the operating system).
- `sudo` / root privileges.
- For installation without cloning: `git` and `ca-certificates`. When `get.sh` runs on an apt-based server, it installs these if needed.

No third-party Python packages are required. Optional system packages such as nginx, certbot, ufw and ffmpeg are listed in the suite manifest and checked by `nsuite doctor`.

## Method 1: Install without cloning (`get.sh`)

Only the selected components are downloaded. Source files are cached in `/var/cache/n-suite/src`; set `NSUITE_SRC` to change this path.

```bash
# Selected applications
curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash -s -- mail bots

# All applications
curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash -s -- --all

# No arguments: launch the server setup wizard (requires a terminal)
curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash
```

The script:

1. Installs `git`, `ca-certificates` and `python3` if required.
2. Fetches the repository with `--depth 1 --filter=blob:none --sparse`, initially including `n.ui` and `n.core`.
3. Resolves the selected applications and downloads only their required directories.
4. Installs the `nsuite` manager.
5. Runs `nsuite install <applications>`, or `nsuite setup` when no application arguments were supplied.

Set `NSUITE_URL` to override the source repository.

## Method 2: Install from a clone

```bash
git clone https://github.com/northlinng/n.suite
cd n.suite
sudo ./install.sh                # interactive application selection
sudo ./install.sh mail bots      # selected applications
sudo ./install.sh --all          # all applications
./install.sh status              # installed applications and versions
./install.sh list                # suite components
```

Dependencies are resolved automatically. For example, installing `bots` also installs `n.ui` and `n.proxy`.

## New server setup wizard (`nsuite setup`)

The wizard selects applications and basic server settings, displays a plan and then applies it.

| Preset | Applications |
|---|---|
| Minimal (`min`) | stk, exp |
| Web server (`web`) | stk, exp, panel |
| Everything (`all`) | stk, exp, mail, bots, panel, watchdog |

Configurable server settings include ufw (the SSH port is opened first), fail2ban, unattended security updates, ports 80 and 443, hostname, timezone, domain, administrator name and a 1–16 GB swap file. The domain and administrator name are stored in `/etc/n-suite/config.json`.

Answers can be saved as a JSON profile and applied to another server:

```bash
sudo nsuite setup --config profile.json      # apply a profile
sudo nsuite setup -y --config profile.json   # apply without confirmations
sudo nsuite setup --dry-run                  # display the plan only
```

Profiles are validated before application. Unknown fields, applications and options are rejected. If a step fails, the remaining commands in that step are not executed, including enabling ufw.

## Shared configuration (`nsuite config`)

```bash
nsuite config
nsuite config get domain
sudo nsuite config set domain example.com
sudo nsuite config unset domain
```

Available keys: `domain`, `admin` and `notify` (`on` or `off`, controlling suite events delivered by Sentinel).

## Installing individual applications

```bash
sudo nsuite install stk exp
sudo nsuite install panel -o local-only
sudo nsuite install mail -o no-service
sudo nsuite install --all --dry-run
```

Use `-y` to skip dependency-installation prompts. Options are defined in the manifest: `n.mail` supports `no-service`; `n.panel` supports `no-service` and `local-only`.

## File locations

| Path | Purpose |
|---|---|
| `/opt/<name>/releases/<version>` | Installed application release (machine version, e.g. `1.0+25`) |
| `/opt/<name>/current` | Symlink to the active release |
| `/usr/local/bin/<command>` | Application launchers |
| `/etc/n-suite/config.json` | Shared suite configuration |
| `/etc/n-suite/installed.json` | Installed application registry |
| `/var/cache/n-suite/src` | Source cache used for installation and updates |
| `/var/lib/n-suite/events` | Event queue for Sentinel |

Application directories include `/opt/n-core`, `/opt/n-vps-stk`, `/opt/n-exp`, `/opt/n-mail`, `/opt/n-suite` (n.bots) `/opt/n-panel` and `/opt/n-watchdog`. If a command with the same name already exists and is not owned by the suite, the installer exits without changing it.

Installation state is detected from `/opt/<name>/current`, not only from the registry. Applications installed before the unified installer are therefore detected as well.

## Updating

```bash
sudo nsuite update              # all installed applications, latest GitHub release
sudo nsuite update mail         # selected applications
sudo nsuite update --main       # current main branch (before a release)
sudo nsuite update --dry-run    # display the plan
```

- By default, the latest GitHub release tag is used. If no releases exist, the `main` branch is used. If GitHub cannot be reached, the command fails instead of silently substituting `main`.
- Only applications whose source version is newer than the installed version are updated. Downgrades are not performed.
- Each version is installed into its own `releases/<version>` directory and the `current` symlink is switched atomically. If the self-test fails, the previous release is restored.

## Dependency checks

```bash
nsuite doctor
sudo nsuite doctor --fix -y
```

The `--fix` option installs missing system packages through apt-get.

## Removal

```bash
sudo nsuite remove mail
sudo nsuite remove mail --purge
```

The suite manager itself is removed with `n.core/uninstall.sh`. It removes `/opt/n-core` and the `nsuite` and `nhelp` commands, but does not remove other suite applications. The `--purge` option also removes `/etc/n-suite` and `/var/cache/n-suite`.
