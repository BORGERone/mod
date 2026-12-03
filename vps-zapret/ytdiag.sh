#!/bin/bash
# Диагностика yt-dlp и сети на VPS: версии, DNS, HTTP, подробный лог yt-dlp.
# Запуск: timeout 240 bash ytdiag.sh
set -u
echo "== версии =="
timeout 10 /usr/local/bin/yt-dlp --version; echo "yt-dlp rc=$?"
timeout 10 deno --version | head -1
echo "== resolv.conf =="
grep -Ev '^#|^$' /etc/resolv.conf | head -5
echo "== DNS youtube.com =="
timeout 10 getent ahostsv4 www.youtube.com > /tmp/dns.out 2>&1; echo "rc=$? (124=DNS завис)"; head -2 /tmp/dns.out
echo "== HTTP youtube.com =="
curl -4 -sI --max-time 10 https://www.youtube.com/ -o /dev/null -w 'code=%{http_code} t=%{time_total}s\n'; echo "curl rc=$?"
echo "== yt-dlp -v (лимит 90 с) =="
timeout 90 /usr/local/bin/yt-dlp -v -g -f 'bv*[height>=1080]' 'https://youtu.be/aqz-KE-bpKQ' > /tmp/ytdlp.out 2>&1; echo "rc=$? (124=перервал по лимиту)"
echo "== последние 25 строк лога =="
tail -25 /tmp/ytdlp.out
echo "== строк в логе: $(wc -l < /tmp/ytdlp.out) =="
