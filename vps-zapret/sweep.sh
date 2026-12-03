#!/bin/bash
# Подбор стратегии zapret для TCP/443 (YouTube) по реальной скорости скачивания видео.
set -u

CFG=${CFG:-/opt/zapret/config}
HL=${HL:-/opt/zapret/ipset/zapret-hosts-user.txt}
EXCL=${EXCL:-/opt/zapret/ipset/zapret-hosts-user-exclude.txt}
FAKE=${FAKE:-/opt/zapret/files/fake/tls_clienthello_www_google_com.bin}
SVC=${SVC:-zapret}
STAMP=$(date +%Y%m%d-%H%M%S)
BAK=${BAK:-/root/zapret-config-backup-$STAMP}
THRESHOLD=${THRESHOLD:-1500000}
NFQWS_PAT=${NFQWS_PAT:-nfqws --user}

[ "$(id -u)" = 0 ] || { echo "Запускайте через sudo: sudo bash /tmp/sweep.sh"; exit 1; }
cp -a "$CFG" "$BAK" || { echo "не удалось сделать бэкап конфига"; exit 1; }
echo "Бэкап конфига: $BAK"

restore_orig() {
  cp -a "$BAK" "$CFG"
  systemctl restart "$SVC"
}
trap 'echo; echo "Прервано — возвращаю исходный конфиг"; restore_orig; exit 1' INT TERM HUP

# ---------- списки доменов ----------
echo "=== zapret-hosts-user.txt ==="; cat "$HL" 2>/dev/null
echo "=== zapret-hosts-user-exclude.txt ==="; cat "$EXCL" 2>/dev/null
if ! grep -qx 'googlevideo.com' "$HL" 2>/dev/null; then
  echo 'googlevideo.com' >> "$HL"
  echo "[!] googlevideo.com не было в списке — добавил"
fi
if grep -qx 'googlevideo.com' "$EXCL" 2>/dev/null; then
  echo "[!] ВНИМАНИЕ: googlevideo.com есть в списке исключений — обход для него не работает"
fi

# ---------- прямые ссылки на 4K-видео ----------
command -v yt-dlp >/dev/null || python3 -m pip install -q -U --break-system-packages yt-dlp 2>/dev/null || pip3 install -q -U yt-dlp
command -v yt-dlp >/dev/null || { echo "не удалось установить yt-dlp"; restore_orig; exit 1; }

VIDEOS=(aqz-KE-bpKQ LXb3EKWsInQ 1La4QzGeaaQ)
declare -a VURL VHOST VIP
for v in "${VIDEOS[@]}"; do
  u=$(yt-dlp -g -f 'bv*[height<=2160]' "https://www.youtube.com/watch?v=$v" 2>/dev/null | head -1)
  [ -z "$u" ] && { echo "видео $v: не удалось получить ссылку"; continue; }
  h=$(printf '%s' "$u" | sed -E 's#https?://([^/]+)/.*#\1#')
  i=$(getent ahostsv4 "$h" | awk 'NR==1{print $1}')
  [ -z "$i" ] && { echo "видео $v: не удалось разрешить $h"; continue; }
  VURL+=("$u"); VHOST+=("$h"); VIP+=("$i")
  echo "видео $v -> $h ($i)"
done
[ ${#VURL[@]} -gt 0 ] || { echo "нет ни одной ссылки на видео"; restore_orig; exit 1; }

# ---------- замер скорости ----------
# $1 - номер видео, $2 - число попыток; печатает лучшую скорость в B/s
measure() {
  local n=$1 tries=${2:-2} best=0 s k
  for k in $(seq "$tries"); do
    s=$(curl -4 -o /dev/null -s --max-time 12 -r 0-40000000 \
        --resolve "${VHOST[$n]}:443:${VIP[$n]}" -w '%{speed_download}' "${VURL[$n]}")
    s=${s%%.*}
    [ -n "$s" ] && [ "$s" -gt "$best" ] && best=$s
    sleep 1
  done
  echo "$best"
}

# ---------- подмена опций профиля TCP/443 ----------
apply_opts() {
  python3 - "$CFG" "$1" <<'PY'
import re, sys
p, new = sys.argv[1], sys.argv[2]
s = open(p, encoding='utf-8', errors='surrogateescape').read()
lines = s.split('\n')
try:
    start = next(i for i, l in enumerate(lines) if l.startswith('NFQWS_OPT="'))
    end = next(i for i in range(start + 1, len(lines)) if lines[i].rstrip().endswith('"'))
    idx = next(i for i in range(start + 1, end + 1) if lines[i].strip().startswith('--filter-tcp=443'))
except StopIteration:
    sys.exit('в конфиге не найден блок NFQWS_OPT или профиль --filter-tcp=443')
m = re.match(r'^(\s*--filter-tcp=443\s+--hostlist=\S+\s+)(.*?)(\s+--hostlist-exclude=\S+.*)$', lines[idx])
if not m:
    sys.exit('не удалось разобрать строку профиля TCP/443:\n' + lines[idx])
lines[idx] = m.group(1) + new + m.group(3)
open(p, 'w', encoding='utf-8', errors='surrogateescape').write('\n'.join(lines))
PY
  systemctl restart "$SVC" || return 1
  sleep 3
  pgrep -f "$NFQWS_PAT" >/dev/null
}

show443() {
  local pid
  pid=$(pgrep -f "$NFQWS_PAT" | head -1) || return 0
  tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | sed -E 's/.*(--filter-tcp=443)/\1/'
  echo
}

# ---------- базовый замер без zapret ----------
echo
echo "=== Скорость без zapret (2 попытки, лучшая) ==="
systemctl stop "$SVC"; sleep 2
declare -a OFFS
for n in "${!VURL[@]}"; do
  OFFS[$n]=$(measure "$n" 2)
  printf '  %-60s %12d B/s\n' "${VHOST[$n]}" "${OFFS[$n]}"
done
systemctl start "$SVC"; sleep 3

T=0
for n in "${!VURL[@]}"; do
  [ "${OFFS[$n]}" -lt "${OFFS[$T]}" ] && T=$n
done
off=${OFFS[$T]}
echo "Тестовое видео: ${VHOST[$T]} (без zapret $off B/s)"

if [ "$off" -ge "$THRESHOLD" ]; then
  echo
  echo "Без zapret все видео качаются быстро — на стороне VPS YouTube не режется."
  echo "Проблема, скорее всего, между вашим устройством и VPS. Конфиг не меняю."
  restore_orig
  exit 0
fi

# ---------- кандидаты ----------
declare -a LABEL OPTS SPEED
add() { LABEL+=("$1"); OPTS+=("$2"); SPEED+=(0); }
add "fake,split (как сейчас)"      "--dpi-desync=fake,split --dpi-desync-autottl=2 --dpi-desync-repeats=6 --dpi-desync-fooling=badseq --dpi-desync-fake-tls=$FAKE"
add "fake,split + ip-id=zero"      "--dpi-desync=fake,split --dpi-desync-autottl=2 --dpi-desync-repeats=6 --dpi-desync-fooling=badseq --dpi-desync-fake-tls=$FAKE --ip-id=zero"
add "fake,split без autottl"       "--dpi-desync=fake,split --dpi-desync-repeats=6 --dpi-desync-fooling=badseq --dpi-desync-fake-tls=$FAKE --ip-id=zero"
add "multisplit seqovl=681"        "--dpi-desync=multisplit --dpi-desync-split-pos=1 --dpi-desync-split-seqovl=681 --dpi-desync-split-seqovl-pattern=$FAKE --ip-id=zero"
add "fake + multisplit seqovl=681" "--dpi-desync=fake,multisplit --dpi-desync-split-pos=1 --dpi-desync-split-seqovl=681 --dpi-desync-split-seqovl-pattern=$FAKE --dpi-desync-repeats=6 --dpi-desync-fooling=badseq --dpi-desync-fake-tls=$FAKE --ip-id=zero"
add "fake(auto) + multidisorder"   "--dpi-desync=fake,multidisorder --dpi-desync-split-pos=1,midsld --dpi-desync-repeats=11 --dpi-desync-fooling=badseq --dpi-desync-fake-tls=! --dpi-desync-fake-tls-mod=rnd,dupsid,sni=www.google.com --ip-id=zero"
add "hostfakesplit"                "--dpi-desync=hostfakesplit --dpi-desync-hostfakesplit-mod=host=www.google.com --ip-id=zero"

echo
echo "=== Перебор стратегий (тестовое видео, 2 попытки, лучшая скорость) ==="
for i in "${!LABEL[@]}"; do
  if apply_opts "${OPTS[$i]}"; then
    echo "--- ${LABEL[$i]}"; show443
    SPEED[$i]=$(measure "$T" 2)
  else
    echo "  [!] nfqws не запустился с этой стратегией"
  fi
  printf '%-34s %12d B/s\n' "${LABEL[$i]}" "${SPEED[$i]}"
done

best=-1; bests=0
for i in "${!LABEL[@]}"; do
  if [ "${SPEED[$i]}" -gt "$bests" ]; then best=$i; bests=${SPEED[$i]}; fi
done

echo
echo "=== Итог ==="
if [ "$best" -lt 0 ]; then
  echo "Нет ни одного успешного замера — возвращаю исходный конфиг"
  restore_orig
  exit 0
fi
echo "Лучшая стратегия: ${LABEL[$best]} — $bests B/s"

if [ "$bests" -ge "$THRESHOLD" ]; then
  apply_opts "${OPTS[$best]}"
  echo "Проверка на всех видео:"
  for n in "${!VURL[@]}"; do
    s=$(measure "$n" 2)
    printf '  %-60s %12d B/s\n' "${VHOST[$n]}" "$s"
  done
  echo
  echo "Применена стратегия: ${OPTS[$best]}"
  echo "Откат: cp -a $BAK $CFG && systemctl restart $SVC"
else
  echo "Ни одна стратегия не дала приемлемой скорости — возвращаю исходный конфиг"
  restore_orig
fi
