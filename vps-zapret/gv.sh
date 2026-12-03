#!/bin/bash
# Скорость VPS -> кэш Google (googlevideo) без yt-dlp.
# Ссылку на видео даёт InnerTube-клиент VISIONOS (прямые ссылки, без JS-плеера).
# Запуск: bash /tmp/gv.sh
set -u
trap 'systemctl start zapret 2>/dev/null' EXIT INT TERM
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15'
VID=aqz-KE-bpKQ
rm -f /tmp/gv.json /tmp/gv-url.txt /tmp/gv-host.txt
curl -4 -s --max-time 25 'https://www.youtube.com/youtubei/v1/player?prettyPrint=false' \
  -H 'Content-Type: application/json' -H "User-Agent: $UA" \
  -H 'X-Youtube-Client-Name: 101' -H 'X-Youtube-Client-Version: 1.02' \
  --data '{"context":{"client":{"clientName":"VISIONOS","clientVersion":"1.02","deviceMake":"Apple","deviceModel":"RealityDevice17,1","userAgent":"'"$UA"'","osName":"visionOS","osVersion":"26.5.23O471","hl":"en","gl":"US"}},"videoId":"'"$VID"'"}' > /tmp/gv.json
python3 - <<'PYEOF'
import json
from urllib.parse import urlparse, parse_qs
try:
    d = json.load(open('/tmp/gv.json'))
except Exception as e:
    print('ответ не JSON:', e)
    raise SystemExit(1)
ps = d.get('playabilityStatus', {})
print('status:', ps.get('status'), '|', (ps.get('reason') or '')[:150])
sd = d.get('streamingData', {})
fmts = sd.get('adaptiveFormats', []) + sd.get('formats', [])
print('форматов:', len(fmts), '| с cipher:', sum('signatureCipher' in f for f in fmts))
best = None
for f in fmts:
    if 'url' in f and (best is None or (f.get('height') or 0) > (best.get('height') or 0)):
        best = f
if not best:
    raise SystemExit('нет прямой ссылки')
u = urlparse(best['url'])
print('itag', best.get('itag'), 'height', best.get('height'), 'host', u.hostname, '| n-param:', 'n' in parse_qs(u.query))
open('/tmp/gv-url.txt', 'w').write(best['url'])
open('/tmp/gv-host.txt', 'w').write(u.hostname)
PYEOF
[ -s /tmp/gv-url.txt ] || exit 1
H=$(cat /tmp/gv-host.txt)
U=$(cat /tmp/gv-url.txt)
IP=$(getent ahostsv4 "$H" | awk 'NR==1{print $1}')
echo "host=$H ip=${IP:-не резолвится}"
measure() {
  if [ -n "$IP" ]; then
    curl -4 -s -o /dev/null -r 0-30000000 --max-time 15 --resolve "$H:443:$IP" \
      -w "$1: code=%{http_code} %{size_download} B, %{speed_download} B/s, t=%{time_total}s\n" "$U"
  else
    curl -4 -s -o /dev/null -r 0-30000000 --max-time 15 \
      -w "$1: code=%{http_code} %{size_download} B, %{speed_download} B/s, t=%{time_total}s\n" "$U"
  fi
}
measure "zapret ON "
systemctl stop zapret; sleep 1
measure "zapret OFF"
systemctl start zapret; sleep 2
echo "zapret: $(systemctl is-active zapret)"
