#!/usr/bin/env bash
# Удаление n.watchdog. Записи сеансов и настройки (/var/lib/n-watchdog, /etc/n-watchdog) остаются, пока не указан --purge.
# Сначала снимается ForceCommand из sshd, иначе наблюдаемые пользователи не смогли бы войти.
set -Eeuo pipefail
[[ $EUID -eq 0 ]] || { echo "Запустите через sudo: sudo bash uninstall.sh [--purge]" >&2; exit 1; }
SSHD_FILE="/etc/ssh/sshd_config.d/50-n-watchdog.conf"
if [[ -f "$SSHD_FILE" ]]; then
  rm -f "$SSHD_FILE"
  if command -v systemctl >/dev/null; then
    for s in ssh sshd; do systemctl reload "$s" >/dev/null 2>&1 && break || true; done
  fi
fi
if command -v systemctl >/dev/null; then
  systemctl disable --now n-watchdog.service >/dev/null 2>&1 || true
  rm -f /etc/systemd/system/n-watchdog.service; systemctl daemon-reload || true
fi
if [[ -f /usr/local/bin/nwatch ]] && grep -q "n-watchdog launcher" /usr/local/bin/nwatch; then rm -f /usr/local/bin/nwatch; fi
rm -rf /opt/n-watchdog
if [[ "${1:-}" == "--purge" ]]; then rm -rf /etc/n-watchdog /var/lib/n-watchdog; echo "n.watchdog удалён вместе с настройками и записями."; else echo "n.watchdog удалён. Настройки и записи сохранены (--purge удалит и их)."; fi
