"""Мастер настройки нового сервера: выбор программ и базовых параметров, сохранение и повтор ответов."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple

from nui import suite

from . import __label__, deps, installer

PRESETS = {
    "min": ("Минимальный", "пульт сервера и файловый менеджер", ["stk", "exp"]),
    "web": ("Веб-сервер", "пульт, файлы и веб-панель", ["stk", "exp", "panel"]),
    "all": ("Всё", "все программы набора", ["stk", "exp", "mail", "bots", "panel", "watchdog"]),
}

# ключ, название, пояснение
SERVER = [
    ("firewall", "Файрвол ufw", "включить; порт SSH открывается заранее"),
    ("fail2ban", "fail2ban", "защита SSH от подбора пароля"),
    ("autoupdates", "Автообновления", "обновления безопасности ставятся сами"),
    ("web_ports", "Порты 80 и 443", "открыть для сайтов (вместе с файрволом)"),
]

TEXT = [
    ("hostname", "Имя сервера", r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?", "латиница, цифры и дефис"),
    ("timezone", "Часовой пояс", r"[A-Za-z_]+(/[A-Za-z0-9_+-]+){0,2}", "например Europe/Vilnius"),
    ("domain", "Домен", r"([A-Za-z0-9-]+\.)+[A-Za-z]{2,}", "например example.com"),
    ("admin", "Администратор", r"[a-z_][a-z0-9_-]{0,31}", "имя пользователя Linux"),
    ("swap_gb", "Файл подкачки, ГБ", r"([1-9]|1[0-6])", "от 1 до 16; полезно при малой памяти"),
]


def apps() -> List[str]:
    return [k for k, v in suite.components().items() if v.get("kind") != "lib" and k != "core"]


def default_profile() -> Dict[str, Any]:
    return {"programs": list(PRESETS["min"][2]), "options": ["panel:local-only"], "install_deps": True,
            "server": {k: False for k, _t, _d in SERVER}, **{k: "" for k, *_ in TEXT}}


def validate(p: Dict[str, Any]) -> Dict[str, Any]:
    """Проверяет профиль (в том числе прочитанный из файла) и дополняет значениями по умолчанию."""
    if not isinstance(p, dict):
        raise ValueError("профиль должен быть объектом JSON")
    out = default_profile()
    unknown = set(p) - set(out)
    if unknown:
        raise ValueError(f"неизвестные поля: {', '.join(sorted(unknown))}")
    out.update(p)
    for key in ("programs", "options"):
        if not isinstance(out[key], list) or not all(isinstance(x, str) for x in out[key]):
            raise ValueError(f"{key}: нужен список строк")
    bad = [x for x in out["programs"] if x not in apps()]
    if bad:
        raise ValueError(f"неизвестные программы: {', '.join(bad)}")
    comps = suite.components()
    for o in out["options"]:
        who, _, name = o.partition(":")
        if name not in comps.get(who, {}).get("options", {}):
            raise ValueError(f"неизвестная опция: {o}")
    if not isinstance(out["install_deps"], bool):
        raise ValueError("install_deps: true или false")
    server = out["server"]
    keys = [k for k, _t, _d in SERVER]
    if not isinstance(server, dict) or set(server) - set(keys) or not all(isinstance(v, bool) for v in server.values()):
        raise ValueError(f"server: объект с полями true/false ({', '.join(keys)})")
    out["server"] = {k: server.get(k, False) for k in keys}
    for key, title, rx, hint in TEXT:
        v = str(out[key]).strip()
        if v and not re.fullmatch(rx, v):
            raise ValueError(f"{title}: недопустимое значение «{v}» ({hint})")
        out[key] = v
    return out


def ssh_ports() -> List[int]:
    """Порты SSH: из настроек sshd и из текущего подключения. Без них файрвол включать нельзя."""
    found: List[int] = []
    sshd = shutil.which("sshd") or "/usr/sbin/sshd"
    try:
        r = subprocess.run([sshd, "-T"], capture_output=True, text=True, timeout=10)
        found += [int(x) for x in re.findall(r"^port (\d+)$", r.stdout, re.M)]
    except (OSError, subprocess.SubprocessError):
        pass
    parts = os.environ.get("SSH_CONNECTION", "").split()
    if len(parts) == 4 and parts[3].isdigit():
        found.append(int(parts[3]))
    return sorted(set(found)) or [22]


Step = Tuple[str, List[List[str]]]


def server_steps(p: Dict[str, Any]) -> List[Step]:
    """Что будет сделано с сервером: (описание, команды). Файлы настроек пишутся отдельными командами."""
    s, steps = p["server"], []
    apt = ["apt-get", "install", "-y"]
    pk = [name for key, name in (("firewall", "ufw"), ("fail2ban", "fail2ban"),
                                 ("autoupdates", "unattended-upgrades")) if s[key]]
    if pk:
        steps.append((f"Установить пакеты: {', '.join(pk)}", [["apt-get", "update"], apt + pk]))
    if p["hostname"]:
        h = p["hostname"]
        steps.append((f"Имя сервера: {h}", [
            ["hostnamectl", "set-hostname", h],
            ["sh", "-c", 'grep -qw -- "$1" /etc/hosts || printf "127.0.1.1 %s\\n" "$1" >> /etc/hosts', "sh", h]]))
    if p["timezone"]:
        steps.append((f"Часовой пояс: {p['timezone']}", [["timedatectl", "set-timezone", p["timezone"]]]))
    if p["swap_gb"]:
        script = ('if [ -n "$(swapon --noheadings)" ] || [ -e /swapfile ]; then echo "  подкачка уже есть, пропуск"; exit 0; fi; '
                  'fallocate -l "$1"G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile && '
                  'echo "/swapfile none swap sw 0 0" >> /etc/fstab')
        steps.append((f"Файл подкачки: {p['swap_gb']} ГБ", [["sh", "-c", script, "sh", p["swap_gb"]]]))
    if s["firewall"]:
        ports = ssh_ports() + ([80, 443] if s["web_ports"] else [])
        steps.append((f"Файрвол: открыть {', '.join(map(str, ports))} и включить",
                      [["ufw", "allow", f"{n}/tcp"] for n in ports] + [["ufw", "--force", "enable"]]))
    if s["fail2ban"]:
        steps.append(("Запустить fail2ban", [["systemctl", "enable", "--now", "fail2ban"]]))
    if s["autoupdates"]:
        script = ('printf \'APT::Periodic::Update-Package-Lists "1";\\nAPT::Periodic::Unattended-Upgrade "1";\\n\' '
                  '> /etc/apt/apt.conf.d/20auto-upgrades')
        steps.append(("Включить автообновления безопасности", [["sh", "-c", script]]))
    return steps


def summary(p: Dict[str, Any]) -> List[str]:
    comps = suite.components()
    lines = ["Программы: " + (", ".join(comps[c]["title"] for c in p["programs"]) or "не выбраны")]
    for o in p["options"]:
        who, name = o.split(":", 1)
        if who in p["programs"]:
            lines.append(f"  {comps[who]['title']}: {comps[who]['options'][name]['title']}")
    lines.append("Зависимости: " + ("доустановить" if p["install_deps"] else "только обязательные"))
    lines += [title for title, _c in server_steps(p)]
    shared = ", ".join(f"{k}={p[k]}" for k in ("domain", "admin") if p[k])
    if shared:
        lines.append(f"Общий конфиг: {shared}")
    return lines


def apply(p: Dict[str, Any]) -> bool:
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    failed: List[str] = []
    for title, commands in server_steps(p):
        print(f"\n▸ {title}")
        for cmd in commands:
            try:
                ok = subprocess.run(cmd, env=env).returncode == 0
            except OSError as exc:
                print(f"  {exc}")
                ok = False
            if not ok:
                failed.append(title)
                break                       # остальные команды шага не выполняем (особенно ufw enable)
    shared = {k: p[k] for k in ("domain", "admin") if p[k]}
    if shared:
        suite.save_config({**suite.config(), **shared})
    ok = True
    if p["programs"]:
        ids = ["core"] + p["programs"]
        try:
            repo = installer.prepare(ids)
            plan = installer.make_plan(ids, p["options"], repo=repo)
        except installer.PlanError as exc:
            print(f"Ошибка: {exc}", file=sys.stderr)
            return False
        wanted = [d for d in deps.missing(p["programs"]) if d.required or (p["install_deps"] and d.default)]
        deps.apt_install([d.apt for d in wanted])
        ok = installer.run_plan(plan, repo=repo, yes=p["install_deps"])
    if failed:
        print("\nНе выполнено: " + "; ".join(failed), file=sys.stderr)
    return ok and not failed


def save_profile(p: Dict[str, Any], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=2)
        f.write("\n")


def wizard(p: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    from nui import term as ui
    ui.configure("suite", __label__, "настройка сервера")
    term = ui.Term()
    comps = suite.components()
    mark = lambda on: "[x]" if on else "[ ]"
    nav = [("n", "Далее", ""), ("b", "Назад", ""), ("q", "Выход без изменений", "")]
    step, idx, status = 0, 0, None
    with term:
        while True:
            if step == 0:
                items = [(str(i), v[0], v[1]) for i, v in enumerate(PRESETS.values(), 1)]
                items += [("4", "Свой набор", "отметить программы вручную"), ("q", "Выход без изменений", "")]
                k = ui.menu(term, "Шаг 1 из 4: набор", items)
                if k in (None, "q"):
                    return None
                if k != "4":
                    p["programs"] = list(list(PRESETS.values())[int(k) - 1][2])
                step, idx = 1, 0
                continue
            if step == 1:
                rows = [("p:" + c, f"{mark(c in p['programs'])} {comps[c]['title']}", comps[c]["desc"]) for c in apps()]
                for c in p["programs"]:
                    for name, o in comps[c].get("options", {}).items():
                        oid = f"{c}:{name}"
                        rows.append(("o:" + oid, f"{mark(oid in p['options'])} {comps[c]['title']}: {name}", o["title"]))
                rows.append(("d", f"{mark(p['install_deps'])} Доустановить зависимости", "nginx, ffmpeg и другое нужное программам"))
                title = "Шаг 2 из 4: программы"
            elif step == 2:
                rows = [("s:" + k, f"{mark(p['server'][k])} {t}", d) for k, t, d in SERVER]
                rows += [("t:" + k, f"{t}: {p[k] or 'не менять'}", h) for k, t, _r, h in TEXT]
                title = "Шаг 3 из 4: сервер"
            else:
                rows = [("go", "Установить", "выполнить всё перечисленное"),
                        ("save", "Сохранить ответы в файл", "чтобы повторить на другом сервере"),
                        ("b", "Назад", ""), ("q", "Выход без изменений", "")]
                k = ui.menu(term, "Шаг 4 из 4: проверка", rows, subtitle=summary(p), status=status)
                status = None
                if k == "q":
                    return None
                if k in (None, "b"):
                    step, idx = 2, 0
                elif k == "go":
                    return p
                elif k == "save":
                    path = ui.prompt_text(term, "Сохранить", "Путь к файлу", "/root/nsuite-setup.json")
                    if path:
                        try:
                            save_profile(p, path)
                            status = ("ok", f"Сохранено: {path}")
                        except OSError as exc:
                            status = ("err", str(exc))
                continue
            rows += nav
            k = ui.menu(term, title, rows, selected=idx,
                        hints=[("Enter", "отметить/изменить"), ("N", "далее"), ("B", "назад")])
            if k == "q":
                return None
            if k in (None, "b"):
                step, idx = step - 1, 0
                continue
            if k == "n":
                step, idx = step + 1, 0
                continue
            idx = [r[0] for r in rows].index(k)
            kind, _, value = k.partition(":")
            if kind in ("p", "o"):
                target = p["programs" if kind == "p" else "options"]
                target.remove(value) if value in target else target.append(value)
            elif kind == "d":
                p["install_deps"] = not p["install_deps"]
            elif kind == "s":
                p["server"][value] = not p["server"][value]
            elif kind == "t":
                _k, label, rx, hint = next(t for t in TEXT if t[0] == value)
                check = lambda v, rx=rx, hint=hint: None if not v or re.fullmatch(rx, v) else f"Ожидается: {hint}"
                v = ui.prompt_text(term, label, f"{label} (пусто: не менять)", p[value],
                                   validator=check, hint=hint, allow_empty=True)
                if v is not None:
                    p[value] = v


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(prog="nsuite setup")
    ap.add_argument("--config", help="файл с сохранёнными ответами")
    ap.add_argument("-y", "--yes", action="store_true", help="не спрашивать подтверждение")
    ap.add_argument("--dry-run", action="store_true", help="только показать план")
    try:
        a = ap.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    try:
        if a.config:
            with open(a.config, encoding="utf-8") as f:
                p = validate(json.load(f))
        elif sys.stdin.isatty() and sys.stdout.isatty():
            p = wizard(default_profile())
            if p is None:
                return 0
            p = validate(p)
            a.yes = True                    # подтверждение уже дано на последнем шаге
        else:
            print("Без терминала нужен файл ответов: nsuite setup --config ФАЙЛ -y", file=sys.stderr)
            return 2
    except (OSError, ValueError) as exc:
        print(f"Ошибка профиля: {exc}", file=sys.stderr)
        return 2
    print("План:")
    for line in summary(p):
        print(f"  {line}")
    if a.dry_run:
        return 0
    if os.geteuid() != 0:
        print("\nНужен root: sudo nsuite setup", file=sys.stderr)
        return 1
    if not a.yes:
        try:
            if input("\nПродолжить? [y/N] ").strip().lower() not in ("y", "yes", "д", "да"):
                return 1
        except EOFError:
            return 1
    ok = apply(p)
    print("\nГотово." if ok else "\nНе всё удалось, см. сообщения выше.")
    return 0 if ok else 1
