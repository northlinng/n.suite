"""Ключи SSH: кто может заходить на сервер. Просмотр, добавление, удаление, создание новой пары."""
from __future__ import annotations

import base64
import glob
import hashlib
import os
import pwd
import re
import secrets
import struct
from typing import Any, Dict, List, Optional

from . import config, ed25519
from .util import ApiError, need, opt

TYPES = ("ssh-ed25519", "ssh-rsa", "ecdsa-sha2-nistp256", "ecdsa-sha2-nistp384", "ecdsa-sha2-nistp521",
         "sk-ssh-ed25519@openssh.com", "sk-ecdsa-sha2-nistp256@openssh.com")
NOLOGIN = ("/usr/sbin/nologin", "/sbin/nologin", "/bin/false", "/usr/bin/false")


def _user(name: str):
    try:
        return pwd.getpwnam(name)
    except KeyError:
        raise ApiError("Нет такого пользователя.", 404)


def _path(u) -> str:
    return os.path.join(u.pw_dir, ".ssh", "authorized_keys")


def fingerprint(blob: bytes) -> str:
    return "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")


def parse_line(line: str) -> Optional[Dict[str, Any]]:
    """Строка authorized_keys -> описание ключа или None, если это не ключ."""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = line.split()
    for i, p in enumerate(parts):
        if p in TYPES:
            try:
                blob = base64.b64decode(parts[i + 1], validate=True)
                n = struct.unpack(">I", blob[:4])[0]
                if blob[4:4 + n].decode() != p:
                    return None
            except (IndexError, ValueError, UnicodeDecodeError, struct.error):
                return None
            return {"type": p, "options": " ".join(parts[:i]), "data": parts[i + 1], "comment": " ".join(parts[i + 2:]),
                    "fp": fingerprint(blob), "line": line}
    return None


def _read(u) -> List[str]:
    try:
        with open(_path(u), encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()
    except OSError:
        return []


def _write(u, lines: List[str]) -> None:
    d = os.path.join(u.pw_dir, ".ssh")
    os.makedirs(d, mode=0o700, exist_ok=True)
    p = _path(u)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))
    os.chmod(tmp, 0o600)
    for t in (d, tmp):
        try:
            os.chown(t, u.pw_uid, u.pw_gid)
        except OSError:
            pass
    os.replace(tmp, p)


def password_login_enabled() -> bool:
    """Пускает ли sshd по паролю (по умолчанию да). Берём первое найденное значение, как sshd."""
    files = sorted(glob.glob(config.R("/etc/ssh/sshd_config.d/*.conf"))) + [config.R("/etc/ssh/sshd_config")]
    for f in files:
        try:
            for ln in open(f, encoding="utf-8", errors="replace"):
                m = re.match(r"^\s*PasswordAuthentication\s+(\S+)", ln, re.I)
                if m:
                    return m.group(1).lower() != "no"
        except OSError:
            continue
    return True


def users(q: dict) -> Dict[str, Any]:
    out = []
    for p in pwd.getpwall():
        if p.pw_shell in NOLOGIN or not os.path.isdir(p.pw_dir):
            continue
        if p.pw_uid < 1000 and p.pw_name != "root":
            continue
        out.append({"name": p.pw_name, "keys": sum(1 for l in _read(p) if parse_line(l))})
    return {"users": out}


def list_keys(q: dict) -> Dict[str, Any]:
    u = _user(need(q, "name"))
    keys = [k for k in (parse_line(l) for l in _read(u)) if k]
    return {"path": _path(u), "password": password_login_enabled(),
            "keys": [{k2: v for k2, v in k.items() if k2 != "line"} for k in keys]}


def add(body: dict, ctx) -> Dict[str, Any]:
    u = _user(need(body, "name"))
    k = parse_line(str(need(body, "key")).replace("\r", " ").replace("\n", " "))
    if not k:
        raise ApiError("Это не публичный ключ SSH. Нужна одна строка из файла .pub: ssh-ed25519 AAAA… имя.")
    label = opt(body, "label", "").strip()[:60]
    if label:
        k["comment"] = label
    lines = _read(u)
    if any((parse_line(l) or {}).get("fp") == k["fp"] for l in lines):
        raise ApiError("Такой ключ уже добавлен.", 409)
    new = " ".join(x for x in (k["options"], k["type"], k["data"], k["comment"]) if x)
    _write(u, lines + [new])
    ctx.audit("ssh-key-add", f"{u.pw_name} {k['fp']}")
    return {"fp": k["fp"]}


def remove(body: dict, ctx) -> Dict[str, Any]:
    u = _user(need(body, "name"))
    fp = need(body, "fp")
    lines = _read(u)
    keep = [l for l in lines if (parse_line(l) or {}).get("fp") != fp]
    if len(keep) == len(lines):
        raise ApiError("Ключ не найден.", 404)
    left = sum(1 for l in keep if parse_line(l))
    if left == 0 and not password_login_enabled() and not body.get("force"):
        raise ApiError("Это последний ключ, а вход по паролю отключён: вы потеряете доступ к серверу. Сначала добавьте другой ключ.", 409)
    _write(u, keep)
    ctx.audit("ssh-key-remove", f"{u.pw_name} {fp}")
    return {"left": left}


def _s(b: bytes) -> bytes:
    return struct.pack(">I", len(b)) + b


def make_pair(comment: str):
    """Новая пара Ed25519: (приватный ключ OpenSSH, строка публичного ключа, отпечаток)."""
    seed = secrets.token_bytes(32)
    pub = ed25519.publickey(seed)
    blob = _s(b"ssh-ed25519") + _s(pub)
    chk = secrets.token_bytes(4)
    body = chk + chk + _s(b"ssh-ed25519") + _s(pub) + _s(seed + pub) + _s(comment.encode())
    body += bytes(range(1, (-len(body)) % 8 + 1))
    raw = b"openssh-key-v1\0" + _s(b"none") + _s(b"none") + _s(b"") + struct.pack(">I", 1) + _s(blob) + _s(body)
    b64 = base64.b64encode(raw).decode()
    priv = "-----BEGIN OPENSSH PRIVATE KEY-----\n" + "\n".join(b64[i:i + 70] for i in range(0, len(b64), 70)) + "\n-----END OPENSSH PRIVATE KEY-----\n"
    return priv, "ssh-ed25519 " + base64.b64encode(blob).decode() + " " + comment, fingerprint(blob)


def generate(body: dict, ctx) -> Dict[str, Any]:
    u = _user(need(body, "name"))
    comment = re.sub(r"[^\w.@\-]+", "-", opt(body, "label", "ключ-из-панели")).strip("-")[:40] or "key"
    priv, pub, fp = make_pair(comment)
    _write(u, _read(u) + [pub])
    ctx.audit("ssh-key-generate", f"{u.pw_name} {fp}")
    return {"private": priv, "public": pub, "fp": fp, "filename": "id_ed25519_" + comment}


GET = {"users": users, "list": list_keys}
POST = {"add": add, "remove": remove, "generate": generate}
