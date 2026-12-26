#!/usr/bin/env bash
# Репетитор на сервере, от root. Зовёт его с ПК hosting/deploy.ps1: он держит общий замок выпусков и кладёт сюда свежую копию этого файла.
#   release.sh                 выпустить main из GitHub: собрать, запустить, проверить; не ожил — вернуть прежний выпуск
#   release.sh backup          копия базы и записей голоса в /srv/lang-tutor/backup (14 последних)
#   release.sh invite          ссылка-приглашение хозяину сайта
#   release.sh caddy <файл>    адрес сайта в общем Caddy: меняет, только если файл другой и весь набор верен
#   release.sh status          что запущено, память и место
set -euo pipefail
ROOT=${LT_ROOT:-/srv/lang-tutor}; export LT_DOMAIN=${LT_DOMAIN:-tutor.ouroboros.day} LT_DATA=$ROOT/data LT_MODELS=$ROOT/models
REPO=${LT_REPO:-https://github.com/closeup24/lang-tutor.git}; BRANCH=${LT_BRANCH:-main}; SRC=$ROOT/src; OWNER=10012; S=/etc/caddy-sites
dc() { docker compose -f "$SRC/hosting/compose.yaml" "$@"; }
health() { timeout 20 docker exec lang-tutor python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8791/healthz', timeout=15).read().decode())"; }
alive() {   # отвечает именно этот выпуск, и слышит он все языки
  local s; s=$(health) || return 1; echo "$s"; grep -q '"ok": true' <<<"$s" && grep -q "\"commit\": \"$1" <<<"$s"
}
code() { curl -s -o /dev/null -m 10 -w '%{http_code}' --resolve "$1:443:127.0.0.1" "https://$1/" || true; }
open() { for _ in $(seq 25); do [ "$(code "$LT_DOMAIN")" != 200 ] || return 0; sleep 3; done; echo "https://$LT_DOMAIN не отвечает" >&2; return 1; }   # в первый раз Caddy ещё получает сертификат
sites() {   # что отвечают соседние сайты прямо сейчас
  for h in "${LT_DOMAIN#*.}" $(grep -hoE "^[a-z0-9-]+\.${LT_DOMAIN#*.}" $S/*.caddy | grep -vx "$LT_DOMAIN" | sort -u); do echo "$h $(code "$h")"; done
}
same() {    # соседи трижды подряд ответили так же, как до наших изменений (WAS)
  local n=0; for _ in $(seq 25); do if [ "$(sites)" = "$WAS" ]; then n=$((n + 1)); [ $n -lt 3 ] || return 0; else n=0; fi; sleep 1; done
  diff <(echo "$WAS") <(sites) >&2 || true; return 1
}
case ${1:-release} in
invite) docker exec lang-tutor python -m tutor.store invite admin; exit ;;
status) docker ps -f name='^lang-tutor$' --format '{{.Image}}  {{.Status}}'; health; docker stats --no-stream --format 'память {{.MemUsage}}, процессор {{.CPUPerc}}' lang-tutor; free -m | sed -n 2p; du -sh "$ROOT"/* | sort -h; df -h / | tail -1; exit ;;
backup)
  D=$ROOT/backup/$(date +%Y%m%d-%H%M%S); mkdir -p "$D"; chmod 700 "$ROOT/backup" "$D"
  # отдельным контейнером: копия нужна и тогда, когда сам сайт лежит
  docker run --rm --network none --memory 300m -v "$ROOT/data:/data" "$(docker inspect -f '{{.Config.Image}}' lang-tutor)" python -m tutor.store backup /data/copy.sqlite3; mv "$ROOT/data/copy.sqlite3" "$D/tutor.sqlite3"
  # записи голоса и картинки не меняются, поэтому копии ссылаются на одни и те же файлы и места почти не занимают
  for x in voice pictures; do [ ! -d "$ROOT/data/$x" ] || cp -al "$ROOT/data/$x" "$D/$x"; done
  ls -1d "$ROOT"/backup/2* | head -n -14 | xargs -r rm -rf; echo "Копия: $D. Ключ шифрования $ROOT/data/secret.key в неё не входит: храни его отдельно"; exit ;;
caddy)
  NEW=${2:?файл с адресом сайта}; TO=$S/tutor.caddy; C=$S/.candidate
  if cmp -s "$NEW" "$TO" && open; then echo "Caddy: адрес уже такой"; exit; fi
  P=$(docker ps -q --filter volume=$S); [ "$(wc -w <<<"$P")" = 1 ] || { echo "Не найден один общий Caddy: он подключает папку $S" >&2; exit 1; }
  IN=$(docker inspect -f '{{range .Mounts}}{{if eq .Source "'$S'"}}{{.Destination}}{{end}}{{end}}' "$P"); trap 'rm -rf "$C"' EXIT
  check() {   # весь набор сайтов вместе с этим файлом — глазами того же Caddy: ошибка в одном файле уронила бы всех
    rm -rf "$C"; mkdir "$C"; cp -p $S/*.caddy "$C/"; [ -z "$1" ] || install -m 0644 "$1" "$C/tutor.caddy"
    docker exec "$P" cat /etc/caddy/Caddyfile | sed "s#import $IN/\*\.caddy#import $IN/.candidate/*.caddy#" >"$C/Caddyfile"
    grep -q "import $IN/.candidate/" "$C/Caddyfile" && docker exec "$P" caddy validate --config "$IN/.candidate/Caddyfile" --adapter caddyfile 2>&1
  }
  check "" >/dev/null || { echo "Нынешний набор Caddy не проходит проверку — не трогаю" >&2; exit 1; }
  BAD=$(mktemp); printf 'x.invalid {\n\tnot_a_directive\n}\n' >"$BAD"; if check "$BAD" >/dev/null; then echo "Проверка пропустила заведомо битый файл — ей нельзя верить" >&2; exit 1; fi; rm -f "$BAD"
  check "$NEW" >"$ROOT/caddy.log" || { tail -3 "$ROOT/caddy.log" >&2; echo "Новый адрес не прошёл проверку — Caddy не тронут" >&2; exit 1; }
  rm -rf "$C"; WAS=$(sites); [ ! -f "$TO" ] || cp -p "$TO" "$ROOT/tutor.caddy.prev"; install -m 0644 "$NEW" "$TO"
  back() { docker restart "$P" >/dev/null || return 1; sleep 2; same; }
  if back && open; then echo "Caddy: https://$LT_DOMAIN подключён, соседние сайты отвечают как прежде"; exit; fi
  echo "Caddy не принял новый адрес или соседи отвечают не как прежде — возвращаю старый набор" >&2; if [ -f "$ROOT/tutor.caddy.prev" ]; then cp -p "$ROOT/tutor.caddy.prev" "$TO"; else rm -f "$TO"; fi; back || true; exit 1 ;;
release) ;;
*) sed -n 2,8p "$0"; exit 2 ;;
esac

FREE=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); DISK=$(df -m --output=avail / | tail -1 | tr -d ' '); OLD=$(docker inspect -f '{{.Config.Image}}' lang-tutor 2>/dev/null || true)
echo "Сервер: ядер $(nproc), свободно памяти $FREE МБ, места $DISK МБ"
[ -n "$OLD" ] || [ "$FREE" -ge "${LT_NEED:-1900}" ] || { echo "Нужно 1900 МБ свободной памяти: слух не поместится и заденет соседние сайты" >&2; exit 1; }
[ "$DISK" -ge 3500 ] || { echo "Нужно 3,5 ГБ места: образ, модели и запас" >&2; exit 1; }
mkdir -p "$ROOT"/{data,models,backup}; chown "$OWNER" "$ROOT/data"; chmod 700 "$ROOT/data"
if [ -d "$SRC/.git" ]; then git -C "$SRC" fetch -q --depth 1 origin "$BRANCH"; git -C "$SRC" checkout -q -f FETCH_HEAD; else git clone -q --depth 1 -b "$BRANCH" "$REPO" "$SRC"; fi
export COMMIT; COMMIT=$(git -C "$SRC" rev-parse HEAD); NEW=${COMMIT:0:12}
echo "Собираю ${COMMIT:0:7}"; TAG=$NEW dc build -q >/dev/null
docker network inspect caddy-sites >/dev/null 2>&1 || docker network create caddy-sites >/dev/null
echo "Модели: первый раз 0,7 ГБ"; docker run --rm --memory 400m -v "$ROOT/models:/app/models" --tmpfs /app/out -u 0 "lang-tutor:$NEW" python tools/fetch.py --models
# все слова упражнений на пяти языках читаются в таком же запертом контейнере: чего ему не хватает, видно до замены сайта
TAG=$NEW dc run --rm -T --no-deps lang-tutor python -W ignore -m tutor.drills | grep -v "^   всё"
[ -z "$OLD" ] || bash "$0" backup
up() { TAG=$1 dc up -d --no-build --remove-orphans --wait --wait-timeout 240; }
WAS=$(sites)
if up "$NEW" && same && alive "$NEW"; then
  docker images lang-tutor --format '{{.CreatedAt}}\t{{.Repository}}:{{.Tag}}' | sort -r | tail -n +3 | cut -f2 | xargs -r docker rmi >/dev/null || true
  # копия базы и записей — раз в сутки
  printf '%s\n' '17 3 * * * root bash /srv/lang-tutor/release.sh backup >/srv/lang-tutor/backup.log 2>&1' >/etc/cron.d/lang-tutor; chmod 644 /etc/cron.d/lang-tutor; echo "Готово: https://$LT_DOMAIN"
else
  docker logs --tail 30 lang-tutor || true; if [ -n "$OLD" ]; then echo "Не ожил или помешал соседям, возвращаю $OLD" >&2; up "${OLD#*:}"; else echo "Не ожил или помешал соседям, убираю" >&2; dc down; fi; exit 1
fi
