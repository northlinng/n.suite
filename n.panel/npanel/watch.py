"""Наблюдение за сеансами пользователей (n.watchdog): список, живой поток событий, завершение, сообщение, список наблюдаемых.

Панель сама ничего не записывает: она читает записи службы n-watchdog (работает от root) и передаёт ей команды.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import time
from typing import Any, Dict, List, Tuple

from .util import ApiError, need, opt

_SID = re.compile(r"^[0-9]{8}-[0-9]{6}-[A-Za-z0-9._-]{1,32}-[0-9a-f]{4}$")
_USER = re.compile(r"^[a-z_][a-z0-9_.-]{0,31}$")
FIRST_BYTES = 1_200_000        # при первом открытии показываем не больше этого хвоста записи
CHUNK_BYTES = 2_000_000


def _sock() -> str:
    return os.environ.get("NWATCH_SOCK", "/run/n-watchdog/sock")


def _dir() -> str:
    return os.path.join(os.environ.get("NWATCH_DIR", "/var/lib/n-watchdog"), "sessions")


def _etc() -> str:
    return os.environ.get("NWATCH_ETC", "/etc/n-watchdog")


def _bin() -> str:
    return shutil.which("nwatch") or "/usr/local/bin/nwatch"


def installed() -> bool:
    return os.path.exists(_bin()) or os.path.isdir(_dir())


def _call(obj: Dict[str, Any]) -> Dict[str, Any]:
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(5)
    try:
        s.connect(_sock())
        s.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode())
        buf = b""
        while b"\n" not in buf:
            d = s.recv(65536)
            if not d:
                break
            buf += d
        return json.loads(buf.split(b"\n", 1)[0].decode("utf-8", "replace") or "{}")
    except (OSError, ValueError):
        return {"ok": False, "down": True}
    finally:
        s.close()


def _users() -> List[str]:
    try:
        with open(os.path.join(_etc(), "config.json"), encoding="utf-8") as f:
            return [u for u in json.load(f).get("users", []) if isinstance(u, str)]
    except (OSError, ValueError):
        return []


def _min_secs() -> float:
    try:
        with open(os.path.join(_etc(), "config.json"), encoding="utf-8") as f:
            return float(json.load(f).get("min_secs", 3))
    except (OSError, ValueError, TypeError):
        return 3.0


def _short(m: Dict[str, Any], min_secs: float) -> bool:
    """Завершившийся сеанс короче min_secs (проверки клиента вроде `true`): по умолчанию скрыт."""
    if m.get("active") or min_secs <= 0:
        return False
    return (m.get("end") or m.get("start", 0)) - m.get("start", 0) < min_secs


def _metas() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        names = os.listdir(_dir())
    except OSError:
        return out
    for n in names:
        if n.endswith(".json"):
            try:
                with open(os.path.join(_dir(), n), encoding="utf-8") as f:
                    m = json.load(f)
                if isinstance(m, dict) and m.get("id"):
                    out.append(m)
            except (OSError, ValueError):
                pass
    out.sort(key=lambda m: m.get("start", 0), reverse=True)
    return out


def status(q: dict) -> Dict[str, Any]:
    if not installed():
        return {"installed": False}
    show_short = opt(q, "all", "") in ("1", "true")
    r = _call({"op": "ls", "limit": 100, "all": show_short})
    up = bool(r.get("ok"))
    if up:
        items = r["items"]
    else:
        ms = _min_secs()
        items = [m for m in _metas() if show_short or not _short(m, ms)][:100]
    now = time.time()
    rows = []
    for m in items:
        running = bool(m.get("active")) and m.get("connected", True) and m.get("state") != "waiting"
        rows.append({"id": m["id"], "user": m.get("user", ""), "ip": m.get("ip", ""), "start": m.get("start", 0),
                     "end": m.get("end"), "running": running, "idle": (now - m["last"]) if running and m.get("last") else 0,
                     "ncmds": m.get("ncmds", 0), "last_cmd": m.get("last_cmd") or m.get("cmd", ""),
                     "state": m.get("state", ""), "cols": m.get("cols"), "rows": m.get("rows")})
    return {"installed": True, "up": up, "users": _users(), "items": rows}


def _sid(q: dict) -> str:
    sid = need(q, "id")
    if not _SID.match(sid):
        raise ApiError("Некорректный номер сеанса.")
    return sid


def events(q: dict) -> Dict[str, Any]:
    """События записи с позиции from (байты). Первый запрос (from=0) отдаёт заголовок и хвост записи."""
    sid = _sid(q)
    try:
        off = max(0, int(opt(q, "from", "0")))
    except ValueError:
        off = 0
    path = os.path.join(_dir(), sid + ".cast")
    try:
        f = open(path, "rb")
    except OSError:
        raise ApiError("Запись не найдена.", 404)
    with f:
        header: Dict[str, Any] = {}
        size = os.fstat(f.fileno()).st_size
        if off == 0:
            first = f.readline()
            try:
                header = json.loads(first.decode("utf-8", "replace"))
            except ValueError:
                header = {}
            if size - f.tell() > FIRST_BYTES:
                f.seek(size - FIRST_BYTES)
                f.readline()
        else:
            f.seek(min(off, size))
        data = f.read(CHUNK_BYTES)
        end = data.rfind(b"\n") + 1                 # только полные строки
        pos = f.tell() - len(data) + end
    evs: List[List[Any]] = []
    for raw in data[:end].splitlines():
        try:
            t, k, d = json.loads(raw.decode("utf-8", "replace"))
            evs.append([t, k, d])
        except (ValueError, TypeError):
            continue
    meta = {}
    try:
        with open(os.path.join(_dir(), sid + ".json"), encoding="utf-8") as mf:
            meta = json.load(mf)
    except (OSError, ValueError):
        pass
    return {"events": evs, "next": pos, "cols": header.get("width"), "rows": header.get("height"),
            "active": bool(meta.get("active")), "state": meta.get("state", ""), "user": meta.get("user", "")}


def _commands(evs: List[Tuple[float, str, str]]) -> List[Dict[str, Any]]:
    out, buf, approx = [], [], False
    esc = re.compile(r"\x1b(\[[0-9;?]*[ -/]*[@-~]|O.|.)", re.S)
    for t, k, d in evs:
        if k != "i":
            continue
        i = 0
        while i < len(d):
            ch = d[i]
            if ch == "\x1b":
                m = esc.match(d, i)
                approx = True
                i = m.end() if m else i + 1
                continue
            if ch in "\r\n":
                line = "".join(buf).strip()
                if line:
                    out.append({"t": t, "cmd": line, "approx": approx})
                buf, approx = [], False
            elif ch in "\x7f\b":
                if buf:
                    buf.pop()
            elif ch in "\x03\x15":
                buf = []
            elif ch == "\t":
                approx = True
            elif ch >= " ":
                buf.append(ch)
            i += 1
    return out


def cmds(q: dict) -> Dict[str, Any]:
    sid = _sid(q)
    path = os.path.join(_dir(), sid + ".cast")
    try:
        with open(path, "rb") as f:
            head = json.loads(f.readline().decode("utf-8", "replace") or "{}")
            evs = []
            for raw in f:
                try:
                    t, k, d = json.loads(raw.decode("utf-8", "replace"))
                    evs.append((float(t), str(k), str(d)))
                except (ValueError, TypeError):
                    continue
    except (OSError, ValueError):
        raise ApiError("Запись не найдена.", 404)
    return {"start": head.get("timestamp", 0), "items": _commands(evs)[-500:]}


def kill(body: dict, ctx) -> Dict[str, Any]:
    sid = _sid(body)
    r = _call({"op": "kill", "id": sid})
    if not r.get("ok"):
        raise ApiError(r.get("error") or "Служба n-watchdog не отвечает.", 502)
    ctx.audit("watch", f"завершён сеанс {sid}")
    return {"ok": True}


def say(body: dict, ctx) -> Dict[str, Any]:
    sid = _sid(body)
    text = need(body, "text").strip()[:500]
    r = _call({"op": "say", "id": sid, "text": text})
    if not r.get("ok"):
        raise ApiError(r.get("error") or "Служба n-watchdog не отвечает.", 502)
    ctx.audit("watch", f"сообщение в сеанс {sid}")
    return {"ok": True}


def users(body: dict, ctx) -> Dict[str, Any]:
    op, name = need(body, "op"), need(body, "name")
    if op not in ("add", "remove") or not _USER.match(name):
        raise ApiError("Некорректное имя или действие.")
    if not os.path.exists(_bin()):
        raise ApiError("Программа n.watchdog не установлена.", 501)
    r = subprocess.run([_bin(), "users", op, name], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise ApiError((r.stderr or r.stdout).strip() or "Не удалось изменить список.", 400)
    ctx.audit("watch", f"{'слежка включена' if op == 'add' else 'слежка выключена'}: {name}")
    return {"ok": True, "users": _users()}


GET = {"status": status, "events": events, "cmds": cmds}
POST = {"kill": kill, "say": say, "users": users}
