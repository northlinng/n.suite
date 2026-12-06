#!/usr/bin/env bash
# Все тесты набора по очереди. Код выхода 1, если хоть один файл не прошёл.
cd "$(dirname "$0")/.." || exit 1
fail=0
for f in */tests/test_*.py n.mail/tests/tui_smoke.py; do
  log=$(mktemp)
  if timeout 300 python3 -B "$f" >"$log" 2>&1; then echo "ok   $f"; else echo "FAIL $f"; tail -40 "$log"; fail=1; fi
  rm -f "$log"
done
python3 -B tools/noemoji.py || fail=1
exit $fail
