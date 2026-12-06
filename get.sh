#!/usr/bin/env bash
# n.suite — установка без клона репозитория: скачивается только то, что выбрано.
#   curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash -s -- mail bots
#   curl -fsSL …/get.sh | sudo bash -s -- --all
#   curl -fsSL …/get.sh | sudo bash              (без аргументов — мастер настройки, нужен терминал)
set -Eeuo pipefail
URL="${NSUITE_URL:-https://github.com/northlinng/n.suite}"
# на чистом сервере доустанавливаем то, без чего установка не начнётся
NEED=()
command -v git >/dev/null || NEED+=(git ca-certificates)
command -v python3 >/dev/null || NEED+=(python3)
if [[ ${#NEED[@]} -gt 0 ]]; then
  [[ $EUID -eq 0 ]] && command -v apt-get >/dev/null || { echo "Установите вручную: ${NEED[*]}" >&2; exit 1; }
  echo "Устанавливаю: ${NEED[*]}"
  apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${NEED[@]}" >/dev/null
fi
SRC="${NSUITE_SRC:-/var/cache/n-suite/src}"
mkdir -p "$(dirname "$SRC")"
if [[ -d "$SRC/.git" ]]; then
  git -C "$SRC" fetch --depth 1 origin -q && git -C "$SRC" reset --hard FETCH_HEAD -q
else
  rm -rf "$SRC"
  git clone --depth 1 --filter=blob:none --sparse "$URL" "$SRC" -q
fi
git -C "$SRC" sparse-checkout add n.ui n.core >/dev/null
# узнаём, какие каталоги нужны выбранным программам, и докачиваем только их
DIRS="$(PYTHONPATH="$SRC/n.core:$SRC/n.ui" python3 -B -m nsuite dirs "$@" 2>/dev/null || true)"
[[ -n "$DIRS" ]] && git -C "$SRC" sparse-checkout add $DIRS >/dev/null
# менеджер сам себя ставит, чтобы потом работали  nsuite update / status / remove
NSUITE_REPO="$SRC" bash "$SRC/n.core/install.sh"
if [[ $# -eq 0 ]]; then
  NSUITE_REPO="$SRC" exec nsuite setup </dev/tty   # мастер настройки (stdin занят конвейером)
fi
NSUITE_REPO="$SRC" exec nsuite install "$@"
