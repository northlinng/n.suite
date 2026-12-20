# n.watchdog Changelog

## 1.0 (Build 1) — Initial release

- Added recording of SSH terminal sessions for chosen users (`nwatch users add NAME`): input, output, window size, address and duration.
- Added a live view that mirrors the user's terminal exactly, including full-screen programs, with the typed characters on the bottom line.
- Added ending a session and writing a message into the user's terminal.
- Added the typed command list and recording replay with speed control.
- Masked input typed while echo is off (sudo and similar prompts) in recordings and the live view.
- Recorded sessions without a terminal (`ssh host command`, `bash -s`); file transfers (scp, sftp, rsync, git) are logged without content.
- Added a root service: recordings are unreadable to users, the user name comes from the kernel, and service restarts do not interrupt sessions.
- Logins of monitored users are refused by default when the service is down (`fail` setting).
- Added the `nwatch` interface for phone and desktop and the `ls`, `live`, `replay`, `cmds`, `kill`, `say`, `users` and `status` commands.
