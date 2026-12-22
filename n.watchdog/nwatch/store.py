"""Хранилище записей сеансов: файл <id>.cast (близок к asciicast v2) и <id>.json с описанием."""
from __future__ import annotations

import codecs
import json
import os
import re
import time
import uuid
from typing import Any, Dict, Iterable, List, Optional, Tuple

Event = Tuple[float, str, str]      # (секунды от начала, вид, данные); вид: o вывод, i ввод, p пароль, r размер, m сообщение


def base_dir() -> str:
    return os.environ.get("NWATCH_DIR", "/var/lib/n-watchdog")


def sessions_dir() -> str:
    return os.path.join(base_dir(), "sessions")


def etc_dir() -> str:
    return os.environ.get("NWATCH_ETC", "/etc/n-watchdog")


def cast_path(sid: str) -> str:
    return os.path.join(sessions_dir(), sid + ".cast")


def meta_path(sid: str) -> str:
    return os.path.join(sessions_dir(), sid + ".json")


_SID = re.compile(r"^[0-9]{8}-[0-9]{6}-[A-Za-z0-9._-]{1,32}-[0-9a-f]{4}$")


def valid_id(sid: str) -> bool:
    return bool(_SID.match(sid or ""))


def new_id(user: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", user)[:32] or "user"
    return time.strftime("%Y%m%d-%H%M%S", time.localtime()) + "-" + safe + "-" + uuid.uuid4().hex[:4]


# ───── настройки ─────

DEFAULTS: Dict[str, Any] = {"users": [], "fail": "closed", "banner": True, "keep_days": 30, "max_mb": 100,
                            "min_secs": 3, "short_keep_days": 1}


def load_config() -> Dict[str, Any]:
    cfg = dict(DEFAULTS)
    try:
        with open(os.path.join(etc_dir(), "config.json"), encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    if cfg["fail"] not in ("closed", "open"):
        cfg["fail"] = "closed"
    cfg["users"] = [u for u in cfg["users"] if isinstance(u, str)]
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    os.makedirs(etc_dir(), exist_ok=True)
    path = os.path.join(etc_dir(), "config.json")
    tmp = path + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({k: cfg.get(k, v) for k, v in DEFAULTS.items()}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


# ───── запись ─────

class Cast:
    """Запись одного сеанса. Файл виден только владельцу службы (root)."""

    def __init__(self, sid: str, header: Dict[str, Any], append: bool = False, cap_bytes: int = 0) -> None:
        os.makedirs(sessions_dir(), mode=0o700, exist_ok=True)
        self.sid = sid
        self.start = float(header.get("timestamp", time.time()))
        self.cap = cap_bytes
        self.written = 0
        self.truncated = False
        self.f = open(cast_path(sid), "a" if append else "w", encoding="utf-8", buffering=1)
        os.chmod(cast_path(sid), 0o600)
        if append:
            try:
                self.written = os.path.getsize(cast_path(sid))
            except OSError:
                pass
        else:
            self.f.write(json.dumps(header, ensure_ascii=False) + "\n")

    def event(self, kind: str, data: str, t: Optional[float] = None) -> float:
        if t is None:
            t = round(time.time() - self.start, 4)
        if self.cap and self.written > self.cap:
            self.truncated = True
            return t
        line = json.dumps([t, kind, data], ensure_ascii=False) + "\n"
        self.f.write(line)
        self.written += len(line)
        return t

    def close(self) -> None:
        try:
            self.f.close()
        except OSError:
            pass


class Decoder:
    """Склейка байтов в текст без потери символов на границах пакетов."""

    def __init__(self) -> None:
        self.d = codecs.getincrementaldecoder("utf-8")(errors="replace")

    def feed(self, raw: bytes) -> str:
        return self.d.decode(raw)


def write_meta(sid: str, meta: Dict[str, Any]) -> None:
    os.makedirs(sessions_dir(), mode=0o700, exist_ok=True)
    tmp = meta_path(sid) + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False)
    os.chmod(tmp, 0o600)
    os.replace(tmp, meta_path(sid))


def read_meta(sid: str) -> Optional[Dict[str, Any]]:
    try:
        with open(meta_path(sid), encoding="utf-8") as f:
            m = json.load(f)
        return m if isinstance(m, dict) else None
    except (OSError, ValueError):
        return None


def list_meta() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    try:
        names = os.listdir(sessions_dir())
    except OSError:
        return out
    for n in names:
        if n.endswith(".json"):
            m = read_meta(n[:-5])
            if m and m.get("id"):
                out.append(m)
    out.sort(key=lambda m: m.get("start", 0), reverse=True)
    return out


def read_cast(sid: str, tail_bytes: int = 0) -> Tuple[Dict[str, Any], List[Event]]:
    """Заголовок и события. tail_bytes > 0 — только хвост файла (последние байты)."""
    header: Dict[str, Any] = {}
    events: List[Event] = []
    path = cast_path(sid)
    with open(path, "rb") as f:
        head = f.readline()
        try:
            header = json.loads(head.decode("utf-8", "replace"))
        except ValueError:
            header = {}
        if tail_bytes:
            size = os.fstat(f.fileno()).st_size
            if size - f.tell() > tail_bytes:
                f.seek(size - tail_bytes)
                f.readline()                       # неполная строка
        for raw in f:
            try:
                ev = json.loads(raw.decode("utf-8", "replace"))
                events.append((float(ev[0]), str(ev[1]), str(ev[2])))
            except (ValueError, IndexError, TypeError):
                continue
    return header, events


def is_short(m: Dict[str, Any], min_secs: float, now: Optional[float] = None) -> bool:
    """Завершившийся сеанс короче min_secs секунд: проверки клиента (`true`, `uname`), мгновенные входы."""
    if m.get("active") or min_secs <= 0:
        return False
    return (m.get("end") or m.get("start", 0)) - m.get("start", 0) < min_secs


def visible(items: List[Dict[str, Any]], min_secs: float, show_short: bool = False) -> List[Dict[str, Any]]:
    """Идущие сеансы показываются всегда, короткие завершённые — только по запросу."""
    return list(items) if show_short else [m for m in items if not is_short(m, min_secs)]


def purge(days: int, short_days: int = 0, min_secs: float = 0) -> int:
    """Удалить записи старше days суток, а короткие (см. is_short) — старше short_days. Возвращает число сеансов."""
    if days <= 0:
        return 0
    now = time.time()
    limit = now - days * 86400
    short_limit = now - short_days * 86400 if short_days > 0 else None
    n = 0
    for m in list_meta():
        ended = m.get("end", m.get("start", 0))
        old = ended < limit or (short_limit is not None and is_short(m, min_secs) and ended < short_limit)
        if not m.get("active") and old:
            for p in (cast_path(m["id"]), meta_path(m["id"])):
                try:
                    os.unlink(p)
                except OSError:
                    pass
            n += 1
    return n


# ───── восстановление введённых команд ─────

_ESC = re.compile(r"\x1b(\[[0-9;?]*[ -/]*[@-~]|O.|.)", re.S)


class CmdTracker:
    """Собирает вводимые строки. Это приблизительно: bash дописывает историю и Tab сам,
    поэтому такая строка помечается как неточная (approx)."""

    def __init__(self) -> None:
        self.buf: List[str] = []
        self.approx = False

    def feed(self, data: str) -> List[Tuple[str, bool]]:
        out: List[Tuple[str, bool]] = []
        i = 0
        while i < len(data):
            ch = data[i]
            if ch == "\x1b":
                m = _ESC.match(data, i)
                self.approx = True
                i = m.end() if m else i + 1
                continue
            if ch in "\r\n":
                line = "".join(self.buf).strip()
                if line:
                    out.append((line, self.approx))
                self.buf, self.approx = [], False
            elif ch in "\x7f\b":
                if self.buf:
                    self.buf.pop()
            elif ch in "\x03\x15":
                self.buf = []
            elif ch == "\x17":
                while self.buf and self.buf[-1] == " ":
                    self.buf.pop()
                while self.buf and self.buf[-1] != " ":
                    self.buf.pop()
            elif ch == "\t":
                self.approx = True
            elif ch >= " ":
                self.buf.append(ch)
            i += 1
        return out


def commands(events: Iterable[Event]) -> List[Tuple[float, str, bool]]:
    tr = CmdTracker()
    out: List[Tuple[float, str, bool]] = []
    for t, k, d in events:
        if k == "i":
            for line, approx in tr.feed(d):
                out.append((t, line, approx))
    return out
