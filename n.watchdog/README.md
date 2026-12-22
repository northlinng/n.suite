# n.watchdog 1.0 (Build 3)

English release notes: [CHANGELOG.en.md](CHANGELOG.en.md).

A session monitor for the server owner. It records the SSH terminal sessions of chosen users and shows them live: who is connected, what they type and what the terminal prints back. The owner can also end a session or write a message into the user's terminal.

Uses only the Python standard library. Included in [n.suite](../README.md).

## When to use it

You gave friends or colleagues an account and want to see what they do on the server, live or afterwards, without giving them root. n.watchdog is not a replacement for access control: an account without sudo is the intended setup (see Limits).

## Requirements

- Debian or Ubuntu with systemd, OpenSSH server, Python 3.10+ and sudo.

## Installation

    sudo nsuite install watchdog

Direct installation:

    sudo bash install.sh

The installer places the program in /opt/n-watchdog, creates the n-watchdog service and runs a self-test. It does not change sshd: monitoring starts only when you add a user.

## Quick start

    sudo nwatch users add vasya      # vasya's new SSH logins are now recorded
    sudo nwatch                      # interface: sessions, live view, end session, message
    sudo nwatch live vasya           # watch vasya's session in real time

Sessions that were open before `users add` are not recorded. Ask the user to reconnect.

## Interface

`sudo nwatch` opens the session list (● means a running session). Enter shows the session live, K ends it, M writes a message into the user's terminal, C shows the typed commands, R replays a recording, U manages the list of monitored users.

The live view mirrors the user's terminal exactly, including full-screen programs such as vim or htop. The bottom line shows the user, the terminal size and the last typed characters. Keys: q or Esc quit, k end the session, m write a message. Make your terminal at least as large as the user's one, otherwise the picture is distorted (the bottom line warns you).

Commands: `nwatch ls [-a]`, `live [ID|USER]`, `replay ID [-s SPEED]`, `cmds ID`, `kill ID`, `say ID TEXT`, `users [add|remove NAME]`, `status`. Run `nwatch --help` for details.

## How it works

- `nwatch users add NAME` writes /etc/ssh/sshd_config.d/50-n-watchdog.conf with `Match User NAME` and `ForceCommand nwatch rec`, checks it with `sshd -t` and reloads sshd. On failure the previous file is restored.
- `nwatch rec` runs instead of the user's shell. It starts the real shell on its own pseudo-terminal and passes input and output through, sending a copy to the service.
- The n-watchdog service runs as root, learns the user name from the kernel (not from the client), writes the recording to /var/lib/n-watchdog/sessions (mode 0700, root only) and streams it to viewers. Only root can view or control sessions. The user cannot read or change recordings.
- Sessions without a terminal (`ssh host command`, `ssh -T host`, `bash -s < script`) are recorded as well: their input and output pass through the recorder. File transfers (scp, sftp, rsync, git) record only the fact, the command and the exit code.
- Text typed while the terminal has echo off (password prompts, for example sudo) is masked with asterisks in the recording and in the live view.
- A restart of the service (for example during `nsuite update`) does not interrupt sessions: the recorder buffers events and reconnects.
- Recordings are in a format close to asciicast v2 (JSON lines: time, kind, data) and are removed after `keep_days` (30 by default).

## Settings

/etc/n-watchdog/config.json:

| Key | Default | Meaning |
|---|---|---|
| users | [] | Monitored users. Edit with `nwatch users`, not by hand |
| fail | closed | If the service is down: `closed` refuses logins of monitored users, `open` lets them in without recording |
| banner | true | Show the user a line saying the session is recorded |
| keep_days | 30 | How long to keep recordings |
| min_secs | 3 | Finished sessions shorter than this (client probes such as `true`, `uname`) are hidden from lists; they are still recorded and shown with `nwatch ls -a` |
| short_keep_days | 1 | How long to keep those short sessions |
| max_mb | 100 | Size limit of one recording; later output is not written to the file but is still visible live |

## Limits

- The recorder runs with the user's own rights. If the user has sudo or root, they can switch recording off. Give monitored accounts no sudo.
- Port forwarding (`ssh -L`, `-D`) is not terminal traffic and is not recorded. If it is not needed, add `AllowTcpForwarding no` for these users in sshd_config.
- Typed commands in the list are reconstructed from keystrokes: history search and Tab completion make a line approximate (marked with ≈). The live view and the recording are exact.
- If someone else has a root shell on the server, they can read the recordings too.

## Privacy

Recordings may contain personal data of the people you watch. Tell them that sessions are recorded (the banner does it by default) and keep recordings only as long as you need them.

## Uninstall

    sudo bash uninstall.sh

The uninstaller removes the sshd rule first and then the program. Settings and recordings stay until `--purge`.
