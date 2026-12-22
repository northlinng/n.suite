"""Командная строка n.watchdog."""
from __future__ import annotations

import os
import pwd
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

from nui.term import C, COLOR, kv, st

from . import PRODUCT, __label__, proto, store

HELP = f"""{PRODUCT} {__label__}: контроль за терминальными сеансами пользователей сервера

  nwatch                    интерфейс: кто сейчас на сервере, живой просмотр, завершить, написать
  nwatch ls [-a]            идущие сеансы (-a: и завершённые, и совсем короткие)
  nwatch live [ID|ИМЯ]      смотреть сеанс в реальном времени (q выход, k завершить, m написать)
  nwatch replay ID [-s N]   воспроизвести запись (N: скорость, по умолчанию 1)
  nwatch cmds ID            введённые команды с временем
  nwatch kill ID            завершить сеанс
  nwatch say ID ТЕКСТ       показать пользователю сообщение в его терминале
  nwatch users              за кем следим
  nwatch users add ИМЯ      начать следить за пользователем (после этого он входит только через запись)
  nwatch users remove ИМЯ   перестать следить
  nwatch setup              применить настройки к sshd (после users add/remove выполняется само)
  nwatch status             состояние службы и настроек
  nwatch --version          версия

Смотреть и управлять может только root: sudo nwatch
Записи лежат в /var/lib/n-watchdog/sessions и хранятся {store.DEFAULTS['keep_days']} дней (настройка keep_days в /etc/n-watchdog/config.json).
"""

SSHD_FILE = os.environ.get("NWATCH_SSHD", "/etc/ssh/sshd_config.d/50-n-watchdog.conf")
LAUNCHER = os.environ.get("NWATCH_BIN", "/usr/local/bin/nwatch")


def selftest() -> int:
    import tempfile
    cmds = store.commands([(1.0, "i", "ls -la\r"), (2.0, "i", "cd /etc\x7f\x7fvar\r"), (3.0, "p", "***"),
                           (4.0, "i", "sud\x1b[A\r")])
    assert [c[1] for c in cmds] == ["ls -la", "cd /evar", "sud"], cmds
    with tempfile.TemporaryDirectory() as d:
        os.environ["NWATCH_DIR"] = d
        sid = store.new_id("tester")
        c = store.Cast(sid, {"version": 2, "timestamp": time.time()})
        c.event("o", "привет")
        c.close()
        _h, ev = store.read_cast(sid)
        assert ev and ev[0][2] == "привет"
    print(f"{PRODUCT}: самопроверка пройдена")
    return 0


# ───── вспомогательное ─────

def fmt_dur(sec: float) -> str:
    sec = int(max(0, sec))
    if sec >= 3600:
        return f"{sec // 3600}ч {sec % 3600 // 60:02d}м"
    if sec >= 60:
        return f"{sec // 60}м {sec % 60:02d}с"
    return f"{sec}с"


def state_of(m: Dict[str, Any]) -> str:
    if m.get("active") and m.get("connected", True) and m.get("state") != "waiting":
        return "идёт"
    if m.get("state") == "waiting" or (m.get("active") and not m.get("connected", True)):
        return "нет связи"
    return {"ended": "завершён", "lost": "оборван"}.get(m.get("state", ""), "завершён")


def fetch(all_: bool = True, short: bool = False) -> List[Dict[str, Any]]:
    """all_ — и завершённые сеансы; short — и совсем короткие (меньше min_secs: проверки клиента вроде `true`)."""
    r = proto.call({"op": "ls", "all": short})
    if r.get("ok"):
        items = r["items"]
    else:
        items = store.visible(store.list_meta(), float(store.load_config().get("min_secs", 3)), short)
    return [m for m in items if all_ or m.get("state") not in ("ended", "lost") and m.get("active")]


def pick(ref: str) -> Optional[str]:
    """ID по полному id, окончанию или имени пользователя (берётся самый свежий идущий сеанс)."""
    items = fetch(True, True)
    for m in items:
        if m["id"] == ref:
            return ref
    cand = [m for m in items if m["id"].endswith(ref) or m.get("user") == ref]
    cand.sort(key=lambda m: (not m.get("active"), -m.get("start", 0)))
    return cand[0]["id"] if cand else None


def need_root() -> bool:
    if os.geteuid() != 0 and "NWATCH_SOCK" not in os.environ:
        print("Нужны права root: sudo nwatch", file=sys.stderr)
        return False
    return True


# ───── sshd ─────

def _sshd_service() -> str:
    for name in ("ssh", "sshd"):
        r = subprocess.run(["systemctl", "list-unit-files", name + ".service"], capture_output=True, text=True)
        if name + ".service" in r.stdout:
            return name
    return "ssh"


def render_sshd(users: List[str]) -> str:
    if not users:
        return "# n.watchdog: за пользователями никто не следит (nwatch users add ИМЯ)\n"
    return ("# Создано n.watchdog. Не правьте вручную: nwatch users add|remove ИМЯ\n"
            f"Match User {','.join(users)}\n"
            f"    ForceCommand {LAUNCHER} rec\n")


def apply_sshd(users: List[str]) -> int:
    new = render_sshd(users)
    old = None
    try:
        with open(SSHD_FILE, encoding="utf-8") as f:
            old = f.read()
    except OSError:
        pass
    if old == new:
        return 0
    main_cfg = "/etc/ssh/sshd_config"
    if not os.environ.get("NWATCH_SKIP_SSHD") and os.path.exists(main_cfg):
        with open(main_cfg, encoding="utf-8", errors="replace") as f:
            if not re.search(r"^\s*Include\s+.*sshd_config\.d", f.read(), re.M | re.I):
                print("В /etc/ssh/sshd_config нет строки «Include /etc/ssh/sshd_config.d/*.conf»: настройки n.watchdog не подхватятся. "
                      "Добавьте её в начало файла и повторите.", file=sys.stderr)
                return 1
    os.makedirs(os.path.dirname(SSHD_FILE), exist_ok=True)
    with open(SSHD_FILE + ".new", "w", encoding="utf-8") as f:
        f.write(new)
    os.replace(SSHD_FILE + ".new", SSHD_FILE)
    if os.environ.get("NWATCH_SKIP_SSHD"):
        return 0
    sshd = shutil.which("sshd") or "/usr/sbin/sshd"
    if os.path.exists(sshd):
        r = subprocess.run([sshd, "-t"], capture_output=True, text=True)
        if r.returncode != 0:
            # не оставляем сломанный конфиг: sshd с ним не перезапустится
            if old is None:
                os.unlink(SSHD_FILE)
            else:
                with open(SSHD_FILE, "w", encoding="utf-8") as f:
                    f.write(old)
            print("sshd не принял настройки, всё возвращено как было:\n" + r.stderr.strip(), file=sys.stderr)
            return 1
    r = subprocess.run(["systemctl", "reload", _sshd_service()], capture_output=True, text=True)
    if r.returncode != 0:
        print("Не удалось перечитать настройки sshd: " + r.stderr.strip(), file=sys.stderr)
        return 1
    return 0


def check_effective(users: List[str]) -> List[str]:
    """Пользователи, для которых ForceCommand на самом деле не действует (например, мешает другая настройка)."""
    sshd = shutil.which("sshd") or "/usr/sbin/sshd"
    bad: List[str] = []
    if not os.path.exists(sshd):
        return bad
    for u in users:
        r = subprocess.run([sshd, "-T", "-C", f"user={u},host=localhost,addr=127.0.0.1"], capture_output=True, text=True)
        m = re.search(r"^forcecommand (.*)$", r.stdout, re.M)
        if not m or "rec" not in m.group(1):
            bad.append(u)
    return bad


def cmd_users(args: List[str]) -> int:
    cfg = store.load_config()
    if not args:
        for u in cfg["users"]:
            print(u)
        if not cfg["users"]:
            print("Пока ни за кем не следим: sudo nwatch users add ИМЯ", file=sys.stderr)
        return 0
    if not need_root():
        return 1
    op, names = args[0], args[1:]
    if op not in ("add", "remove") or not names:
        print("Использование: nwatch users add|remove ИМЯ [ИМЯ...]", file=sys.stderr)
        return 2
    for n in names:
        if op == "add":
            if not re.match(r"^[a-z_][a-z0-9_.-]{0,31}$", n):
                print(f"Некорректное имя: {n}", file=sys.stderr)
                return 2
            if n == "root":
                print("За root следить нельзя: он может отключить запись, а ошибка в настройке лишит вас входа.", file=sys.stderr)
                return 2
            try:
                pwd.getpwnam(n)
            except KeyError:
                print(f"Пользователя {n} в системе нет.", file=sys.stderr)
                return 2
            if n not in cfg["users"]:
                cfg["users"].append(n)
        elif n in cfg["users"]:
            cfg["users"].remove(n)
    store.save_config(cfg)
    rc = apply_sshd(cfg["users"])
    if rc == 0:
        bad = check_effective(cfg["users"]) if cfg["users"] else []
        if bad:
            print("Внимание: для " + ", ".join(bad) + " sshd не применил ForceCommand. Проверьте: sudo sshd -T -C user=ИМЯ,host=x,addr=1.1.1.1 | grep -i forcecommand", file=sys.stderr)
            return 1
        print("Следим за: " + (", ".join(cfg["users"]) or "никем") + ". Уже открытые сеансы не записываются, новые входы пойдут через запись.")
    return rc


def cmd_status() -> int:
    cfg = store.load_config()
    r = proto.call({"op": "status"})
    print(st(f" {PRODUCT} ", C.black, C.badge, bold=True) + " " + st(__label__, C.dim))
    print()
    if r.get("ok"):
        print(" " + st("●", C.ok) + " " + kv("служба", f"работает {fmt_dur(r['uptime'])}, идущих сеансов: {r['active']}", 22))
    else:
        print(" " + st("○", C.bad) + " " + kv("служба", st(r.get("error", "не работает"), C.bad), 22))
    print("   " + kv("следим за", ", ".join(cfg["users"]) or "никем", 22))
    print("   " + kv("короткие сеансы", f"до {cfg['min_secs']} с скрыты, стираются через {cfg['short_keep_days']} дн.", 22))
    print("   " + kv("если службы нет", "не пускать" if cfg["fail"] == "closed" else "пускать без записи", 22))
    print("   " + kv("хранить", f"{cfg['keep_days']} дн.", 22))
    print("   " + kv("предупреждение", "да" if cfg["banner"] else "нет", 22))
    return 0


def cmd_ls(args: List[str]) -> int:
    items = fetch("-a" in args, "-a" in args)
    if not items:
        print(st("Сеансов нет." if "-a" in args else "Сейчас никто из наблюдаемых не подключён (nwatch ls -a: все записи).", C.dim))
        return 0
    print(st(("  " if COLOR else "") + f"{'ID':40} {'ПОЛЬЗОВАТЕЛЬ':14} {'АДРЕС':16} {'СОСТОЯНИЕ':10} {'ДЛИТЕЛЬНОСТЬ':12} КОМАНД", C.dim))
    now = time.time()
    for m in items:
        dur = (m.get("end") or now) - m.get("start", now)
        run = state_of(m) == "идёт"
        dot = st("●", C.ok) if run else st("○", C.faint)
        row = f"{m['id']:40} {m.get('user', ''):14} {m.get('ip', ''):16} {state_of(m):10} {fmt_dur(dur):12} {m.get('ncmds', 0)}"
        print((f"{dot} " if COLOR else "") + (st(row, C.text) if run else st(row, C.dim)))
    return 0


def cmd_cmds(sid: str) -> int:
    try:
        header, events = store.read_cast(sid)
    except OSError:
        print("Запись не найдена.", file=sys.stderr)
        return 1
    ts = float(header.get("timestamp", 0))
    for t, line, approx in store.commands(events):
        print(f"{time.strftime('%H:%M:%S', time.localtime(ts + t))}  {'≈ ' if approx else ''}{line}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    a0 = argv[0] if argv else ""
    if a0 in ("-h", "--help", "help"):
        print(HELP)
        return 0
    if a0 in ("-V", "--version", "version"):
        print(f"{PRODUCT} {__label__}")
        return 0
    if a0 == "--selftest":
        return selftest()
    if a0 == "rec":                      # вызывает sshd от имени пользователя
        from . import rec
        return rec.run()
    if a0 == "serve":
        if os.geteuid() != 0 and "NWATCH_SOCK" not in os.environ:
            print("Служба запускается от root.", file=sys.stderr)
            return 1
        from . import daemon
        return daemon.serve()
    if a0 == "status":
        return cmd_status()
    if a0 == "users":
        return cmd_users(argv[1:])
    if a0 == "setup":
        if not need_root():
            return 1
        cfg = store.load_config()
        return apply_sshd(cfg["users"])
    if a0 in ("ls", "list"):
        return cmd_ls(argv[1:])
    if a0 in ("live", "kill", "say", "cmds", "replay"):
        if not need_root():
            return 1
        rest = argv[1:]
        if a0 == "replay":
            speed = 1.0
            if "-s" in rest:
                i = rest.index("-s")
                try:
                    speed = float(rest[i + 1])
                except (IndexError, ValueError):
                    print("После -s нужно число.", file=sys.stderr)
                    return 2
                del rest[i:i + 2]
        if a0 == "live" and not rest:
            idle = [m for m in fetch(False)]
            if len(idle) != 1:
                print("Идущих сеансов: %d. Укажите ID или имя: nwatch live ИМЯ (список: nwatch ls)." % len(idle), file=sys.stderr)
                return 2
            rest = [idle[0]["id"]]
        if not rest:
            print("Нужен ID сеанса или имя пользователя (список: nwatch ls -a).", file=sys.stderr)
            return 2
        sid = pick(rest[0]) if a0 != "replay" else (pick(rest[0]) or rest[0])
        if not sid:
            print("Такого сеанса нет (список: nwatch ls -a).", file=sys.stderr)
            return 1
        if a0 == "live":
            from . import live
            return live.mirror(sid)
        if a0 == "replay":
            from . import live
            return live.replay(sid, speed)
        if a0 == "cmds":
            return cmd_cmds(sid)
        if a0 == "kill":
            r = proto.call({"op": "kill", "id": sid})
            print("Сеанс завершается." if r.get("ok") else r.get("error", "Ошибка."))
            return 0 if r.get("ok") else 1
        text = " ".join(rest[1:]).strip()
        if not text:
            print("Использование: nwatch say ID ТЕКСТ", file=sys.stderr)
            return 2
        r = proto.call({"op": "say", "id": sid, "text": text})
        print("Отправлено." if r.get("ok") else r.get("error", "Ошибка."))
        return 0 if r.get("ok") else 1
    if a0:
        print(f"Неизвестная команда: {a0}\n\n{HELP}", file=sys.stderr)
        return 2
    if not need_root():
        return 1
    from .app import run
    return run()
