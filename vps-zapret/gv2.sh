#!/bin/bash
# Замер скорости VPS -> googlevideo (30 МБ) через yt-dlp.
# Ссылку даёт yt-dlp (уже без n-замедления), curl качает первые 30 МБ.
# Запуск: bash gv2.sh
set -u
V=/tmp/gv2.url
rm -f "$V"
YTDLP=/usr/local/bin/yt-dlp
[ -x "$YTDLP" ] || YTDLP=$(command -v yt-dlp || true)
if [ -z "$YTDLP" ]; then
  echo 'yt-dlp не найден'
  exit 1
fi
"$YTDLP" -q -g -f 'bv*[height>=1080]' 'https://youtu.be/aqz-KE-bpKQ' 2>/dev/null | head -1 > "$V"
U=$(cat "$V" 2>/dev/null || true)
if [ -z "$U" ]; then
  echo 'yt-dlp не дал ссылку, подробности:'
  "$YTDLP" -g 'https://youtu.be/aqz-KE-bpKQ' 2>&1 | tail -5
  exit 1
fi
H=$(echo "$U" | sed -E 's|https?://([^/]+)/.*|\1|')
echo "host=$H"
curl -s -o /dev/null -r 0-30000000 --max-time 30 \
  -w '30 МБ: code=%{http_code} %{size_download} B, %{speed_download} B/s, t=%{time_total}s\n' "$U"
