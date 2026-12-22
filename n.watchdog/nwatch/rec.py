"""Рекордер сеанса: запускается sshd вместо оболочки пользователя (ForceCommand), от имени этого пользователя.

Запускает настоящую оболочку на своём pty, пропускает через себя ввод и вывод и отправляет их службе n-watchdog.
Службу можно перезапускать: сеанс не прерывается, а пока связи нет, события копятся в памяти.
"""
from __future__ import annotations

import base64
import fcntl
import json
import os
import pwd
import select
import signal
import socket
import struct
import sys
import termios
import time
import tty
from typing import Any, Dict, List, Optional

from . import proto, store

MAX_PENDING = 8 * 1024 * 1024          # сколько можно накопить без службы, потом сеанс «замирает» до её возвращения
SFTP_PATHS = ("/usr/lib/openssh/sftp-server", "/usr/lib/ssh/sftp-server", "/usr/libexec/openssh/sftp-server",
              "/usr/libexec/sftp-server")


def _winsize(fd: int) -> tuple:
    try:
        r, c, _x, _y = struct.unpack("HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8))
        return c or 80, r or 24
    except OSError:
        return 80, 24


def _set_winsize(fd: int, cols: int, rows: int) -> None:
    try:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    except OSError:
        pass


class Link:
    """Связь со службой с переподключением."""

    def __init__(self, hello: Dict[str, Any]) -> None:
        self.hello = hello
        self.sock: Optional[socket.socket] = None
        self.rd: Optional[proto.Reader] = None
        self.sid = ""
        self.banner = True
        self.pending: List[Dict[str, Any]] = []
        self.pending_bytes = 0
        self.last_try = 0.0

    def connect(self) -> bool:
        try:
            s = proto.connect(3)
            msg = dict(self.hello)
            if self.sid:
                msg["resume"] = self.sid
            proto.send(s, msg)
            rd = proto.Reader(s)
            r = rd.next(5)
            if not r or not r.get("ok"):
                s.close()
                return False
            self.sid, self.banner = r.get("id", self.sid), bool(r.get("banner", True))
            s.settimeout(None)
            s.setblocking(False)
            self.sock, self.rd = s, rd
            self.flush()
            return self.sock is not None
        except OSError:
            self.sock = None
            return False

    def retry(self) -> None:
        if self.sock is None and time.time() - self.last_try > 1.0:
            self.last_try = time.time()
            self.connect()

    def _raw_send(self, ev: Dict[str, Any]) -> bool:
        if self.sock is None:
            return False
        data = (json.dumps(ev, separators=(",", ":")) + "\n").encode()
        try:
            self.sock.setblocking(True)
            self.sock.sendall(data)
            self.sock.setblocking(False)
            return True
        except OSError:
            self.drop()
            return False

    def drop(self) -> None:
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock, self.rd = None, None

    def flush(self) -> None:
        while self.pending and self.sock is not None:
            ev = self.pending[0]
            if not self._raw_send(ev):
                return
            self.pending.pop(0)
            self.pending_bytes -= len(ev.get("d", "")) + 40

    def emit(self, ev: Dict[str, Any]) -> None:
        if self.pending or not self._raw_send(ev):
            self.pending.append(ev)
            self.pending_bytes += len(ev.get("d", "")) + 40
            self.retry()
            self.flush()

    @property
    def full(self) -> bool:
        return self.pending_bytes > MAX_PENDING

    def controls(self) -> List[Dict[str, Any]]:
        """Команды от службы (kill, msg), если пришли."""
        out: List[Dict[str, Any]] = []
        if self.sock is None or self.rd is None:
            return out
        if not self.rd.fill():
            self.drop()
            return out
        out.extend(self.rd.lines())
        return out


def _user_shell() -> str:
    try:
        sh = pwd.getpwuid(os.getuid()).pw_shell
    except KeyError:
        sh = ""
    return sh if sh and os.path.exists(sh) else "/bin/sh"


def _motd() -> str:
    """Сообщение дня. При ForceCommand sshd его сам не показывает, поэтому выводим здесь."""
    paths = (os.environ.get("NWATCH_MOTD") or "/run/motd.dynamic:/etc/motd").split(":")
    out = []
    for p in paths:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                txt = f.read()
        except OSError:
            continue
        if txt.strip():
            out.append(txt.rstrip("\r\n") + "\n")
    return "".join(out).replace("\r\n", "\n").replace("\n", "\r\n")


def _fail(msg: str, cfg: Dict[str, Any]) -> int:
    """Службы нет. «closed» — не пускать, «open» — запустить оболочку без записи."""
    if cfg.get("fail") == "open":
        sh = _user_shell()
        cmd = os.environ.get("SSH_ORIGINAL_COMMAND")
        os.execv(sh, [sh, "-c", cmd] if cmd else ["-" + os.path.basename(sh)])
    sys.stderr.write(msg + "\n")
    return 1


def _sftp(cmd: str) -> Optional[str]:
    first = cmd.split()[0] if cmd.split() else ""
    if first == "internal-sftp" or os.path.basename(first) == "sftp-server":
        for p in SFTP_PATHS:
            if os.path.exists(p):
                return p
    return None


def run() -> int:
    cfg = store.load_config()
    cmd = os.environ.get("SSH_ORIGINAL_COMMAND", "")
    conn = (os.environ.get("SSH_CONNECTION") or "").split()
    ip = conn[0] if conn else ""
    interactive = os.isatty(0) and os.isatty(1)
    cols, rows = _winsize(0) if interactive else (0, 0)
    hello = {"op": "rec", "cmd": cmd, "ip": ip, "term": os.environ.get("TERM", ""), "cols": cols, "rows": rows,
             "tty": os.ttyname(0) if os.isatty(0) else "", "pid": os.getpid()}
    link = Link(hello)
    if not link.connect():
        return _fail("Сеанс нельзя записать: служба n-watchdog не запущена. Обратитесь к владельцу сервера.", cfg)
    sh = _user_shell()
    sftp = _sftp(cmd) if cmd else None
    if interactive:
        return _run_pty(link, sh, cmd, cols, rows)
    if sftp or _binary_transfer(cmd):
        return _run_plain(link, sh, sftp, cmd)       # передача файлов: пишем только факт и код выхода
    return _run_pipe(link, sh, cmd)                  # `ssh -T хост`, `ssh хост команда`, `bash -s < скрипт`: пишем ввод и вывод


def _binary_transfer(cmd: str) -> bool:
    first = os.path.basename(cmd.split()[0]) if cmd.split() else ""
    return first in ("scp", "rsync", "sftp-server", "internal-sftp") or first.startswith("git-")


def _control(link: Link, child: int, out_fd: int) -> None:
    for c in link.controls():
        if c.get("c") == "kill":
            try:
                os.kill(child, signal.SIGHUP)
            except OSError:
                pass
            signal.signal(signal.SIGALRM, lambda *_: _hard_kill(child))
            signal.alarm(3)
        elif c.get("c") == "msg" and out_fd >= 0:
            text = str(c.get("text", "")).replace("\r", " ").replace("\n", " ")
            try:
                os.write(out_fd, ("\r\n\x1b[1;33m[Администратор]\x1b[0m " + text + "\r\n").encode("utf-8", "replace"))
            except OSError:
                pass


def _hard_kill(child: int) -> None:
    try:
        os.kill(child, signal.SIGKILL)
    except OSError:
        pass


def _run_plain(link: Link, sh: str, sftp: Optional[str], cmd: str) -> int:
    """Команда без терминала (scp, sftp, `ssh хост команда`): записываем только факт запуска и код выхода."""
    pid = os.fork()
    if pid == 0:
        try:
            if sftp:
                os.execv(sftp, [sftp])
            os.execv(sh, [sh, "-c", cmd] if cmd else ["-" + os.path.basename(sh)])
        finally:
            os._exit(127)
    code = 0
    while True:
        _control(link, pid, -1)
        link.retry()
        try:
            done, status = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            break
        if done:
            code = os.waitstatus_to_exitcode(status)
            break
        time.sleep(0.2)
    link.emit({"e": "end", "code": code})
    return code if code >= 0 else 1


def _run_pipe(link: Link, sh: str, cmd: str) -> int:
    """Сеанс без терминала, но с содержимым: ввод и вывод проходят через рекордер, чтобы ничего не обходило запись."""
    import subprocess
    p = subprocess.Popen([sh, "-c", cmd] if cmd else ["-" + os.path.basename(sh)], executable=sh, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, NWATCH_SESSION=link.sid))
    out_fds = {p.stdout.fileno(): 1, p.stderr.fileno(): 2}
    stdin_open = True
    code = None
    while True:
        link.retry()
        rl = list(out_fds)
        if stdin_open and not link.full:
            rl.append(0)
        if link.sock is not None:
            rl.append(link.sock)
        if link.full:
            rl = [x for x in rl if x not in out_fds]
        try:
            ready, _, _ = select.select(rl, [], [], 0.3)
        except InterruptedError:
            continue
        if link.sock is not None and link.sock in ready:
            _control(link, p.pid, 2)
        if 0 in ready:
            data = os.read(0, 65536)
            if data:
                try:
                    p.stdin.write(data)
                    p.stdin.flush()
                except OSError:
                    stdin_open = False
                link.emit({"e": "i", "d": base64.b64encode(data).decode(), "p": 0})
            else:
                stdin_open = False
                try:
                    p.stdin.close()
                except OSError:
                    pass
        for fd in [f for f in ready if f in out_fds]:
            data = os.read(fd, 65536)
            if not data:
                del out_fds[fd]
                continue
            os.write(out_fds[fd], data)
            link.emit({"e": "o", "d": base64.b64encode(data).decode()})
        if not out_fds:
            code = p.wait()
            break
    for _ in range(20):
        link.flush()
        if not link.pending:
            break
        link.retry()
        time.sleep(0.25)
    link.emit({"e": "end", "code": code})
    return code if code and code > 0 else 0 if code == 0 else 1


def _run_pty(link: Link, sh: str, cmd: str, cols: int, rows: int) -> int:
    master, slave = os.openpty()
    _set_winsize(slave, cols, rows)
    pid = os.fork()
    if pid == 0:
        try:
            os.setsid()
            fcntl.ioctl(slave, termios.TIOCSCTTY, 0)
            for fd in (0, 1, 2):
                os.dup2(slave, fd)
            os.close(slave)
            os.close(master)
            os.environ["NWATCH_SESSION"] = link.sid
            os.execv(sh, [sh, "-c", cmd] if cmd else ["-" + os.path.basename(sh)])
        finally:
            os._exit(127)
    os.close(slave)
    old = termios.tcgetattr(0)
    if not cmd:
        motd = _motd()
        if motd:
            os.write(1, motd.encode("utf-8", "replace"))
    tty.setraw(0)
    resized = [False]
    signal.signal(signal.SIGWINCH, lambda *_: resized.__setitem__(0, True))
    if link.banner and not cmd:
        os.write(1, "\x1b[2mСеанс записывается владельцем сервера (n.watchdog).\x1b[0m\r\n".encode())
    code, stdin_open, reaped = 0, True, False
    try:
        while True:
            link.retry()
            if resized[0]:
                resized[0] = False
                c, r = _winsize(0)
                _set_winsize(master, c, r)
                link.emit({"e": "r", "c": c, "r": r})
            rl = [master]
            if stdin_open and not link.full:
                rl.append(0)
            if link.sock is not None:
                rl.append(link.sock)
            if link.full:
                rl = [x for x in rl if x != master]          # службы нет, копить некуда: даём ей вернуться
            try:
                ready, _, _ = select.select(rl, [], [], 0.3)
            except InterruptedError:
                continue
            if link.sock is not None and link.sock in ready:
                _control(link, pid, 1)
            if 0 in ready:
                try:
                    data = os.read(0, 4096)
                except OSError:
                    data = b""
                if not data:
                    stdin_open = False
                    try:
                        os.kill(pid, signal.SIGHUP)             # ssh-соединение закрылось
                    except OSError:
                        pass
                else:
                    secret = False
                    try:
                        lf = termios.tcgetattr(master)[3]
                        secret = bool(lf & termios.ICANON) and not (lf & termios.ECHO)   # запрос пароля
                    except termios.error:
                        pass
                    os.write(master, data)
                    link.emit({"e": "i", "d": base64.b64encode(data).decode(), "p": 1 if secret else 0})
            if master in ready:
                try:
                    data = os.read(master, 65536)
                except OSError:
                    data = b""
                if not data:
                    break
                os.write(1, data)
                link.emit({"e": "o", "d": base64.b64encode(data).decode()})
            try:
                done, status = os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                reaped = True
                break
            if done:
                reaped = True
                code = os.waitstatus_to_exitcode(status)
                # дочитать остаток вывода
                try:
                    while select.select([master], [], [], 0.05)[0]:
                        data = os.read(master, 65536)
                        if not data:
                            break
                        os.write(1, data)
                        link.emit({"e": "o", "d": base64.b64encode(data).decode()})
                except OSError:
                    pass
                break
    finally:
        termios.tcsetattr(0, termios.TCSADRAIN, old)
    if not reaped:
        try:
            _p, status = os.waitpid(pid, 0)
            code = os.waitstatus_to_exitcode(status)
        except ChildProcessError:
            pass
    for _ in range(20):                                          # отдать накопленное, если служба была недоступна
        link.flush()
        if not link.pending:
            break
        link.retry()
        time.sleep(0.25)
    link.emit({"e": "end", "code": code})
    return code if code >= 0 else 1
