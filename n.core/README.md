# n.core (nsuite) 1.0 (Build 20)

English release notes: [CHANGELOG.en.md](CHANGELOG.en.md).

The n.suite manager: installs, updates, removes and checks applications; configures new servers; manages shared settings and provides the nhelp reference. Uses only the Python 3.10+ standard library.

Suite overview: [../README.md](../README.md). Installation: [../docs/INSTALL.md](../docs/INSTALL.md). Architecture: [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).

## Commands

| Command | Purpose |
|---|---|
| nsuite | Interactive program selection |
| nsuite setup | New-server setup wizard |
| nsuite setup --config FILE | Replays a saved setup; use -y to skip prompts or --dry-run to show the plan only |
| nsuite config | Shared settings menu or value list |
| nsuite config get KEY | Reads a value |
| nsuite config set KEY VALUE | Writes a value (requires root) |
| nsuite config unset KEY | Removes a value (requires root) |
| nsuite status | Installed programs, versions and service state |
| nsuite list | Suite components and dependencies |
| nsuite install PROGRAMS | Installs selected programs and resolves dependencies |
| nsuite install --all | Installs every program |
| nsuite update [PROGRAMS] | Updates installed programs to the latest release |
| nsuite update --main | Updates from the current main branch |
| nsuite doctor [--fix] [-y] | Checks dependencies; --fix installs missing packages through apt-get |
| nsuite remove PROGRAM [--purge] | Removes a program; --purge also removes its configuration |
| nsuite --version | Manager and n.ui versions |
| nhelp [PROGRAM] | Short command reference |

Common install and update options: -o PROGRAM:OPTION (for example, -o mail:no-service), -y to skip confirmation and --dry-run to print the plan only.

Installation, removal and doctor --fix require root privileges.

## Versions

The displayed version format is 1.0 (Build 20); internal comparisons and the registry use 1.0+20.

The version is defined in nsuite/__init__.py using __version__ and __build__. New-format entries are considered newer than legacy x.y.z entries. nsuite update does not downgrade installed applications.

## Setup wizard (nsuite setup)

The wizard asks which applications and options to install, collects server settings and displays a plan before applying changes.

| Preset | Components |
|---|---|
| Minimal | n.stk, n.exp |
| Web server | n.stk, n.exp, n.panel |
| Everything | n.stk, n.exp, n.mail, n.bots, n.panel, n.watchdog |

Optional server settings include ufw, fail2ban, unattended security updates, ports 80 and 443, hostname, timezone, domain, administrator and a 1–16 GB swap file. Answers are validated before application.

Answers can be saved as a JSON profile. The suggested default path is /root/nsuite-setup.json. Reapply it with nsuite setup --config FILE. Unknown profile fields are rejected. Profiles do not contain passwords or tokens.

## Shared configuration (nsuite config)

Values are stored in /etc/n-suite/config.json and are available to all suite applications.

| Key | Purpose |
|---|---|
| domain | Main server domain |
| admin | Administrator's Linux username |
| notify | on or off; controls suite event delivery through Sentinel |

Values are validated when written. An empty value removes the key.

## Sources and updates

Source selection follows this order:

1. The local repository clone from which the manager was launched, or the directory set by NSUITE_REPO.
2. Otherwise, a sparse checkout is fetched from NSUITE_URL (default: https://github.com/northlinng/n.suite). The source cache is stored in /var/cache/n-suite/src and expanded as needed.

nsuite update detects the latest GitHub release and uses its tag. If no releases exist, or the release predates an installed program, it uses main. A GitHub connection error does not silently fall back to main; run nsuite update --main explicitly if needed.

Only applications whose source version is newer than the installed version are updated.

## Registry and installation state

- /etc/n-suite/installed.json stores installed applications, versions and installation timestamps.
- Actual state is detected through /opt/<program>/current, so manually installed programs are also listed by nsuite status.
- Each application is installed in /opt/<program>/releases/<version>, with current pointing to the active release.

## Events

The manager publishes installation, update and error events to the shared n.ui queue. Sentinel (n.bots) delivers them to Telegram. When notify=off, events are not created. See [../n.ui/README.md](../n.ui/README.md).

## Environment variables

| Variable | Purpose |
|---|---|
| NSUITE_URL | Source repository URL |
| NSUITE_REPO | Local repository clone |
| NSUITE_ROOT | Filesystem root prefix, primarily for tests |

## Tests

Run from the n.core directory:

    python3 -B -m unittest discover -s tests
