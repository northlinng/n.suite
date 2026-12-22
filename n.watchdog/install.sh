#!/usr/bin/env bash
# n.watchdog (контроль за сеансами пользователей) — установщик. Запуск: sudo bash install.sh [-y] [--no-service]
#   -y (или NSUITE_YES=1)  без вопросов (сейчас вопросов нет, параметр оставлен для единообразия с остальным набором)
#   --no-service           только файлы и команда nwatch, служба systemd не создаётся
# Релизы в /opt/n-watchdog/releases/<версия>, ссылка current, откат при провале самопроверки.
# Установка ничего не меняет в sshd: слежка включается отдельно командой  sudo nwatch users add ИМЯ
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ROOT/nwatch/__init__.py")+$(sed -n 's/^__build__ = \([0-9]*\)$/\1/p' "$ROOT/nwatch/__init__.py")"
BASE="/opt/n-watchdog"
REL="$BASE/releases/$VERSION"
BIN="/usr/local/bin"
MARK="# n-watchdog launcher"
UNIT="/etc/systemd/system/n-watchdog.service"
ETC="/etc/n-watchdog"
WITH_SERVICE=1
for a in "$@"; do
  case "$a" in
    -y|--yes) ;;
    --no-service) WITH_SERVICE=0 ;;
    *) printf '%s\n' "! Неизвестный параметр: $a (доступно: -y, --no-service)" >&2; exit 2 ;;
  esac
done

say()  { printf '%s\n' "▸ $*"; }
warn() { printf '%s\n' "! $*" >&2; }
die()  { printf '%s\n' "! $*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "Запустите установщик через sudo:  sudo bash install.sh"
command -v python3 >/dev/null || die "Не найден python3. Установите: sudo apt-get install python3"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' || die "Нужен Python 3.10 или новее."
command -v systemctl >/dev/null || { warn "systemctl не найден: служба не будет создана."; WITH_SERVICE=0; }
if [[ -e "$BIN/nwatch" ]] && ! grep -q "$MARK" "$BIN/nwatch" 2>/dev/null; then
  die "$BIN/nwatch уже существует и не принадлежит n.watchdog. Ничего не изменено."
fi

NUI_SRC=""
for c in "$ROOT/nui" "$ROOT/../n.ui/nui"; do [[ -d "$c" ]] && { NUI_SRC="$c"; break; }; done
[[ -n "$NUI_SRC" ]] || die "Не найдена библиотека n.ui (ожидалась рядом: ../n.ui/nui)."

say "Копирую файлы в $REL"
mkdir -p "$BASE/releases"
rm -rf "$REL.new"; mkdir -p "$REL.new"
cp -a "$ROOT/nwatch" "$REL.new/nwatch"
cp -a "$NUI_SRC" "$REL.new/nui"
find "$REL.new" -name '__pycache__' -prune -exec rm -rf {} +
chown -R root:root "$REL.new"; chmod -R go-w,a+rX "$REL.new"     # пользователи должны читать код (его запускает sshd от их имени), но не менять
rm -rf "$REL"; mv "$REL.new" "$REL"

PREV=""; [[ -L "$BASE/current" ]] && PREV="$(readlink "$BASE/current")"
ln -sfn "$REL" "$BASE/current.new" && mv -T "$BASE/current.new" "$BASE/current"

# Запускатель заменяется атомарно: на него ссылается sshd (ForceCommand), пропавший файл не должен лишить пользователей входа.
cat > "$BIN/nwatch.new" <<LAUNCH
#!/bin/sh
$MARK
export PYTHONPATH="$BASE/current\${PYTHONPATH:+:\$PYTHONPATH}"
exec /usr/bin/env python3 -B -m nwatch "\$@"
LAUNCH
chmod 755 "$BIN/nwatch.new"; mv -f "$BIN/nwatch.new" "$BIN/nwatch"

rollback() {
  if [[ -n "$PREV" && -d "$PREV" ]]; then ln -sfn "$PREV" "$BASE/current.new" && mv -T "$BASE/current.new" "$BASE/current"; say "Возвращена предыдущая версия."; fi
}
say "Самопроверка"
"$BIN/nwatch" --selftest || { rollback; exit 1; }

mkdir -p "$ETC"; chmod 755 "$ETC"
[[ -f "$ETC/config.json" ]] || printf '{\n  "users": [],\n  "fail": "closed",\n  "banner": true,\n  "keep_days": 30,\n  "max_mb": 100\n}\n' > "$ETC/config.json"
chmod 644 "$ETC/config.json"
mkdir -p /var/lib/n-watchdog/sessions; chmod 700 /var/lib/n-watchdog /var/lib/n-watchdog/sessions

if [[ $WITH_SERVICE -eq 1 ]]; then
  cat > "$UNIT" <<SVC
[Unit]
Description=n.watchdog — запись и показ терминальных сеансов пользователей
After=network.target

[Service]
Type=simple
Environment=PYTHONPATH=$BASE/current
ExecStart=/usr/bin/env python3 -B -m nwatch serve
Restart=always
RestartSec=2
RuntimeDirectory=n-watchdog
RuntimeDirectoryMode=0755
RuntimeDirectoryPreserve=yes
UMask=0077

[Install]
WantedBy=multi-user.target
SVC
  systemctl daemon-reload
  systemctl enable n-watchdog.service >/dev/null 2>&1 || true
  systemctl restart n-watchdog.service
  sleep 1
  systemctl is-active --quiet n-watchdog.service || { warn "Служба n-watchdog не запустилась. Смотрите: journalctl -u n-watchdog -n 30"; rollback; exit 1; }
fi
# старые релизы: по времени установки, а не по номеру (прежние 1.x.y «старше» 1.0+N); текущий и предыдущий не трогаются
ls -1dt "$BASE"/releases/* 2>/dev/null | { grep -vxF -e "$REL" -e "${PREV:-$REL}" || true; } | tail -n +2 | xargs -r rm -rf

say "Готово: n.watchdog $VERSION"
echo "   Чтобы следить за пользователем:  sudo nwatch users add ИМЯ   (его новые входы по SSH пойдут через запись)"
echo "   Смотреть:  sudo nwatch   или   sudo nwatch live ИМЯ"
echo "   Следить за root нельзя и не нужно: он может отключить запись. Выдавайте друзьям обычные учётные записи без sudo."
