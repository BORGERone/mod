#!/bin/bash
# Стратегии для googlevideo.com (YouTube) на VPS с zapret.
# Запуск: bash /tmp/try2.sh quic | msplit | restore
#   quic    - чистый QUIC (UDP 443) для доменов Google/YouTube, без подмены
#   msplit  - отдельный профиль TCP/443 для googlevideo.com: multisplit + seqovl
#             (основная стратегия Flowseal для YouTube)
#   restore - вернуть исходный конфиг
set -u
CFG=${CFG:-/opt/zapret/config}
BAK=${BAK:-/root/config.before-try}
Z=${Z:-/opt/zapret}
V="${1:-}"

[ "$(id -u)" = 0 ] || { echo "запускать через sudo"; exit 1; }
[ -f "$CFG" ] || { echo "нет файла $CFG"; exit 1; }

restore() {
  cp -a "$BAK" "$CFG"
  systemctl restart zapret; sleep 3
  echo "конфиг восстановлен, zapret: $(systemctl is-active zapret)"
  ps -C nfqws -o args= | head -1 | cut -c1-160
}

if [ "$V" = restore ]; then
  [ -f "$BAK" ] || { echo "нет резервной копии $BAK"; exit 1; }
  restore; exit 0
fi
case "$V" in quic|msplit) ;; *) echo "варианты: quic | msplit | restore"; exit 1 ;; esac

[ -f "$BAK" ] || cp -a "$CFG" "$BAK"
cp -a "$BAK" "$CFG"

if [ "$V" = quic ]; then
  EXCL="$Z/ipset/zapret-hosts-user-noquic.txt"
  printf '%s\n' googlevideo.com youtube.com youtu.be youtube-nocookie.com youtubekids.com ytimg.com ggpht.com google.com googleapis.com gstatic.com googleusercontent.com l.google.com > "$EXCL"
  chmod 644 "$EXCL"
  # путь только абсолютный: nfqws после старта делает chdir("/")
  sed -i "0,/--filter-udp=443/ s|--filter-udp=443|--filter-udp=443 --hostlist-exclude=$EXCL|" "$CFG"
  grep -q -- "--hostlist-exclude=$EXCL" "$CFG" || { cp -a "$BAK" "$CFG"; echo "не удалось изменить конфиг, откат"; exit 1; }
fi

if [ "$V" = msplit ]; then
  FAKE="$Z/files/fake/tls_clienthello_www_google_com.bin"
  [ -f "$FAKE" ] || { echo "нет файла $FAKE"; exit 1; }
  NEW="--filter-tcp=443 --hostlist-domains=googlevideo.com --dpi-desync=multisplit --dpi-desync-split-pos=1 --dpi-desync-split-seqovl=681 --dpi-desync-split-seqovl-pattern=$FAKE --ip-id=zero"
  sed -i "0,/--filter-tcp=443/ s|--filter-tcp=443|$NEW\n--filter-tcp=443|" "$CFG"
  grep -q 'hostlist-domains=googlevideo.com' "$CFG" || { cp -a "$BAK" "$CFG"; echo "не удалось изменить конфиг, откат"; exit 1; }
fi

bash -n "$CFG" || { cp -a "$BAK" "$CFG"; echo "синтаксическая ошибка, откат"; exit 1; }

# проверка параметров из "/", как это делает сервис
. "$CFG"
BASE=$(ps -C nfqws -o args= 2>/dev/null | head -1 | sed 's/^[^ ]* //; s/ --filter-.*//')
[ -n "$BASE" ] || BASE="--user=tpws --dpi-desync-fwmark=0x40000000 --qnum=200"
cd / || exit 1
"$Z/nfq/nfqws" --dry-run $BASE $NFQWS_OPT > /tmp/try-dry.log 2>&1
rc=$?
if [ $rc -ne 0 ] && [ "$V" = msplit ] && grep -q 'seqovl-pattern' "$CFG"; then
  # в v72.13 может не быть --dpi-desync-split-seqovl-pattern: повторяем без него
  sed -i "s| --dpi-desync-split-seqovl-pattern=[^ ]*||" "$CFG"
  . "$CFG"
  "$Z/nfq/nfqws" --dry-run $BASE $NFQWS_OPT > /tmp/try-dry.log 2>&1
  rc=$?
  [ $rc -eq 0 ] && echo "seqovl-pattern не поддерживается, используется вариант без него"
fi
echo "проверка параметров: rc=$rc"
if [ $rc -ne 0 ]; then
  tail -5 /tmp/try-dry.log
  restore; echo "nfqws не принял параметры, откат"; exit 1
fi

systemctl restart zapret; sleep 3
if [ "$(systemctl is-active zapret)" != active ]; then
  echo "zapret не запустился. Причина:"
  timeout 5 "$Z/nfq/nfqws" $BASE $NFQWS_OPT 2>&1 | tail -5
  restore; echo "откат выполнен"; exit 1
fi
echo "zapret: active"
ps -C nfqws -o args= | head -1 | cut -c1-200
echo
echo "Применён вариант: $V"
echo "Перезапустите браузер, откройте то же видео в 4K, смотрите 20-30 секунд."
echo "Откат: bash /tmp/try2.sh restore"
