#!/bin/sh
# Shows a listener's (S,G) joins and one frame crossing, on a veth pair in a
# private network namespace. Needs no privilege:
#   unshare -rn sh join-demo.sh /path/to/bin
# where bin holds shard-proxy, shard-listener and send-test-frames.
set -e
B=${1:?directory with the built binaries}
ip link add v0 type veth peer name v1
ip link set v0 up; ip link set v1 up; ip link set lo up
ip -6 addr add 2001:db8:0:1::10/64 dev v0 nodad
ip -6 addr add 2001:db8:0:2::20/64 dev v1 nodad
sleep 1
"$B/shard-listener" -iface v1 -scope site -shard-bits 4 -source-mode ssm \
  -ssm-publishers-static 2001:db8:0:1::10,2001:db8:0:1::11 \
  -beacon-enabled=false -egress-addr '[::1]:9900' -metrics-addr '[::1]:9200' \
  -workers 1 >/dev/null 2>&1 &
L=$!
"$B/shard-proxy" -iface v0 -scope site -shard-bits 4 -source-mode ssm \
  -bind-source 2001:db8:0:1::10 -listen '[::1]' -metrics-addr '[::1]:9100' \
  -workers 1 >/dev/null 2>&1 &
P=$!
sleep 2
echo '$ ip -6 maddr show dev v1'
ip -6 maddr show dev v1 | grep -i 'ff05::b' | head -4
echo '$ cat /proc/net/mcfilter6'
head -1 /proc/net/mcfilter6
grep -i 'ff05000000000000000000000000000b000[0-1] ' /proc/net/mcfilter6 || grep -i v1 /proc/net/mcfilter6 | head -4
"$B/send-test-frames" -addr '[::1]:8725' -shard-bits 4 -count 16 -interval 20 >/dev/null 2>&1
sleep 1
echo '$ curl -s http://[::1]:9200/metrics | grep bsl_frames_received_total'
curl -s 'http://[::1]:9200/metrics' | grep '^bsl_frames_received_total'
kill $L $P
