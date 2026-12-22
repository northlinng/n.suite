"""Оповещения панели: важные события уходят в общую очередь набора, а n.bots (Сторож) доставляет их в Telegram."""
from __future__ import annotations

import json
import os
import threading
import time
from typing import Any, Dict, List

from . import config

try:
    from nui import events
except ImportError:  # pragma: no cover
    events = None

SOURCE = "n.panel"
LABELS = {
    "panel-account-add": "Добавлена учётная запись панели",
    "panel-account-delete": "Удалена учётная запись панели",
    "panel-key-add": "Добавлен ключ входа в панель",
    "panel-key-delete": "Удалён ключ входа в панель",
    "panel-password": "Изменён пароль учётной записи панели",
    "ssh-key-add": "Добавлен ключ SSH",
    "ssh-key-generate": "Создан новый ключ SSH",
    "ssh-key-remove": "Удалён ключ SSH",
    "ssh-keys": "Изменён список ключей SSH",
    "user-create": "Создан пользователь сервера",
    "user-delete": "Удалён пользователь сервера",
    "user-passwd": "Изменён пароль пользователя сервера",
    "watch": "Управление наблюдением за сеансами пользователей",
    "suite": "Установка или обновление программ n.suite",
    "power": "Перезагрузка или выключение сервера",
    "ufw": "Изменён файрвол",
}
_lock = threading.Lock()
_fails: Dict[str, List[float]] = {}


def enabled() -> bool:
    return events is not None and bool(config.load().get("alerts", True))


def _known_path() -> str:
    return os.path.join(config.data_dir(), "known_ips.json")


def _new_ip(user: str, ip: str) -> bool:
    """True, если пользователь входит с этого адреса впервые (самый первый вход только запоминается)."""
    with _lock:
        try:
            with open(_known_path(), encoding="utf-8") as f:
                known = json.load(f)
        except (OSError, ValueError):
            known = {}
        seen = known.get(user)
        if seen is not None and ip in seen:
            return False
        known[user] = (seen or []) + [ip]
        os.makedirs(config.data_dir(), mode=0o700, exist_ok=True)
        tmp = _known_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(known, f)
        os.replace(tmp, _known_path())
        return seen is not None


def notify(user: str, ip: str, action: str, detail: str = "") -> None:
    """Вызывается из журнала действий. Никогда не бросает исключений."""
    try:
        if not enabled():
            return
        if action == "login":
            if _new_ip(user, ip):
                events.emit(SOURCE, f"Вход в панель: {user} с нового адреса {ip}. Если это не вы, смените ключи и пароли.", "warn", key="newip-" + user + ip)
        elif action == "login-failed":
            now = time.time()
            with _lock:
                lst = [t for t in _fails.get(ip, []) if now - t < 600] + [now]
                _fails[ip] = lst
            if len(lst) >= 3:
                events.emit(SOURCE, f"Неудачные попытки входа в панель с адреса {ip}: {len(lst)} за 10 минут.", "warn", key="fail-" + ip, every=1800)
        elif action in LABELS:
            tail = f": {detail}" if detail else ""
            events.emit(SOURCE, f"{LABELS[action]}{tail} ({user or 'система'}, {ip}).", "warn" if action in ("power", "ufw") else "info", key=action + detail, every=60)
    except Exception:
        pass


def status(q: dict) -> Dict[str, Any]:
    if events is None:
        return {"available": False, "enabled": False, "history": []}
    return {"available": True, "enabled": enabled(), "queue": events.queue_size(),
            "history": [{"ts": e.get("ts"), "source": e.get("source"), "text": e.get("text"), "level": e.get("level"), "sent": e.get("sent")} for e in events.history(12)]}


def test(body: dict, ctx) -> Dict[str, Any]:
    if events is None:
        from .util import ApiError
        raise ApiError("Общая очередь оповещений n.suite не найдена.", 501)
    events.emit(SOURCE, "Проверка связи: если вы видите это сообщение, оповещения из панели работают.", "info")
    return {"ok": True}


GET = {"status": status}
POST = {"test": test}
