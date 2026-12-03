#!/bin/bash
# 15-секундный замер скорости реальных соединений, пока видео играет.
# Показывает: посекундную скорость TCP-соединений, суммарный трафик интерфейса,
# UDP-адреса (QUIC), активность conntrack.
# Запуск: bash connrate.sh  (видео должно воспроизводиться все 15 секунд)
set -u
T=/tmp/cr
mkdir -p "$T"
IF=$(ip route | awk '/default/{print $5; exit}')

tcp_snap() {
  ss -tinH state established | python3 -c '
import sys, re
out, sock = [], None
for line in sys.stdin:
    if line.startswith("\t"):
        if sock is None:
            continue
        br = re.search(r"bytes_received:(\d+)", line)
        bs = re.search(r"bytes_sent:(\d+)", line)
        rt = re.search(r"retrans:(\d+)/(\d+)", line)
        out.append("%s\t%s\t%s\t%s" % (sock, br.group(1) if br else "0",
                                       bs.group(1) if bs else "0",
                                       rt.group(0) if rt else "retrans:0/0"))
        sock = None
    else:
        parts = line.split()
        sock = parts[-1] if parts else None
sys.stdout.write(("\n".join(out) + "\n") if out else "")
' > "$1"
}

net_snap() {
  awk -F: -v ifc="$IF" '{gsub(/^[ \t]+/,"",$1); if ($1==ifc) {rx+=$2; tx+=$10}} END {print rx+0, tx+0}' /proc/net/dev
}

udp_in() { awk '/^Udp:/{v=$2} END{print v+0}' /proc/net/snmp; }

echo "интерфейс: $IF"
tcp_snap "$T/1"; net_snap > "$T/1.net"; udp_in > "$T/1.udp"; date +%s > "$T/t1"
echo ">>> Включите видео на устройстве — оно должно КАЧАТЬСЯ все 15 секунд <<<"
sleep 15
tcp_snap "$T/2"; net_snap > "$T/2.net"; udp_in > "$T/2.udp"; date +%s > "$T/t2"

python3 - "$T/1" "$T/2" "$T/1.net" "$T/2.net" "$T/1.udp" "$T/2.udp" "$T/t1" "$T/t2" "$IF" <<'PYEOF'
import sys
d1, d2, n1, n2, u1, u2, t1, t2, ifc = sys.argv[1:10]
def load(p):
    out = {}
    try:
        for line in open(p):
            f = line.rstrip("\n").split("\t")
            if len(f) == 4:
                out[f[0]] = (int(f[1]), int(f[2]), f[3])
    except FileNotFoundError:
        pass
    return out
a, b = load(d1), load(d2)
dt = int(open(t2).read()) - int(open(t1).read())
if dt <= 0:
    dt = 1
rows = []
for peer, (br2, bs2, rt2) in b.items():
    if peer in a:
        dr, ds = br2 - a[peer][0], bs2 - a[peer][1]
        if dr or ds:
            rows.append((dr, ds, peer, rt2))
rows.sort(reverse=True)
print(f"=== TCP-соединения за {dt} с (топ по принятым байтам) ===")
if not rows:
    print("байты не менялись — видео не качалось, повторите при воспроизведении")
for dr, ds, peer, rt in rows[:12]:
    print(f"  {dr/dt/1024:9.1f} КБ/с <- | {ds/dt/1024:8.1f} КБ/с -> | {peer} | {rt}")
tdr = sum(r[0] for r in rows)
tds = sum(r[1] for r in rows)
print(f"ИТОГО TCP: {tdr*8/dt/1e6:.1f} Мбит/с вход, {tds*8/dt/1e6:.1f} Мбит/с выход")
rx1, tx1 = map(int, open(n1).read().split())
rx2, tx2 = map(int, open(n2).read().split())
print(f"Интерфейс {ifc} (весь трафик, включая QUIC): вход {(rx2-rx1)*8/dt/1e6:.1f} Мбит/с, выход {(tx2-tx1)*8/dt/1e6:.1f} Мбит/с")
du = int(open(u2).read()) - int(open(u1).read())
print(f"UDP-датаграмм принято: {du} за {dt} с (много >2000 = видео идёт по QUIC)")
PYEOF

echo "=== адреса UDP :443 (куда идёт QUIC) ==="
ss -Huan | awk '{p=$NF; if (p ~ /:443$/) print "  " p}' | sort -u | head -12
echo "=== conntrack ==="
echo "  $(cat /proc/sys/net/netfilter/nf_conntrack_count 2>/dev/null || echo '?') / $(cat /proc/sys/net/netfilter/nf_conntrack_max 2>/dev/null || echo '?')"
