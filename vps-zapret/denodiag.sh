#!/bin/bash
# Проверка deno на VPS + наблюдение за yt-dlp во время зависания.
# Запуск: timeout 240 bash denodiag.sh
set -u
date -u; uptime
echo "== 1. deno: маленький скрипт через stdin =="
echo 'console.log("DENOK-small")' | timeout 15 deno run --ext=js --no-code-cache --no-prompt --no-remote --no-lock --node-modules-dir=none --no-config --no-npm --cached-only -; echo "rc=$?"
echo "== 2. deno: 300 КБ скрипт через stdin =="
{ printf 'console.log("DENOK-big-begin");\n'; head -c 300000 /dev/zero | tr '\0' '/'; printf '\nconsole.log("DENOK-big-end");\n'; } | timeout 15 deno run --ext=js --no-code-cache --no-prompt --no-remote --no-lock --node-modules-dir=none --no-config --no-npm --cached-only -; echo "rc=$?"
echo "== 3. deno eval =="
timeout 15 deno eval 'console.log("DENOK-eval")'; echo "rc=$?"
echo "== 4. yt-dlp в фоне, снимок процессов через 8 с =="
timeout 60 /usr/local/bin/yt-dlp -q -g -f 'bv*[height>=1080]' 'https://youtu.be/aqz-KE-bpKQ' > /tmp/yt.out 2>&1 &
YPID=$!
sleep 8
ps -eo pid,stat,pcpu,pmem,rss,wchan:25,cmd | grep -E 'yt-dlp|deno' | grep -v grep || echo 'ни yt-dlp, ни deno не найдены (уже завершились?)'
wait "$YPID"; echo "yt-dlp rc=$? (124=перервал по лимиту 60 с)"
echo "== 5. вывод yt-dlp =="
tail -5 /tmp/yt.out
echo "== 6. память =="
free -m | sed -n '1,3p'
swapon --show || echo 'swap не подключён'
dmesg -T 2>/dev/null | grep -iE 'oom|killed process' | tail -5 || true
