#!/usr/bin/env bash
# Выпуск репетитора на сервере: берёт main из GitHub, собирает, запускает, проверяет; не ожил — возвращает прежний.
#   sudo bash release.sh                 выпустить
#   sudo bash release.sh backup          копия базы и записей голоса в /srv/lang-tutor/backup (14 последних)
#   sudo bash release.sh invite          ссылка-приглашение хозяину сайта
set -euo pipefail
ROOT=${LT_ROOT:-/srv/lang-tutor}; export LT_DOMAIN=${LT_DOMAIN:-tutor.ouroboros.day} LT_DATA=$ROOT/data LT_MODELS=$ROOT/models
REPO=${LT_REPO:-https://github.com/closeup24/lang-tutor.git}; BRANCH=${LT_BRANCH:-main}; SRC=$ROOT/src; dc() { docker compose -f "$SRC/hosting/compose.yaml" "$@"; }
case ${1:-release} in
invite) docker exec lang-tutor python -m tutor.store invite admin; exit ;;
backup)
  D=$ROOT/backup/$(date +%Y%m%d-%H%M%S); mkdir -p "$D"; chmod 700 "$ROOT/backup" "$D"
  # отдельным контейнером: копия нужна и тогда, когда сам сайт лежит
  docker run --rm --network none -v "$ROOT/data:/data" "$(docker inspect -f '{{.Config.Image}}' lang-tutor)" python -m tutor.store backup /data/copy.sqlite3; mv "$ROOT/data/copy.sqlite3" "$D/tutor.sqlite3"
  # записи голоса и картинки не меняются, поэтому копии ссылаются на одни и те же файлы и места почти не занимают
  for x in voice pictures; do [ -d "$ROOT/data/$x" ] && cp -al "$ROOT/data/$x" "$D/$x"; done
  ls -1d "$ROOT"/backup/2* | head -n -14 | xargs -r rm -rf; echo "Копия: $D. Ключ шифрования $ROOT/data/secret.key в неё не входит: храни его отдельно"; exit ;;
release) ;;
*) sed -n 2,6p "$0"; exit 2 ;;
esac

read -r RAM _ < <(awk '/MemTotal/{t=$2} /MemAvailable/{a=$2} END{print int(a/1048576), int(t/1048576)}' /proc/meminfo); CPU=$(nproc)
echo "Сервер: ядер $CPU, свободной памяти $RAM ГБ"; docker ps -q -f name='^lang-tutor$' | grep -q . || [ "$RAM" -ge "${LT_NEED:-4}" ] || { echo "Нужно хотя бы 4 ГБ свободной памяти: слух не поместится и заденет соседние сайты"; exit 1; }
mkdir -p "$ROOT"/{data,models,backup}; chown 10010 "$ROOT/data"; chmod 700 "$ROOT/data"
if [ -d "$SRC/.git" ]; then git -C "$SRC" fetch -q --depth 1 origin "$BRANCH"; git -C "$SRC" checkout -q -f FETCH_HEAD; else git clone -q --depth 1 -b "$BRANCH" "$REPO" "$SRC"; fi
export COMMIT; COMMIT=$(git -C "$SRC" rev-parse HEAD); OLD=$(docker inspect -f '{{.Config.Image}}' lang-tutor 2>/dev/null || true)
echo "Собираю ${COMMIT:0:7}"; TAG=${COMMIT:0:12} dc build -q
docker network inspect caddy-sites >/dev/null 2>&1 || docker network create caddy-sites >/dev/null
echo "Модели: первый раз 2,2 ГБ"; docker run --rm -v "$ROOT/models:/app/models" -u 0 "lang-tutor:${COMMIT:0:12}" python tools/fetch.py --models
[ -n "$OLD" ] && bash "$SRC/hosting/release.sh" backup
up() { TAG=$1 dc up -d --no-build; for _ in $(seq 100); do [ "$(docker inspect -f '{{.State.Health.Status}}' lang-tutor)" = healthy ] && return 0; sleep 3; done; return 1; }
if up "${COMMIT:0:12}"; then
  docker exec lang-tutor python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8791/healthz').read().decode())"
  docker images lang-tutor --format '{{.CreatedAt}}\t{{.Repository}}:{{.Tag}}' | sort -r | tail -n +4 | cut -f2 | xargs -r docker rmi >/dev/null || true; echo "Готово: https://$LT_DOMAIN"
else
  docker logs --tail 30 lang-tutor; [ -n "$OLD" ] && { echo "Не ожил, возвращаю $OLD"; up "${OLD#*:}"; }; exit 1
fi
