"""Просмотр сеанса: живая трансляция (зеркало) и воспроизведение записи в терминале владельца."""
from __future__ import annotations

import os
import select
import sys
import termios
import time
import tty
from typing import Any, Dict, List, Optional, Tuple

from nui.term import C, COLOR, clip, on, pad, st, vlen

from . import proto, store

REV, OFF = "\x1b[7m", "\x1b[0m"


def _size() -> Tuple[int, int]:
    try:
        s = os.get_terminal_size(1)
        return s.columns, s.lines
    except OSError:
        return 80, 24


def _clip(text: str, w: int) -> str:
    return text if len(text) <= w else text[: max(0, w - 1)] + "…"


def _bar(text: str, hints: List[Tuple[str, str]], w: int) -> str:
    """Строка состояния: левая часть (разделитель | делит сведения), справа плашки клавиш, как в доке n.ui."""
    if not COLOR:
        tail = "  " + "  ".join(f"{k} {lab}" for k, lab in hints) if hints else ""
        return REV + _clip(text.strip() + tail, w).ljust(w) + OFF
    badge = st(" n. ", C.black, C.badge, bold=True)
    parts = [x.strip() for x in text.split("|") if x.strip()]
    left = badge + " " + (st(parts[0], C.acc, bold=True) if parts else "")
    for x in parts[1:]:
        left += st("  \u00b7  ", C.faint) + st(x, C.text)
    right = "  ".join(st(f" {k} ", C.black, C.acc) + " " + st(lab, C.dim) for k, lab in hints)
    if right:
        right += " "
    room = w - vlen(right) - 1
    if vlen(left) > room:
        left = clip(left, max(room, 1))
    return on(C.panel, pad(left, max(room, 0) + 1) + right)


class _Screen:
    """Нижняя строка состояния; всё остальное окно отдано под чужой вывод (область прокрутки)."""

    def __init__(self) -> None:
        self.fd = 0
        self.old = termios.tcgetattr(0)
        self.w, self.h = _size()

    def __enter__(self) -> "_Screen":
        tty.setcbreak(0)
        sys.stdout.write(f"\x1b[?1049h\x1b[2J\x1b[H\x1b[1;{max(1, self.h - 1)}r")
        sys.stdout.flush()
        return self

    def __exit__(self, *exc: Any) -> None:
        sys.stdout.write("\x1b[?1000l\x1b[?1006l\x1b[?2004l\x1b[r\x1b[0m\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()
        termios.tcsetattr(0, termios.TCSADRAIN, self.old)

    def out(self, text: str) -> None:
        sys.stdout.write(text)

    def status(self, text: str, hints: Optional[List[Tuple[str, str]]] = None) -> None:
        """Нижняя панель в стиле n.ui: значок «n.», сведения о сеансе слева, клавиши справа."""
        self.w, self.h = _size()
        sys.stdout.write(f"\x1b7\x1b[{self.h};1H{_bar(text, hints or [], self.w)}\x1b8")
        sys.stdout.flush()


def _keys(data: bytes) -> List[str]:
    """Разбор нажатий в наблюдателе: одиночные клавиши; Esc отдельно от последовательностей стрелок и мыши."""
    if data == b"\x1b":
        return ["esc"]
    if data.startswith(b"\x1b"):
        return []
    return [c for c in data.decode("utf-8", "replace")]


def _readline(scr: _Screen, label: str) -> Optional[str]:
    """Однострочный ввод в строке состояния (Enter — готово, Esc — отмена)."""
    buf: List[str] = []
    while True:
        scr.status(f" {label}: {''.join(buf)}\u2588", [("Enter", "готово"), ("Esc", "отмена")])
        r, _, _ = select.select([0], [], [], 1.0)
        if not r:
            continue
        data = os.read(0, 64)
        if data == b"\x1b":
            return None
        if data.startswith(b"\x1b"):
            continue
        for ch in data.decode("utf-8", "replace"):
            if ch in "\r\n":
                return "".join(buf)
            if ch in "\x7f\b":
                if buf:
                    buf.pop()
            elif ch >= " ":
                buf.append(ch)


def mirror(sid: str) -> int:
    """Живая трансляция сеанса: сначала воспроизводится накопленное, затем идёт в реальном времени.
    q или Esc — выход, k — завершить сеанс, m — написать пользователю."""
    try:
        s = proto.connect(5)
    except OSError:
        print("Служба n-watchdog не запущена (sudo systemctl start n-watchdog).", file=sys.stderr)
        return 1
    proto.send(s, {"op": "watch", "id": sid})
    rd = proto.Reader(s)
    first = rd.next(10)
    if not first or not first.get("ok"):
        s.close()
        print((first or {}).get("error", "Служба не ответила."), file=sys.stderr)
        return 1
    meta: Dict[str, Any] = first.get("meta", {})
    rc, rr = int(meta.get("cols") or 0), int(meta.get("rows") or 0)
    who = f"{meta.get('user', '?')}@{meta.get('ip', '?')}"
    typed: List[str] = []
    note, note_until = "", 0.0
    ended = ""
    s.setblocking(False)

    def line() -> Tuple[str, List[Tuple[str, str]]]:
        w, _h = _size()
        base = f"{who}  {rc}x{rr}"
        if rc and (rc > w or rr > _h - 1):
            base += f" (у вас {w}x{_h - 1}: растяните окно)"
        mid = (note if note and time.time() < note_until else ("вводит: " + "".join(typed)[-40:] + "\u2588" if not ended else ended))
        return base + " | " + mid, ([("q", "выход")] if ended else [("q", "выход"), ("k", "завершить"), ("m", "написать")])

    with _Screen() as scr:
        scr.status(*line())
        while True:
            try:
                ready, _, _ = select.select([s, 0], [], [], 0.5)
            except InterruptedError:
                continue
            if s in ready:
                if not rd.fill():
                    ended = ended or "трансляция закрыта"
                for ev in rd.lines():
                    k = ev.get("e")
                    if k == "o":
                        scr.out(ev.get("d", ""))
                    elif k == "i":
                        typed.extend(ev.get("d", ""))
                        typed[:] = typed[-200:]
                    elif k == "p":
                        typed.extend("*" * len(ev.get("d", "")))
                    elif k == "m":
                        scr.out(f"\r\n\x1b[1;33m[{ev.get('d', '')}]\x1b[0m\r\n")
                    elif k == "r":
                        rc, rr = int(ev.get("c") or rc), int(ev.get("r") or rr)
                    elif k == "end":
                        ended = "сеанс завершён" + (f" (код {ev['code']})" if ev.get("code") is not None else "")
                sys.stdout.flush()
                scr.status(*line())
                if rd.eof:
                    ended = ended or "трансляция закрыта"
            if 0 in ready:
                for key in _keys(os.read(0, 64)):
                    if key in ("q", "Q", "esc", "\x03", "й"):
                        s.close()
                        return 0
                    if key in ("k", "K", "л") and not ended:
                        ans = _readline(scr, "Завершить сеанс? Введите да")
                        if ans and ans.strip().lower() in ("да", "yes", "y"):
                            r = proto.call({"op": "kill", "id": sid})
                            note, note_until = ("сеанс завершается" if r.get("ok") else r.get("error", "ошибка")), time.time() + 4
                    elif key in ("m", "M", "ь") and not ended:
                        text = _readline(scr, "Сообщение пользователю")
                        if text and text.strip():
                            r = proto.call({"op": "say", "id": sid, "text": text.strip()})
                            note, note_until = ("отправлено" if r.get("ok") else r.get("error", "ошибка")), time.time() + 4
                scr.status(*line())
    return 0


def replay(sid: str, speed: float = 1.0, max_gap: float = 2.0) -> int:
    """Воспроизвести запись. Паузы длиннее max_gap секунд сокращаются; q или Esc — выход, + и - меняют скорость."""
    try:
        header, events = store.read_cast(sid)
    except OSError:
        print("Запись не найдена.", file=sys.stderr)
        return 1
    nw = header.get("nwatch", {})
    who = f"{nw.get('user', '?')}@{nw.get('ip', '?')}"
    rc, rr = int(header.get("width") or 0), int(header.get("height") or 0)
    last = 0.0
    with _Screen() as scr:
        for t, k, d in events:
            gap = min(max(0.0, t - last), max_gap) / max(speed, 0.1)
            last = t
            end = time.time() + gap
            while True:
                left = end - time.time()
                if left <= 0:
                    break
                r, _, _ = select.select([0], [], [], min(left, 0.2))
                if r:
                    for key in _keys(os.read(0, 64)):
                        if key in ("q", "Q", "esc", "\x03", "й"):
                            return 0
                        if key == "+":
                            speed = min(speed * 2, 64)
                        elif key == "-":
                            speed = max(speed / 2, 0.25)
            if k == "o":
                scr.out(d)
            elif k == "m":
                scr.out(f"\r\n\x1b[1;33m[{d}]\x1b[0m\r\n")
            elif k == "r":
                c, _, r2 = d.partition("x")
                rc, rr = int(c or rc), int(r2 or rr)
            sys.stdout.flush()
            scr.status(f" запись {who}  {rc}x{rr} | x{speed:g}", [("+/-", "скорость"), ("q", "выход")])
        scr.status(" запись закончилась", [("любая клавиша", "выход")])
        select.select([0], [], [], 3600)
    return 0
