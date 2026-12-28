#!/bin/sh
# The daemon command lines of Chapter 9, started together on dummy
# interfaces in a private network namespace to prove that every flag
# parses and every process stays up. Needs no privilege:
#   unshare -rn sh site-commands.sh /path/to/bin
set -e
B=${1:?directory with the built binaries}
ip link set lo up
ip link add eth1 type dummy; ip link set eth1 up multicast on
ip link add eth0 type dummy; ip link set eth0 up
for a in 2001:db8:0:1::10 2001:db8:0:2::40 2001:db8:0:2::20 2001:db8:0:2::30; do
  ip -6 addr add $a/64 dev eth1 nodad
done
ip -6 addr add 2001:db8:0:4::10/64 dev eth0 nodad
sleep 1

# proxy-1
"$B/shard-proxy" \
  -iface eth1 -scope site -source-mode ssm \
  -bind-source 2001:db8:0:1::10 \
  -shard-bits 4 -beef-shard-bits 4 \
  -listen '[2001:db8:0:4::10]' -udp-listen-port 8725 -tcp-listen-port 8725 \
  -beef-listen-port 8728 \
  -frag-mtu 1500 -egress-hoplimit 8 \
  -metrics-addr '[::1]:9100' >proxy.log 2>&1 &
P1=$!

# manifest-1
"$B/shard-manifest" \
  -iface eth1 -manifest-scope site -source-mode ssm \
  -shard-bits 4 \
  -publishers 2001:db8:0:1::10,2001:db8:0:1::11 \
  -announce-interval 30s \
  -metrics-addr '[::1]:9091' >manifest.log 2>&1 &
P2=$!

# retry-1
"$B/retry-endpoint" \
  -mc-iface eth1 -egress-iface eth1 -scope site -source-mode ssm \
  -bind-source 2001:db8:0:2::30 -nack-addr 2001:db8:0:2::30 -nack-port 9300 \
  -shard-bits 4 -beef-enabled -beef-shard-bits 4 \
  -ssm-publishers-static 2001:db8:0:1::10,2001:db8:0:1::11 \
  -beacon-tier 0 -beacon-scope site \
  -metrics-addr '[::1]:9400' >retry.log 2>&1 &
P3=$!

# listener-1
"$B/shard-listener" \
  -iface eth1 -scope site -source-mode ssm \
  -shard-bits 4 -beef-shard-bits 4 \
  -ssm-publishers-static 2001:db8:0:1::10,2001:db8:0:1::11 \
  -ssm-bootstrap-beacon 2001:db8:0:2::30,2001:db8:0:2::31 \
  -ssm-bootstrap-manifest 2001:db8:0:2::40 \
  -beef-topics tm_guide_files \
  -egress-addr '[::1]:9900' -egress-proto udp \
  -metrics-addr '[::1]:9200' >listener.log 2>&1 &
P4=$!

sleep 3
for p in $P1 $P2 $P3 $P4; do kill -0 $p; done
echo "all four running"
ss -Hlnu | awk '{print "udp", $4}' | grep -E ':(8[0-9]{3}|9[0-9]{3})$' | sort -u
ss -Hlnt | awk '{print "tcp", $4}' | sort -u
kill $P1 $P2 $P3 $P4
