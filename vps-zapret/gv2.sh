#!/bin/bash
# Замер скорости VPS -> googlevideo (30 МБ) через yt-dlp.
# Ссылку даёт yt-dlp (уже без n-замедления), curl качает первые 30 МБ.
# Запуск: timeout 120 bash gv2.sh
set -u
V=/tmp/gv2.url
rm -f "$V"
YTDLP=/usr/local/bin/yt-dlp
[ -x "$YTDLP" ] || YTDLP=$(command -v yt-dlp || true)
if [ -z "$YTDLP" ]; then
  echo 'yt-dlp не найден'
  exit 1
fi
echo '[1/3] yt-dlp: получаю ссылку (лимит 60 с)...'
timeout 60 "$YTDLP" -q --socket-timeout 15 -g -f 'bv*[height>=1080]' 'https://youtu.be/aqz-KE-bpKQ' 2>/dev/null | head -1 > "$V"
U=$(cat "$V" 2>/dev/null || true)
if [ -z "$U" ]; then
  echo 'ссылка не получена, повторяю с выводом ошибок (лимит 60 с):'
  timeout 60 "$YTDLP" --socket-timeout 15 -g -f 'bv*[height>=1080]' 'https://youtu.be/aqz-KE-bpKQ' 2>&1 | head -8
  exit 1
fi
H=$(echo "$U" | sed -E 's|https?://([^/]+)/.*|\1|')
echo "[2/3] host=$H"
echo '[3/3] качаю 30 МБ с googlevideo (лимит 30 с)...'
curl -s -o /dev/null -r 0-30000000 --max-time 30 \
  -w '30 МБ: code=%{http_code} %{size_download} B, %{speed_download} B/s, t=%{time_total}s\n' "$U"
