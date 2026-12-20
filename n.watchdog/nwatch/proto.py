"""Обмен между демоном, рекордером и наблюдателем: строки JSON по unix-сокету."""
from __future__ import annotations

import json
import os
import socket
import struct
from typing import Any, Dict, Iterator, Optional


def sock_path() -> str:
    return os.environ.get("NWATCH_SOCK", "/run/n-watchdog/sock")


def send(sock: socket.socket, obj: Dict[str, Any]) -> None:
    sock.sendall((json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))


class Reader:
    """Построчное чтение из сокета."""

    def __init__(self, sock: socket.socket) -> None:
        self.sock = sock
        self.buf = b""
        self.eof = False

    def fill(self) -> bool:
        """Дочитать, что есть. False — соединение закрыто."""
        try:
            data = self.sock.recv(65536)
        except (BlockingIOError, InterruptedError):
            return True
        except OSError:
            data = b""
        if not data:
            self.eof = True
            return False
        self.buf += data
        return True

    def lines(self) -> Iterator[Dict[str, Any]]:
        while b"\n" in self.buf:
            raw, self.buf = self.buf.split(b"\n", 1)
            if not raw.strip():
                continue
            try:
                obj = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if isinstance(obj, dict):
                yield obj

    def next(self, timeout: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """Следующее сообщение; None — закрыто или истёк таймаут."""
        self.sock.settimeout(timeout)
        while True:
            for obj in self.lines():
                return obj
            try:
                if not self.fill():
                    return None
            except socket.timeout:
                return None


def connect(timeout: float = 5.0) -> socket.socket:
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    s.connect(sock_path())
    return s


def peer_uid(sock: socket.socket) -> int:
    _pid, uid, _gid = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
    return uid


def call(obj: Dict[str, Any], timeout: float = 5.0) -> Dict[str, Any]:
    """Один запрос — один ответ. Ошибка связи превращается в {'ok': False, 'error': ...}."""
    try:
        s = connect(timeout)
    except OSError:
        return {"ok": False, "error": "Служба n-watchdog не запущена (sudo systemctl start n-watchdog)."}
    try:
        send(s, obj)
        r = Reader(s).next(timeout)
        return r if r is not None else {"ok": False, "error": "Служба не ответила."}
    except OSError as exc:
        return {"ok": False, "error": f"Ошибка связи со службой: {exc}"}
    finally:
        s.close()
