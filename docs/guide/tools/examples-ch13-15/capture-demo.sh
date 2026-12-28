#!/bin/sh
# Capture recipes of chapter 15, run on a veth pair in a private network
# namespace. Needs no privilege:
#   unshare -rn sh capture-demo.sh /path/to/bin
# where bin holds shard-proxy, shard-listener and send-test-frames.
set -e
B=${1:?directory with the built binaries}
T=$(mktemp -d)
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
# -Z root: a capture inside a user namespace cannot change the file owner.
# Recipe 1: every frame of the system, by its four magic bytes. In an IPv6
# packet with no extension header the UDP payload starts at byte 48.
tcpdump -Z root -ni v1 -c 4 -w "$T/magic.pcap" 'ip6 and udp and ip6[48:4] = 0xe3e1f3e8' >/dev/null 2>&1 &
C1=$!
# Recipe 2: transaction frames only (frame version 0x02 at payload byte 6).
tcpdump -Z root -ni v1 -c 4 -w "$T/tx.pcap" 'ip6 and udp and ip6[48:4] = 0xe3e1f3e8 and ip6[54] = 0x02' >/dev/null 2>&1 &
C2=$!
# Recipe 3: one shard group.
tcpdump -Z root -ni v1 -c 1 -w "$T/group.pcap" 'ip6 dst net ff05::b:0/112 and udp' >/dev/null 2>&1 &
C3=$!
sleep 1
"$B/send-test-frames" -addr '[::1]:8725' -shard-bits 4 -count 16 -interval 20 >/dev/null 2>&1
sleep 2
kill $C1 $C2 $C3 2>/dev/null || true
wait $C1 $C2 $C3 2>/dev/null || true
echo "\$ tcpdump -ni v1 -c 4 'ip6 and udp and ip6[48:4] = 0xe3e1f3e8'"
tcpdump -Z root -nr "$T/magic.pcap" -t 2>/dev/null | head -4
echo "\$ tcpdump -ni v1 -c 4 'ip6 and udp and ip6[48:4] = 0xe3e1f3e8 and ip6[54] = 0x02'"
tcpdump -Z root -nr "$T/tx.pcap" -t 2>/dev/null | wc -l
echo "\$ tcpdump -nr magic.pcap -c 1 -x  (first 64 bytes of the UDP payload)"
tcpdump -Z root -nr "$T/magic.pcap" -c 1 -x -t 2>/dev/null | sed -n 2,8p
echo "\$ tshark -r magic.pcap -c 2 -T fields -e ipv6.src -e ipv6.dst -e udp.length -e data.data"
tshark -r "$T/magic.pcap" -c 2 -T fields -e ipv6.src -e ipv6.dst -e udp.length -e data.data 2>/dev/null | cut -c1-150
echo '$ curl -s http://[::1]:9200/metrics | grep -E "^bsl_(frames_received|gaps_detected|gaps_unrecovered)_total"'
curl -s 'http://[::1]:9200/metrics' | grep -E '^bsl_(frames_received|gaps_detected|gaps_unrecovered)_total' || true
echo '$ curl -s http://[::1]:9100/metrics | grep -E "^bsp_(packets_forwarded|packets_dropped|egress_errors)_total"'
curl -s 'http://[::1]:9100/metrics' | grep -E '^bsp_(packets_forwarded|packets_dropped|egress_errors)_total' || true
kill $L $P
