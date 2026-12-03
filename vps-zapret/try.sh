#!/bin/bash
# Варианты лечения YouTube на VPS с zapret.
# Запуск:  sudo bash /tmp/try.sh <вариант>
#   ws      - профиль wssize для googlevideo.com (перевод Flowseal 2.0.0-rc3 "YouTube WS")
#   wsfake  - wssize + текущая стратегия TCP/443 (fake,split)
#   quic    - убрать подмену QUIC (UDP 443) для доменов Google/YouTube
#   both    - ws + quic
#   restore - вернуть исходный конфиг
set -u
CFG=${CFG:-/opt/zapret/config}
BAK=${BAK:-/root/config.before-try}
Z=${Z:-/opt/zapret}
V="${1:-}"

[ "$(id -u)" = 0 ] || { echo "запускать через sudo"; exit 1; }
[ -f "$CFG" ] || { echo "нет файла $CFG"; exit 1; }

if [ "$V" = restore ]; then
  [ -f "$BAK" ] || { echo "нет резервной копии $BAK"; exit 1; }
  cp -a "$BAK" "$CFG"
  systemctl restart zapret; sleep 2
  echo "конфиг восстановлен, zapret: $(systemctl is-active zapret)"
  exit 0
fi

case "$V" in ws|wsfake|quic|both) ;; *) echo "варианты: ws | wsfake | quic | both | restore"; exit 1 ;; esac

# всегда начинаем с исходного состояния
[ -f "$BAK" ] || cp -a "$CFG" "$BAK"
cp -a "$BAK" "$CFG"
ok=1

if [ "$V" = ws ] || [ "$V" = wsfake ] || [ "$V" = both ]; then
  if [ "$V" = wsfake ]; then
    CUR=$(grep -m1 -- '--filter-tcp=443' "$CFG" | sed 's/.*--filter-tcp=443 *//; s|--hostlist=[^ ]* *||g')
    [ -n "$CUR" ] || { echo "не найдена строка --filter-tcp=443"; ok=0; }
    NEW="--filter-tcp=443 --hostlist-domains=googlevideo.com --wssize=1:6 $CUR"
  else
    NEW='--filter-tcp=443 --hostlist-domains=googlevideo.com --wssize=1:6 --dpi-desync=multidisorder --dpi-desync-split-pos=1,midsld-1 --ip-id=zero'
  fi
  if [ "$ok" = 1 ]; then
    sed -i "0,/--filter-tcp=443/ s|--filter-tcp=443|$NEW\n--filter-tcp=443|" "$CFG"
    sed -i 's|^NFQWS_OPT="|NFQWS_OPT="--ipcache-hostname=1 |' "$CFG"
    grep -q 'hostlist-domains=googlevideo.com' "$CFG" || { echo "не удалось добавить профиль wssize"; ok=0; }
    grep -q '^NFQWS_OPT="--ipcache-hostname=1 ' "$CFG" || { echo "не удалось добавить --ipcache-hostname=1"; ok=0; }
  fi
fi

if [ "$V" = quic ] || [ "$V" = both ]; then
  printf '%s\n' googlevideo.com youtube.com youtu.be youtube-nocookie.com youtubekids.com ytimg.com ggpht.com google.com googleapis.com gstatic.com googleusercontent.com l.google.com > "$Z/ipset/zapret-hosts-user-noquic.txt"
  sed -i '0,/--filter-udp=443/ s|--filter-udp=443|--filter-udp=443 --hostlist-exclude=ipset/zapret-hosts-user-noquic.txt|' "$CFG"
  grep -q 'noquic' "$CFG" || { echo "не удалось добавить исключение QUIC"; ok=0; }
fi

if [ "$ok" != 1 ] || ! bash -n "$CFG"; then
  cp -a "$BAK" "$CFG"
  echo "откат: конфиг не изменён"
  exit 1
fi

# проверка параметров до перезапуска
cd "$Z" || exit 1
. "$CFG"
BASE=$(ps -C nfqws -o args= 2>/dev/null | head -1 | sed 's/^[^ ]* //; s/ --filter-.*//')
[ -n "$BASE" ] || BASE="--user=tpws --dpi-desync-fwmark=0x40000000 --qnum=200"
./nfq/nfqws --dry-run $BASE $NFQWS_OPT > /tmp/try-dry.log 2>&1
rc=$?
echo "проверка параметров: rc=$rc"
if [ $rc -ne 0 ]; then
  tail -5 /tmp/try-dry.log
  cp -a "$BAK" "$CFG"
  echo "nfqws не принял параметры, откат"
  exit 1
fi

systemctl restart zapret; sleep 2
echo "zapret: $(systemctl is-active zapret)"
ps -C nfqws -o args= | head -1 | cut -c1-220
echo
echo "Применён вариант: $V"
echo "На устройстве: перезапустите браузер, откройте то же видео в 4K, смотрите 20-30 секунд."
echo "Откат: sudo bash /tmp/try.sh restore"
