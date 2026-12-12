"""Набор n.suite: что установлено, версии, установка и обновление программ набора из панели."""
from __future__ import annotations

import os
import re
import shlex
import shutil
from typing import Any, Dict, List

from nui import suite

from . import shell
from .util import ApiError, need

_ID = re.compile(r"^[a-z]{2,12}$")


def _row(cid: str, c: Dict[str, Any], st) -> Dict[str, Any]:
    libs: Dict[str, str] = {}
    if st.installed and c.get("base"):
        for lib in c.get("requires", []):
            lc = suite.components().get(lib, {})
            if lc.get("kind") == "lib":
                libs[lc["title"]] = suite.pretty(suite._version_in(os.path.join(suite.R(c["base"]), "current", lc["pkg"])))
    return {"id": cid, "title": c["title"], "desc": c.get("desc", ""), "lib": c.get("kind") == "lib",
            "installed": st.installed, "version": suite.pretty(st.version) if st.version else "",
            "active": st.active, "services": st.services, "libs": libs,
            "commands": [x["name"] for x in c.get("commands", [])][:4]}


def listing(q: dict) -> Dict[str, Any]:
    states = suite.detect()
    rows = [_row(cid, c, states[cid]) for cid, c in suite.components().items()]
    return {"items": rows, "nsuite": bool(shutil.which("nsuite")),
            "domain": suite.config().get("domain", "")}


def run(body: dict, ctx) -> Dict[str, Any]:
    act = need(body, "action")
    comps = suite.components()
    ids: List[str] = [i for i in (body.get("ids") or []) if isinstance(i, str)]
    for i in ids:
        if not _ID.match(i) or i not in comps or comps[i].get("kind") == "lib":
            raise ApiError(f"Неизвестная программа: {i}")
    if act not in ("check", "update", "install") or (act == "install" and not ids):
        raise ApiError("Неизвестное действие или не выбраны программы.")
    if not shutil.which("nsuite"):
        raise ApiError("Менеджер nsuite не найден: установите набор через install.sh из репозитория.", 501)
    if act == "check":
        args = "update --dry-run"
    elif act == "update":
        args = "update -y"
    else:
        args = "install -y " + " ".join(shlex.quote(i) for i in ids)
    cmd = "nsuite " + args
    if act != "check" and shutil.which("systemd-run"):
        # отдельная служба: если обновляется сама панель, перезапуск не оборвёт установку
        cmd = f"systemd-run --quiet --wait --collect --pipe --unit=n-suite-job-{os.urandom(3).hex()} {cmd}"
    job = shell.start(cmd, "/", "nsuite " + act, timeout=3600)
    ctx.audit("suite", f"{act} {' '.join(ids)}".strip())
    return {"id": job.id}


GET = {"list": listing}
POST = {"run": run}
