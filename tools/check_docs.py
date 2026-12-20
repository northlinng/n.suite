#!/usr/bin/env python3
"""Проверка документации: относительные ссылки в *.md ведут на существующие файлы,
таблицы версий в README совпадают с исходниками."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "n.ui"))
from nui import suite  # noqa: E402


def main() -> int:
    bad = []
    for path in glob.glob(os.path.join(ROOT, "**", "*.md"), recursive=True):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for m in re.finditer(r"\]\((?!https?:|mailto:|#)([^)#\s]+)", text):
            target = os.path.normpath(os.path.join(os.path.dirname(path), m.group(1)))
            if not os.path.exists(target):
                bad.append(f"{os.path.relpath(path, ROOT)}: битая ссылка {m.group(1)}")
    titles = {"proxy": "n.proxy", "ui": "n.ui", "core": "n.core", "exp": "n.exp",
              "panel": "n.panel", "stk": "n.stk", "mail": "n.mail", "bots": "n.bots", "watchdog": "n.watchdog"}
    for readme in ("README.md",):    # в README.ru.md таблицы версий нет
        with open(os.path.join(ROOT, readme), encoding="utf-8") as f:
            text = f.read()
        for cid, title in titles.items():
            m = re.match(r"^1\.0\+(\d+)$", suite.source_version(ROOT, cid))
            if not m:
                bad.append(f"{cid}: версия в исходниках не в формате 1.0+N")
                continue
            row = re.search(rf"^\| \[{re.escape(title)}\].*\| 1\.0 \| (\d+) \|", text, re.M)
            if not row or row.group(1) != m.group(1):
                bad.append(f"{readme}: Build {title} не совпадает с исходниками ({m.group(1)})")
    for line in bad:
        print(line)
    print("Документация в порядке." if not bad else f"Проблем: {len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
