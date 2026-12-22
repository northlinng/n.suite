"""Интерфейс n.watchdog: кто сейчас на сервере и что делает."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from nui import term as ui
from nui.term import Act, C, Col, Term, confirm, list_view, menu, message, pager, prompt_text

from . import PRODUCT, __label__, cli, live, proto, store

Row = Dict[str, Any]


SHOW_SHORT = [False]


def _toggle_short(term: Term, r: Optional[Row]) -> Any:
    SHOW_SHORT[0] = not SHOW_SHORT[0]
    message(term, "Короткие сеансы", ["Показываются и совсем короткие сеансы (проверки клиента, мгновенные входы)." if SHOW_SHORT[0] else "Короткие сеансы скрыты."], kind="info")
    return None


def _rows() -> List[Row]:
    now = time.time()
    rows = []
    for m in cli.fetch(True, SHOW_SHORT[0]):
        running = cli.state_of(m) == "идёт"
        idle = now - m["last"] if running and m.get("last") else 0
        dur = (m.get("end") or now) - m.get("start", now)
        rows.append(dict(m, ip=(m.get("ip") or "локально"), dot=("●" if running else "○"), st=cli.state_of(m), dur=cli.fmt_dur(dur),
                         since=time.strftime("%d.%m %H:%M", time.localtime(m.get("start", now))),
                         idle=(cli.fmt_dur(idle) if running else ""), run=running,
                         what=(m.get("last_cmd") or m.get("cmd") or "")))
    return rows


def _color(r: Row):
    return C.ok if r["run"] else C.dim


def _need_live(term: Term, r: Optional[Row]) -> bool:
    if r and r["run"]:
        return True
    message(term, "Сеанс не идёт", ["Это действие работает только для идущего сеанса."], kind="warn")
    return False


def _watch(term: Term, r: Optional[Row]) -> Any:
    if not r:
        return None
    with term.suspended(wait=False):
        if r["run"]:
            live.mirror(r["id"])
        else:
            live.replay(r["id"])


def _replay(term: Term, r: Optional[Row]) -> Any:
    if r:
        with term.suspended(wait=False):
            live.replay(r["id"])


def _cmds(term: Term, r: Optional[Row]) -> Any:
    if not r:
        return None
    try:
        header, events = store.read_cast(r["id"])
    except OSError:
        message(term, "Нет записи", ["Файл записи не найден."], kind="err")
        return None
    ts = float(header.get("timestamp", 0))
    lines = [f"{time.strftime('%H:%M:%S', time.localtime(ts + t))}  {'≈ ' if ap else '  '}{line}" for t, line, ap in store.commands(events)]
    lines = lines or ["Команд пока не было."]
    pager(term, f"Команды: {r['user']}", ["≈ — строка собрана приблизительно (история, Tab). Точная картина: живой просмотр или запись.", ""] + lines,
          start_bottom=True)
    return None


def _kill(term: Term, r: Optional[Row]) -> Any:
    if not r or not _need_live(term, r):
        return None
    if confirm(term, [f"Завершить сеанс {r['user']}@{r['ip']}?", "Его терминал будет закрыт, несохранённая работа пропадёт."], danger=True, yes="Завершить"):
        res = proto.call({"op": "kill", "id": r["id"]})
        message(term, "Готово" if res.get("ok") else "Ошибка", ["Сеанс завершается." if res.get("ok") else res.get("error", "")],
                kind="ok" if res.get("ok") else "err")
    return None


def _say(term: Term, r: Optional[Row]) -> Any:
    if not r or not _need_live(term, r):
        return None
    text = prompt_text(term, "Сообщение пользователю", f"Текст для {r['user']} (появится в его терминале)")
    if text and text.strip():
        res = proto.call({"op": "say", "id": r["id"], "text": text.strip()})
        message(term, "Готово" if res.get("ok") else "Ошибка", ["Отправлено." if res.get("ok") else res.get("error", "")],
                kind="ok" if res.get("ok") else "err")
    return None


def _users(term: Term, r: Optional[Row]) -> Any:
    while True:
        cfg = store.load_config()
        items = [("+", "Следить за новым пользователем", "его входы по SSH будут записываться")]
        items += [(u, u, "перестать следить") for u in cfg["users"]]
        c = menu(term, "За кем следим", items, subtitle=["Выберите пользователя, чтобы убрать его из списка."], width=70)
        if not c:
            return None
        if c == "+":
            name = prompt_text(term, "Следить за пользователем", "Имя пользователя в системе")
            if name:
                rc = cli.cmd_users(["add", name.strip()])
                if rc:
                    message(term, "Не получилось", ["Подробности выше в терминале или в журнале sshd."], kind="err")
        elif confirm(term, [f"Перестать следить за {c}?", "Новые входы пойдут без записи."], yes="Убрать"):
            cli.cmd_users(["remove", c])


def run() -> int:
    ui.configure(PRODUCT, __label__, "контроль сеансов")
    try:
        term = Term()
    except ui.NotInteractive:
        print(f"{PRODUCT} работает только в интерактивном терминале.")
        return 1
    cols = [Col("", "dot", 2, color=_color), Col("Пользователь", "user", 14), Col("Адрес", "ip", 16), Col("С", "since", 12),
            Col("Длится", "dur", 9), Col("Простой", "idle", 8), Col("Сейчас / последняя команда", "what", compact=False)]
    acts = [Act("k", "Завершить", _kill), Act("m", "Написать", _say), Act("c", "Команды", _cmds),
            Act("r", "Запись", _replay), Act("u", "За кем следим", _users, needs_row=False),
            Act("s", "Короткие", _toggle_short, needs_row=False)]

    def info() -> List[str]:
        cfg = store.load_config()
        return [f"Под наблюдением: {', '.join(cfg['users']) or 'никто (клавиша U)'}"]

    with term:
        list_view(term, "Сеансы", cols, _rows, acts, empty="Сеансов пока нет. Добавьте пользователя клавишей U: его новые входы будут записываться.",
                  refresh=2, info=info, on_enter=_watch, sel_hint="смотреть",
                  card=lambda r: (f"{r['dot']} {r['user']}@{r['ip']}", f"{r['st']} · {r['dur']} · {r['what'][:40]}", C.text))
    return 0
