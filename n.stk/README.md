# n.stk — VPS STK 2 1.0 (Build 25)

English release notes: [CHANGELOG.en.md](CHANGELOG.en.md).

A terminal-based server control panel for Ubuntu. n.stk (Simple ToolKit) is part of [n.suite](../README.md). It combines server monitoring, nginx site management, services, ports, users, SSH access, directory permissions, firewall management and backups in one interface.

Risky operations include previews, confirmation steps and rollback.

n.stk can be installed alongside VPS STK 1 without modifying the older program's files or commands.

## Requirements

- Ubuntu 22.04 or 24.04, Python 3.10+ and sudo.
- No external Python packages are required.
- Optional tools enable specific sections: nginx (websites), certbot (HTTPS), ufw (firewall), acl (per-user permissions), git (GitHub-hosted sites) and Docker.
- Run sudo nsuite doctor --fix to detect and install missing dependencies.

## Installation

Recommended:

    sudo nsuite install stk

The installer validates Python and source syntax, installs the release under /opt/n-vps-stk/releases/<version>, updates the current symlink, creates stk and dummy-nginx launchers, creates /etc/n-vps-stk/config.json if needed and runs a self-test.

If the self-test fails, the previous release remains active. Running the installer again performs an update and preserves configuration.

Remove with sudo bash uninstall.sh. Add --purge to remove the program's configuration and launchers. nginx sites, backups and VPS STK 1 are not removed.

See [docs/INSTALL.md](../docs/INSTALL.md).

## Launch

    stk
    dummy-nginx

Keyboard shortcuts work with both English and Russian keyboard layouts.

## Features

| Section | Purpose |
|---|---|
| What's happening? (W, stk whatsup) | Explains load, memory, disks, inodes, stopped services, OOM events and nginx errors, with recommendations |
| Status dashboard (1) | Live CPU, memory, disks, network and service metrics |
| Websites / dummy-nginx (2) | Create and manage nginx sites, reload configuration, inspect logs, configure HTTPS and roll back changes |
| Services (3) | Start, stop, restart, enable at boot, inspect status and logs; SSH stop protection |
| Ports (4) | Listening ports, internet exposure and nginx port mapping |
| Disks and projects (5) | Disk usage and largest directories |
| Logs (6) | Service, nginx and system logs with follow mode |
| Docker (7) | Containers, logs and Compose projects |
| Backups (8) | Profiles, SHA-256 checksums, archive validation, extraction to a separate directory and cleanup |
| Updates (9) | apt upgrade with confirmation and custom application update scripts; no automatic reboot |
| Directory permissions (P) | Browse directories, manage owner/group/other permissions and ACL access, verify effective access and roll back recent changes |
| Users and groups (U) | Create, lock and remove users; manage groups while protecting the last administrator |
| SSH access (K) | Manage keys, repair .ssh permissions and disable password login with lockout protection and rollback |
| Firewall (F) | Manage ufw rules and common web/SSH ports with SSH lockout protection |
| Custom scripts (S) | Create, edit and run personal shell scripts |
| Diagnostics (D) | Full server checks |
| n.suite (N) | Installed suite applications, versions and service state |
| VPS STK 1 (L) | Launch the legacy menu when installed |
| Display mode (M) | Automatic, mobile or desktop layout |

### Mobile layout

The interface detects narrow terminal windows (under 80 columns) and switches lists to touch-friendly cards. Menu items and bottom hints can be tapped, and long log lines wrap.

Set the mode from the Display menu or use stk --mobile, stk --desktop or stk --auto.

### dummy-nginx site manager

Run dummy-nginx or choose Websites from the main menu. Press N to create a site with a guided setup: static site, application proxy or redirect; site name, domains, port, document root or application port, and HTTPS.

The configuration is previewed and checked for conflicts before it is written.

| Key | Action |
|---|---|
| Enter | Open actions for the selected site |
| N | Create a site |
| S | Start or stop a site |
| R | Validate and reload nginx |
| E | Edit site settings through the wizard |
| C / X | View configuration / edit in an external editor with validation and rollback |
| L | Access and error logs; f follows the log |
| T / H / B | Test response / HTTPS / restore previous configuration |
| D | Remove site configuration (site files remain) |
| P / G | Port map and free port / nginx service |
| / | Search the site list |

Safe change sequence: back up the previous configuration, write the new file, run nginx -t and reload. If validation fails, the previous file is restored.

Stopping a site removes its symlink from sites-enabled; site files remain. Existing manually created configurations are marked as external. They can be started, stopped, viewed and edited, but the wizard does not overwrite them.

CLI examples:

    dummy-nginx list [--json]
    dummy-nginx add blog --type static --domain blog.example.com
    dummy-nginx add api --type proxy --domain api.example.com --app-port 3000 --websocket
    dummy-nginx start|stop|restart NAME
    dummy-nginx reload | test | ports
    dummy-nginx logs NAME [--error] [-n N]
    dummy-nginx remove NAME [--yes]
    dummy-nginx git list|add|status|update|undo|unlink

The add command supports --type static|proxy|redirect, repeated --domain values, --port, --root, --app-port, --websocket, --spa, --to and --no-start.

HTTPS requires certbot, a domain pointing to the server and public access to port 80. Certificates use the webroot method; certbot's system timer handles renewal.

### GitHub-hosted sites

Static sites can be connected to a GitHub repository. Update pulls changes without touching files that have never been tracked by the repository (such as server-side uploads). Force makes the site an exact copy of the repository. Undo rolls back the most recent update.

The same operations are available through dummy-nginx git with options such as --branch, --domain, --force and --yes.

### Directory permissions

The permissions section provides a guided interface for users who do not want to work directly with chmod.

Select a file or directory in the tree. Use Right Arrow to expand, Left Arrow to collapse, / to enter a path and H to show hidden files.

Permissions are described as actions for owner, group and others: read, write, enter or execute. The interface supports ACL access for individual users without changing ownership, presets, a 3×3 permission grid, ownership changes and effective-access checks (including parent-directory restrictions).

Exact commands are previewed before application. System directories are protected, and the latest 20 changes can be rolled back.

### Firewall

The Firewall section (stk firewall) manages ufw.

- N: guided rule creation (allow, deny or rate-limit; port or range; TCP or UDP; source address).
- O: quickly open ports 80, 443 or SSH.
- D: delete a rule.
- E: enable or disable ufw.

SSH safeguards: when enabling ufw, the current SSH port is allowed first. Removing the SSH rule requires typing SSH. Blocking the SSH port is prohibited.

dummy-nginx offers to open a site's port if it is blocked. Cloud-provider security groups are separate from ufw; Docker-published ports may bypass ufw.

## Commands

| Command | Purpose |
|---|---|
| stk | Main menu |
| stk status [--live] | Status dashboard, once or continuously |
| stk sites | nginx site manager |
| stk services | Key service status |
| stk ports | Listening ports |
| stk whatsup | Server health explanation |
| stk users | Users, groups and SSH keys |
| stk ssh [--wizard] | SSH access and setup wizard |
| stk perms [PATH] [--show PATH] | Directory permissions |
| stk firewall | ufw status and rules |
| stk doctor | Full diagnostics; exits with code 1 when problems are found |
| stk suite | n.suite programs, versions and services |
| stk backup [NAME] | Create a backup from a profile or list profiles |
| stk scripts / stk run NAME | List or run custom scripts |
| stk legacy | Launch VPS STK 1 |
| stk version | Show version |

Display flags: --mobile, --desktop and --auto.

## Configuration and file locations

| Path | Purpose |
|---|---|
| /opt/n-vps-stk/current | Active release |
| /etc/n-vps-stk/config.json | Configuration |
| /var/lib/n-vps-stk/ | Custom scripts and nginx configuration backups |
| /var/log/n-vps-stk/audit.log | Change audit log |
| /var/backups/n-vps-stk | Default backup directory |

config.json can define monitored services, backup profiles, application update scripts, HTTP checks, application port ranges, nginx paths and ui.mode.

The default stk-configs backup profile includes /etc/nginx, /etc/n-vps-stk and /var/lib/n-vps-stk. Add profiles from the Backups section.

Shared suite settings (domain, administrator and notifications) are managed with nsuite config. Backup completion events are sent to the suite event queue and delivered by Sentinel (see [n.bots](../n.bots/README.md)).

## Security

n.stk runs with root privileges. Do not grant sudo or Docker-group access to untrusted users.

nginx, SSH and firewall configuration changes are validated and can be rolled back. Changes are recorded in audit.log.

See the suite [security model](../docs/SECURITY.md).

Intentional limitations:

- n.stk does not modify DNS, CDN settings or cloud-provider security groups.
- Backups are extracted to a separate directory. Restoring over live data is an administrator-controlled operation.

## Diagnostics

- stk doctor performs full server checks and exits with code 1 when issues are found.
- stk --selftest checks the environment and module loading.
- stk version shows the application version and whether VPS STK 1 is installed.
- The main menu displays a warning if configuration cannot be read.
- nginx changes rejected by nginx -t are rolled back automatically, and the error is displayed.

## Tests

Run from the n.stk directory:

    python3 -m unittest discover -s tests

Tests use an isolated root (STK_ROOT) and mocked nginx and ufw commands. They do not modify the host server.

See [suite overview](../README.md), [architecture](../docs/ARCHITECTURE.md), [installation](../docs/INSTALL.md) and [security](../docs/SECURITY.md).
