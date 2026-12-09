# n.bots 1.0 (Build 15)

English release notes: [CHANGELOG.en.md](CHANGELOG.en.md).

A collection of Telegram bots and their service manager, included in [n.suite](../README.md). Bots are installed with one command and configured in the terminal. The nbots manager handles tokens, systemd services and logs.

## Included bots

| Bot | Purpose |
|---|---|
| Sentinel | Server monitoring: health summary, disks, memory, load, services, ports, SSH logins, TLS certificates, OOM events, updates and temperature. Sends alerts and scheduled summaries. It is read-only except for explicitly permitted service restarts. |
| Notes | Saves text, files, photos and voice messages; supports tags, search and reminders, including recurring reminders. |
| n.music | Album artwork lookup, links to lyrics, short previews when a Musixmatch key is configured, and audio search and delivery from YouTube. |
| Website (northling) | Uploads artwork, photos and music to a static website stored in a GitHub repository, without using the website admin panel. |

The internal bot name Website is northling (systemd unit n-bot@northling) for compatibility with existing installations. The manager can also register custom bots with nbots new.

Each bot provides a persistent Telegram keyboard and a compact command menu.

## Requirements

- Ubuntu 22.04 or 24.04, Python 3.10+ and sudo.
- No external Python packages are required.
- A bot token from @BotFather and the owner's numeric Telegram ID.

Optional tools:

| Tool | Purpose | Installation |
|---|---|---|
| ffmpeg | Audio conversion in n.music | sudo apt install -y ffmpeg |
| yt-dlp | Search and download tracks in n.music | Install through pipx |
| Deno | JavaScript runtime used by yt-dlp for YouTube checks | See Deno installation instructions |
| Pillow | Resize large website images; without it images are uploaded unchanged | sudo apt install -y python3-pil |
| polkit | Sentinel's service-restart action | Install polkitd and pkexec |

Run sudo nsuite doctor --fix to detect and install missing packages through apt-get. When using the installer directly, -y or NSUITE_YES=1 enables automatic dependency installation.

## Installation

    sudo nsuite install bots
    sudo nbots

See [docs/INSTALL.md](../docs/INSTALL.md) for suite installation and updates. The installer creates /opt/n-suite/releases/<version>, the current symlink, a non-login nbots system user, the nbots command, the n-bot@.service template and configuration directories.

The new release is self-tested before activation. If the test fails, the previous release remains active. Running bots restart after a successful update; stopped bots remain stopped.

## Configuration

Run sudo nbots and press C on a selected bot.

1. Create a bot with @BotFather and enter its token. Input is hidden and the token is validated with getMe.
2. Enter the owner's Telegram ID. Send /id to the bot to retrieve it. Before an owner ID is configured, the bot responds only to /id.
3. Configure the bot-specific options.
4. Confirm startup; the service is enabled at boot.

| Bot | Settings |
|---|---|
| Sentinel | Disk threshold (90%), memory threshold (92%), per-core load threshold (2.0); remaining settings are available in the bot chat |
| n.music | Catalog country (ru by default), optional Musixmatch key, audio cache limit (500 MB), optional uwu style |
| Notes | Timezone (server timezone by default) |
| Website | Fine-grained GitHub token with Contents: Read and write on the website repository, owner/repository, branch, optional site URL, ordering and timezone |

If no timezone is configured, the server timezone is used; UTC is the fallback.

## Sentinel

Main actions include Summary, Alerts, Disks, Memory, Load, Services, Ports, Logins, More and Settings. Commands: /menu, /status, /more, /settings and /id.

Chat settings control server start/stop notifications, new SSH logins, individual alerts (TLS certificates, SSH password guessing, OOM, temperature and reboot requirements), quiet hours, morning summaries and alert repeat intervals.

Sentinel distinguishes a reboot from a shutdown or unexpected failure and reports downtime after a restart. TLS checks use the domain from nsuite config.

Sentinel also delivers events published by other suite programs (such as STK backups and installer results). Set notify=off with nsuite config to disable suite notifications.

Service restart is available only for services explicitly allowed by the administrator:

    sudo nbots sentinel allow nginx docker

This writes /etc/n-bots/sentinel-restart.json and creates a polkit rule. The nbots user can restart only listed services. Critical units such as systemd, dbus, polkit, SSH and Sentinel itself cannot be allowed.

## Notes

Commands: /menu, /new, /list, /reminders and /id.

Text notes are stored in /var/lib/n-bots/notes/notes.json. Files and photos are stored as Telegram file_id references; the actual media remains on Telegram. Use #tags to organize notes. Reminders support recurring schedules.

## n.music

Commands: /menu, /cover, /lyrics, /audio, /uwu and /id.

The bot does not provide full copyrighted song lyrics. It provides links and, when configured, a short preview.

Audio features require a cookies.txt file, yt-dlp, Deno and ffmpeg. Use sudo nbots music setup to configure the environment, sudo nbots music doctor for diagnostics and sudo nbots music bench [QUERY] to measure performance.

Export cookies in Netscape format. Do not commit the cookies file: it grants access to the account. A separate account is recommended.

The optional uwu style changes the tone of bot replies. It is disabled by default and does not alter code, links or numbers.

## Website bot

The bot is designed for websites whose content is stored in JSON files in a GitHub repository. It can write only to data/arts.json, data/photos.json, data/music.json and img/uploads/. The allowed paths are fixed in the code.

Each upload is published as one commit containing both the image and JSON update, so the website rebuilds once.

Commands: /menu, /art, /photo, /music, /edit and /id.

- Artwork and photo uploads include an image, title, description, date and confirmation. Any optional step can be skipped. Send images as files to avoid Telegram photo compression. HEIC is not supported.
- Music entries include artist, album (existing or new) and tracks in Title | URL format. Duplicate URLs are skipped.
- Recent artwork and photos can be edited or removed. Removing a record does not delete the image file from the repository. Use - to clear a field.
- An image sent without choosing an action triggers a prompt asking where it should be added.
- If another commit is pushed concurrently, the bot reloads the data and retries.
- When Pillow is installed, images wider than 2400 px are resized.

## Manager and commands

Manager shortcuts: C configure, S start, X stop, R restart, L logs, T test connection, D remove token, A add custom bot, K remove custom bot.

| Command | Action |
|---|---|
| nbots | Interactive manager |
| nbots list | Bot status |
| nbots start\|stop\|restart ID | Manage a service |
| nbots logs ID [N] | Show the last N log lines |
| nbots run ID | Run a bot in the current terminal for debugging |
| nbots new | Add a custom bot |
| nbots sentinel allow SERVICES | Allow Sentinel to restart selected services |
| nbots music setup\|doctor\|bench | n.music setup, diagnostics and benchmark |
| nbots proxy [off] | Configure or disable the shared HTTP proxy |
| nbots version | Show version |

The terminal interface automatically switches to a compact layout in narrow windows.

### Shared HTTP proxy

Run sudo nbots proxy to configure an HTTP proxy with HTTPS CONNECT support. Set the host, port and optional username/password. The connection to Telegram is tested before saving.

The proxy is used for token validation, bot requests and media uploads/downloads. Running bots restart automatically after a proxy change. Disable it with sudo nbots proxy off.

Configuration: /etc/n-suite/proxy.json (mode 640, owner root:nbots).

## File locations

| Path | Purpose |
|---|---|
| /opt/n-suite/current | Installed release |
| /etc/n-bots/bots/*.json | Bot tokens and settings (mode 640, root:nbots) |
| /etc/n-bots/sentinel-restart.json | Services Sentinel may restart |
| /etc/n-suite/proxy.json | Shared HTTP proxy settings |
| /var/lib/n-bots/ | Bot state, Notes, n.music cache and chat settings |
| /etc/systemd/system/n-bot@.service | systemd unit template |

## Security

- Bots operate only in private chats and only for IDs on the allowlist. Other users receive responses only to /id.
- Services run as the nbots user with systemd restrictions such as NoNewPrivileges, ProtectSystem=strict and ProtectHome.
- Sentinel reads adm and systemd-journal groups; it does not need write access.
- Tokens are masked in logs and command output.

See the suite [security model](../docs/SECURITY.md).

## Troubleshooting

| Symptom | Check |
|---|---|
| Bot does not respond | sudo nbots logs ID; check the Telegram allowlist and token |
| Telegram is unreachable | Configure a proxy with sudo nbots proxy |
| Website bot cannot write | Grant the GitHub token Contents: Read and write access to the website repository |
| Uploaded content is missing | Wait for the website rebuild and check the commit link in the bot status |
| n.music cannot find yt-dlp | Run sudo nbots music doctor, then sudo nbots music setup |
| Sentinel has no Restart action | Allow the service and verify that polkit is installed |

Telegram bot uploads are limited to 20 MB. Website rebuilds may take several minutes after a commit.

## Updates and removal

    sudo nsuite update

Remove with sudo ./uninstall.sh. Add --purge to remove stored tokens and configuration.

## Tests

Run from the n.bots directory:

    python3 -m unittest discover -s tests

See also: [suite overview](../README.md), [architecture](../docs/ARCHITECTURE.md), [installation](../docs/INSTALL.md) and [security](../docs/SECURITY.md).
