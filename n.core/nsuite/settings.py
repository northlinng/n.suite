"""`nsuite config`: общие настройки набора в /etc/n-suite/config.json (командой и через меню)."""
from __future__ import annotations

import os
import re
import sys
from typing import List

from nui import suite

from . import __version__

# ключ: (название, проверка, подсказка)
KEYS = {
    "domain": ("Домен", r"([A-Za-z0-9-]+\.)+[A-Za-z]{2,}", "например example.com"),
    "admin": ("Администратор", r"[a-z_][a-z0-9_-]{0,31}", "имя пользователя Linux"),
    "notify": ("Уведомления", r"on|off", "on или off: события набора для Сторожа"),
}

USAGE = """nsuite config                    меню (в терминале) или список
nsuite config get КЛЮЧ
sudo nsuite config set КЛЮЧ ЗНАЧЕНИЕ
sudo nsuite config unset КЛЮЧ
Ключи: """ + ", ".join(KEYS)


def put(key: str, value: str) -> None:
    """Записывает значение (пустое удаляет ключ). ValueError, если ключ или значение недопустимы."""
    if key not in KEYS:
        raise ValueError(f"Неизвестный ключ: {key} (есть: {', '.join(KEYS)})")
    title, rx, hint = KEYS[key]
    value = value.strip()
    if value and not re.fullmatch(rx, value):
        raise ValueError(f"{title}: ожидается {hint}")
    cfg = suite.config()
    if value:
        cfg[key] = value
    else:
        cfg.pop(key, None)
    suite.save_config(cfg)


def _show() -> None:
    cfg = suite.config()
    for key, (title, _rx, _hint) in KEYS.items():
        print(f"  {key:<8} {cfg.get(key) or ('on' if key == 'notify' else '—'):<24} {title}")


def _menu() -> int:
    from nui import term as ui
    ui.configure("suite", __version__, "общие настройки")
    status, idx = None, 0
    with ui.Term() as term:
        while True:
            cfg = suite.config()
            rows = [(k, f"{t}: {cfg.get(k) or ('on' if k == 'notify' else 'не задано')}", h) for k, (t, _r, h) in KEYS.items()]
            key = ui.menu(term, "Общие настройки", rows + [("q", "Выход", "")], selected=idx, status=status)
            if key in (None, "q"):
                return 0
            idx, status = list(KEYS).index(key), None
            if key == "notify":
                value = "on" if cfg.get(key) == "off" else "off"
            else:
                title, rx, hint = KEYS[key]
                value = ui.prompt_text(term, title, f"{title} (пусто: удалить)", cfg.get(key, ""), hint=hint, allow_empty=True,
                                       validator=lambda v, rx=rx, hint=hint: None if not v or re.fullmatch(rx, v) else f"Ожидается: {hint}")
                if value is None:
                    continue
            try:
                put(key, value)
                status = ("ok", "Сохранено.")
            except (OSError, ValueError) as exc:
                status = ("err", f"Не сохранено: {exc}. Нужен запуск через sudo?")


def main(argv: List[str]) -> int:
    if not argv:
        if sys.stdin.isatty() and sys.stdout.isatty():
            return _menu()
        _show()
        return 0
    cmd, rest = argv[0], argv[1:]
    try:
        if cmd == "list" and not rest:
            _show()
        elif cmd == "get" and len(rest) == 1 and rest[0] in KEYS:
            print(suite.config().get(rest[0], ""))
        elif cmd == "set" and len(rest) == 2:
            put(rest[0], rest[1])
        elif cmd == "unset" and len(rest) == 1:
            put(rest[0], "")
        else:
            print(USAGE, file=sys.stderr)
            return 2
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    except PermissionError:
        print(f"Нет прав на запись. Запустите: sudo nsuite config {' '.join(argv)}", file=sys.stderr)
        return 1
    return 0
