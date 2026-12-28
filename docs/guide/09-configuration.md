# Chapter 9: Configuration

**In this chapter** you will learn to:

- prepare a Linux host for the fabric: kernel settings, MLD, firewall
- do the same on a FreeBSD host
- configure a router for PIM in source-specific mode on the fabric's
  groups
- say what to configure on any switch, whatever its command language
- start each daemon with the network settings of your plan
- look up any default port
- verify a fabric from the bottom up, and read what each command shows

The chapter configures the site numbered in Chapter 8, *Logical
design*, Section 8.9. Every address is from a documentation range;
replace them with your own plan.

| Host | Fabric address | Role |
|---|---|---|
| `proxy-1`, `proxy-2` | `2001:db8:0:1::10`, `::11` | ingress proxies; also `2001:db8:0:4::10`, `::11` on the submit segment |
| `manifest-1` | `2001:db8:0:2::40` | manifest sender, on the receivers' segment here (Section 9.3 says when to put it elsewhere) |
| `listener-1`, `listener-2` | `2001:db8:0:2::20`, `::21` | listeners |
| `retry-1`, `retry-2` | `2001:db8:0:2::30`, `::31` | retry endpoints |
| `r1` | `2001:db8:0:1::1`, `2001:db8:0:2::1` | router between the two fabric segments |

Fabric: site scope, group ID `0x000B`, both planes at `shard_bits` 4,
source-specific joins, MTU 1500. On each host `eth1` is the fabric
interface.

The files and scripts shown here are kept beside the guide in
`tools/examples-ch07-09/`.

## 9.1 A Linux host

### Kernel settings

```ini
# /etc/sysctl.d/60-fabric.conf
net.core.rmem_max = 268435456
net.core.rmem_default = 67108864
net.core.wmem_max = 268435456
net.core.wmem_default = 67108864
net.core.netdev_max_backlog = 1000000
net.ipv6.conf.all.force_mld_version = 2
net.ipv6.mld_max_msf = 64
net.ipv6.conf.all.accept_ra = 0
```

| Setting | What it does | Why |
|---|---|---|
| `net.core.rmem_max` | the largest receive buffer a socket may ask for | the daemons ask for a large buffer; the kernel silently cuts the request to this value |
| `net.core.rmem_default` | the buffer a socket gets if it does not ask | covers tools and tests |
| `net.core.wmem_max`, `wmem_default` | the same for sending | a proxy sends a large object as a burst of fragments |
| `net.core.netdev_max_backlog` | packets one core may hold between the NIC and the protocol stack | room for a burst while the core is busy |
| `net.ipv6.conf.all.force_mld_version` | 2 pins MLDv2 | a host that falls back to version 1, because it heard a version 1 query, can no longer send source lists |
| `net.ipv6.mld_max_msf` | how many sources one socket may name for one group (default 64) | raise it above the number of sources per group in your plan. A join past the limit fails |
| `net.ipv6.conf.all.accept_ra` | 0 ignores router advertisements | fabric hosts are numbered by plan, not by advertisement. Leave it on if you rely on advertisements for a default route |

The buffer values above are the ones the project's public host roles
set. They are ceilings, not targets: measure before you change them
(Chapter 7, *Physical design*, Section 7.2).

Apply with `sysctl --system`.

### Interface

Set the planned MTU, a static address, and for a multicast source, make
sure the address is not a temporary one.

```sh
ip link set dev eth1 mtu 1500 up
ip -6 addr add 2001:db8:0:2::20/64 dev eth1
ip -6 route add 2001:db8:0:1::/64 via 2001:db8:0:2::1 dev eth1
```

A receiver needs its unicast routes as well: NACKs and their answers
are unicast.

### How a join is made

There is no command that makes a host join a group for a source. A
process joins by a socket option (`MCAST_JOIN_SOURCE_GROUP`, RFC 3678),
once per source and group, and the kernel then sends the MLDv2 report.
The membership lasts as long as the socket. The daemons do this
themselves; you do not pre-join anything.

To see the joins a running listener holds:

```console
$ ip -6 maddr show dev v1
	inet6 ff05::b:fffe
	inet6 ff05::b:f
	inet6 ff05::b:e
	inet6 ff05::b:d
$ cat /proc/net/mcfilter6
Idx Device                Multicast Address                   Source Address    INC    EXC
  2     v1 ff0500000000000000000000000bfffe 20010db8000000010000000000000010      1      0
  2     v1 ff0500000000000000000000000bfffe 20010db8000000010000000000000011      1      0
  2     v1 ff0500000000000000000000000b000f 20010db8000000010000000000000010      1      0
  2     v1 ff0500000000000000000000000b000f 20010db8000000010000000000000011      1      0
```

(The first lines of each, from the demonstration script below, where the
fabric interface is a virtual one named `v1`.)

`ip -6 maddr` lists groups and **never shows sources**. Only
`/proc/net/mcfilter6` shows the source filter: one line per source and
group, with `INC` 1 for an include-mode join. A group that appears in
the first list and not in the second was joined for any source.

`tools/examples-ch07-09/join-demo.sh` produces this output on a pair of
virtual interfaces without any privilege, and sends sixteen frames
across.

### Firewall

A listener's host firewall, as an nftables table. The rule set admits
neighbor discovery and MLD, the fabric's groups on the two fabric
ports, repair answers from the known retry endpoints, and management.
It lets NACKs out and nothing else onto the fabric.

```nft
table inet fabric_listener {
    set retry_endpoints {
        type ipv6_addr
        elements = { 2001:db8:0:2::30, 2001:db8:0:2::31 }
    }

    set management {
        type ipv6_addr
        flags interval
        elements = { 2001:db8:0:f::/64 }
    }

    chain input {
        type filter hook input priority 0; policy drop;

        ct state established,related accept
        ct state invalid drop
        iifname "lo" accept

        # The fabric is IPv6 only.
        iifname "eth1" meta nfproto ipv4 counter drop

        # Neighbor discovery and MLD. Without these the host cannot join.
        icmpv6 type {
            nd-neighbor-solicit, nd-neighbor-advert,
            nd-router-solicit, nd-router-advert,
            mld-listener-query, mld-listener-report,
            mld-listener-done, mld2-listener-report,
            echo-request, echo-reply,
            packet-too-big, parameter-problem, time-exceeded
        } accept

        # Multicast frames and manifests (9001), beacons (9300).
        iifname "eth1" ip6 daddr ff05::b:0/112 udp dport { 9001, 9300 } accept

        # Repair answers. Stated outright: a reply to a NACK is not always
        # matched by connection tracking.
        iifname "eth1" ip6 saddr @retry_endpoints meta l4proto udp accept

        # Management: SSH and the metrics endpoint.
        iifname != "eth1" ip6 saddr @management tcp dport { 22, 9200 } accept

        counter drop
    }

    chain forward {
        type filter hook forward priority 0; policy drop;
    }

    chain output {
        type filter hook output priority 0; policy drop;

        ct state established,related accept
        oifname "lo" accept
        icmpv6 type {
            nd-neighbor-solicit, nd-neighbor-advert, nd-router-solicit,
            mld-listener-report, mld-listener-done, mld2-listener-report,
            echo-request, echo-reply, packet-too-big
        } accept

        # NACKs to the retry endpoints, and nothing else, leave by the fabric.
        oifname "eth1" ip6 daddr @retry_endpoints udp dport 9300 accept
        oifname "eth1" counter drop

        # Delivery to consumers and everything else, off the fabric.
        oifname != "eth1" accept
    }
}
```

Points that are easy to get wrong:

| Point | Why |
|---|---|
| MLD is ICMPv6 | a firewall that drops ICMPv6 on the fabric interface stops the host from answering queries. The join works at first, then the switch or router ages it out |
| Multicast is not "established" | connection tracking does not match a multicast frame to anything the host sent. It needs its own accept rule |
| Repair answers get their own rule | an answer comes from a retry endpoint's address, and a repaired frame may arrive on the group instead. Do not depend on connection tracking for either |
| Match the group range, not all multicast | `ff05::b:0/112` keeps other groups out of the daemons' sockets |
| Filter by source on a source-specific fabric | optional here, because the join already names sources and the kernel filters by them. Add `ip6 saddr` on the multicast rule if you want the firewall to count strangers |

A proxy's table (`tools/examples-ch07-09/proxy.nft`) is the mirror
image: it admits submissions on the submit interface from the senders'
prefix and lets frames out to `ff05::b:0/112` from the one
bound source address only.

One thing to know when you write it: the proxy's `-listen` address
applies to its TCP lanes. **Its UDP submit socket listens on every
address**, so restrict UDP submissions to the submit interface in the
firewall.

## 9.2 A FreeBSD host

FreeBSD hosts take part as multicast senders and receivers in the same
way: the daemons join with the same socket option, and the kernel
speaks MLDv2.

A listener's rule set for pf. It was not loaded on a FreeBSD host here:
it follows the public listener role's template, and the `ifmcstat` and
sysctl lines in the table below were not run either. Check it with
`pfctl -nf /etc/pf.conf` before use.

```pf
# /etc/pf.conf for a listener on FreeBSD. vtnet1 is the fabric interface.
fabric_if = "vtnet1"
table <retry_v6> const { 2001:db8:0:2::30, 2001:db8:0:2::31 }
table <mgmt_v6> const { 2001:db8:0:f::/64 }

set skip on lo0
block all

# The fabric is IPv6 only.
block quick on $fabric_if inet

# Neighbor discovery and MLD. Without these the host cannot join.
pass quick inet6 proto icmp6

# Multicast frames and manifests (9001), beacons (9300).
pass in quick on $fabric_if inet6 proto udp to ff05::b:0/112 port { 9001, 9300 } keep state

# NACKs out, repair answers in.
pass out quick on $fabric_if inet6 proto udp to <retry_v6> port 9300 keep state
pass in  quick on $fabric_if inet6 proto udp from <retry_v6> keep state

# Management, and delivery to consumers, off the fabric.
pass in  quick on ! $fabric_if inet6 proto tcp from <mgmt_v6> to any port { 22, 9200 } keep state
pass out quick on ! $fabric_if keep state
```

Differences from Linux to plan for:

| Topic | FreeBSD |
|---|---|
| Interface names | by driver: `vtnet1`, `ix0`, and so on |
| Persistent addresses | `ifconfig_vtnet1_ipv6` in `/etc/rc.conf` |
| Source filter limits | the `net.inet6.ip6.mcast` sysctl tree holds the limits on sources per group and per socket; raise them as you would `mld_max_msf` |
| Seeing joins | `ifmcstat -i vtnet1 -f inet6` lists groups and, in MLDv2 mode, their sources |
| Firewall reload | `pfctl -f /etc/pf.conf`; inspect with `pfctl -sr` |

**Routing multicast on FreeBSD is a separate matter.** This chapter
covers FreeBSD as a *host* on the fabric. Whether a FreeBSD router can
carry these groups in source-specific mode depends on its PIM daemon
letting you set the source-specific range to `FF0X::B`, as Section 9.3
does on FRR. Check that before you plan a FreeBSD box as a fabric
router.

## 9.3 A router: FRR with PIM and MLD

`r1` joins the source segment and the receiver segment. FRR's `pim6d`
does both jobs: PIM toward other routers, MLD toward hosts. Enable
`zebra` and `pim6d` in `/etc/frr/daemons`.

This configuration was not loaded on a router here; each command is in
FRR's PIMv6 reference and present in `pim6d` 10.5. Load it on a test
router and read `show running-config` back before you trust it. The same
holds for the `vtysh` commands of rung 4 in section 9.7.

```frr
frr defaults traditional
hostname r1
!
ipv6 prefix-list FABRIC-SSM seq 10 permit ff05::b:0/112
ipv6 prefix-list FABRIC-SSM seq 20 permit ff0e::b:0/112
!
ipv6 prefix-list FABRIC-GROUPS seq 10 permit ff05::b:0/112 le 128
ipv6 prefix-list FABRIC-GROUPS seq 20 permit ff0e::b:0/112 le 128
!
router pim6
 ssm prefix-list FABRIC-SSM
exit
!
interface eth1
 description source segment: proxies
 ipv6 address 2001:db8:0:1::1/64
 ipv6 pim
exit
!
interface eth2
 description receiver segment: listeners, retry endpoints, manifest
 ipv6 address 2001:db8:0:2::1/64
 ipv6 pim
 ipv6 mld
 ipv6 mld version 2
 ipv6 multicast boundary oil FABRIC-GROUPS
exit
!
```

Line by line:

| Lines | Meaning |
|---|---|
| `ipv6 prefix-list FABRIC-SSM` | the group ranges this router treats as source-specific |
| `router pim6` / `ssm prefix-list FABRIC-SSM` | **the line this system needs.** Without it the router treats `FF05::B` groups as any-source and looks for a rendezvous point (Chapter 8, Section 8.4) |
| `ipv6 pim` on `eth1` | the router is first hop for the sources here. No MLD is needed where there are only sources |
| `ipv6 pim` and `ipv6 mld` on `eth2` | the router is last hop and querier for the receivers here |
| `ipv6 mld version 2` | the default, written out because source lists depend on it |
| `ipv6 multicast boundary oil FABRIC-GROUPS` | joins and reports for any group outside the list are ignored on this interface |

Notice what is absent: no rendezvous point, no bootstrap configuration,
no static group joins.

With more than one router, add `ipv6 pim` to each link between routers
and make sure every router has a unicast route to both fabric segments.
The multicast tree follows those routes backward.

A proxy must emit with a hop limit greater than 1 to cross `r1`. The
default is 1, which never leaves the segment. Section 9.5 sets it.

The retry endpoints and the manifest sender are multicast sources too,
of beacons, multicast repairs and manifests. Both take
`-egress-hoplimit`, with the same meaning as the proxy's, and **its
default is 1**: what they send to a group stays on their own segment
unless the setting is raised. (The setting is in `retry-endpoint` from
v1.23.0 and `shard-manifest` from v0.6.0; a build before those always
sends with 1.) NACKs and unicast repair answers are ordinary unicast and
cross routers freely.

That gives two right placements for each.

| Daemon | On the receivers' segment, hop limit 1 | Elsewhere, hop limit raised |
|---|---|---|
| Retry endpoint | the usual choice: nearest the listeners, and nothing it sends needs a tree through a router | an endpoint beside the proxies, on the upstream side of whatever drops, whose beacons the receivers must hear directly. The routers then carry its (S,G) state as they do a proxy's |
| Manifest sender | right for a site with one receiver segment | right when readers sit on several segments, the proxies among them: one pair of senders, placed anywhere on the fabric, serves them all |

This plan keeps both on the receivers' segment with the default, so the
only sources `r1` forwards for are the two proxies.

## 9.4 A switch, in any language

Every vendor words these differently. The six things to configure are
the same.

| # | Configure | On |
|---|---|---|
| 1 | MLD snooping, version 2 | the fabric VLAN |
| 2 | A querier, with a source address, if no router is the querier | one switch in the VLAN, with a standby |
| 3 | Drop unregistered multicast; keep flooding `FF02::/16` | the fabric VLAN |
| 4 | Router ports learned, or set by hand toward routers | uplinks |
| 5 | An access list that admits UDP to the fabric's group range and neighbor discovery | host ports |
| 6 | The planned MTU | every port in the VLAN |

Then find, and write in your runbook, the commands that show: the
snooping groups with their member ports and sources; the elected
querier; the per-port, per-queue drop counters.

### Illustration: a Linux bridge

A Linux bridge is a software switch, and its commands show each item
plainly.

```sh
ip link add br0 type bridge
ip link set br0 type bridge mcast_snooping 1 mcast_mld_version 2 mcast_querier 1
ip link set eth5 master br0
bridge link set dev eth5 mcast_flood off
ip link set br0 up
bridge mdb show
```

| Command | Item |
|---|---|
| `mcast_snooping 1 mcast_mld_version 2` | 1 |
| `mcast_querier 1` | 2. The bridge needs an IPv6 address of its own to send queries from |
| `bridge link set dev eth5 mcast_flood off` | 3, for one port |
| `bridge mdb show` | the group table: one line per group, port and, for source-specific entries, source |

### Illustration: a hardware switch

On a typical campus or data center switch the same items read roughly
like this. **This is a sketch of the shape, not the syntax of any one
product.** Take the exact words from your platform's reference.

```text
vlan 10
  name fabric
  mtu 1500
ipv6 mld snooping
ipv6 mld snooping vlan 10
ipv6 mld snooping vlan 10 version 2
ipv6 mld snooping vlan 10 querier address fe80::1
ipv6 mld snooping vlan 10 drop-unregistered
ipv6 access-list FABRIC-IN
  permit icmpv6 any any
  permit udp any ff05::b:0/112
  deny ipv6 any ff00::/8
  permit ipv6 any any
interface range host-ports
  switchport access vlan 10
  ipv6 traffic-filter FABRIC-IN in
```

The access list's order matters: neighbor discovery and MLD (ICMPv6)
first, then the fabric's groups, then deny every other multicast, then
unicast.

## 9.5 The daemons' network settings

Every daemon takes the same four settings for the fabric, and they must
agree across the fabric.

| Setting | Flag | In the plan |
|---|---|---|
| Scope | `-scope` | `site` |
| Group ID | `-mc-group-id` | `0x000B` (the default) |
| Join type | `-source-mode` | `ssm` |
| Shard bits | `-shard-bits`, `-beef-shard-bits` | 4 and 4 |

### An ingress proxy

```sh
shard-proxy \
  -iface eth1 -scope site -source-mode ssm \
  -bind-source 2001:db8:0:1::10 \
  -shard-bits 4 -beef-shard-bits 4 \
  -listen '[2001:db8:0:4::10]' -udp-listen-port 8725 -tcp-listen-port 8725 \
  -beef-listen-port 8728 \
  -frag-mtu 1500 -egress-hoplimit 8
```

| Flag | Meaning |
|---|---|
| `-iface` | the interface (or several) frames leave by |
| `-bind-source` | the source address of every frame. Required in source-specific mode, and unique to this proxy |
| `-listen`, the listen ports | the submit side. The subtree and block lanes (`-subtree-listen-port`, `-block-listen-port`) are off unless set, and belong on an interface only trusted senders reach |
| `-frag-mtu` | the smallest MTU on any path the frames take (Chapter 7, Section 7.5) |
| `-egress-hoplimit` | the IPv6 hop limit of outgoing frames. **The default is 1**, which a router will not forward. Set it to at least the number of routers on the longest path, plus one |

### A listener

```sh
shard-listener \
  -iface eth1 -scope site -source-mode ssm \
  -shard-bits 4 -beef-shard-bits 4 \
  -ssm-publishers-static 2001:db8:0:1::10,2001:db8:0:1::11 \
  -ssm-bootstrap-beacon 2001:db8:0:2::30,2001:db8:0:2::31 \
  -ssm-bootstrap-manifest 2001:db8:0:2::40 \
  -beef-topics tm_guide_files \
  -egress-addr '[2001:db8:0:3::50]:9100' -egress-proto udp
```

| Flag | Meaning |
|---|---|
| `-ssm-publishers-static` | the proxies' source addresses: the sources joined for the shard groups and block broadcast. Addresses or DNS names |
| `-ssm-bootstrap-beacon` | the retry endpoints' addresses: the sources joined for beacons |
| `-ssm-bootstrap-manifest` | the manifest senders' addresses |
| `-shard-include` | which transaction shards to join (empty means all) |
| `-beef-topics` | the topics to take from the BEEF plane; the listener works out their groups |
| `-egress-addr`, or the `-lane-*` flags | where received objects go, off the fabric |
| `-local-source` | on a host that also runs a proxy: that proxy's source address, left out of every join |

### A retry endpoint

```sh
retry-endpoint \
  -mc-iface eth1 -egress-iface eth1 -scope site -source-mode ssm \
  -bind-source 2001:db8:0:2::30 -nack-addr 2001:db8:0:2::30 -nack-port 9300 \
  -shard-bits 4 -beef-enabled -beef-shard-bits 4 \
  -ssm-publishers-static 2001:db8:0:1::10,2001:db8:0:1::11 \
  -beacon-tier 0 -beacon-scope site
```

| Flag | Meaning |
|---|---|
| `-bind-source` | the source of its beacons, so listeners can name it in their bootstrap list |
| `-nack-addr`, `-nack-port` | the unicast address and port it announces for NACKs |
| `-beacon-tier` | 0 is tried first; higher tiers are fallbacks |
| (no flag) | beacons always go to port 9300; a listener's `-beacon-port` must stay at that default |
| `-egress-hoplimit` | the IPv6 hop limit of its beacons and multicast repairs. The default is 1; raise it only when listeners behind a router must hear this endpoint |
| `-proxy-enabled`, `-upstream-retry-endpoints` | on a higher tier: pass a miss to a lower tier |
| `-tee-listen` | on a host that also runs a proxy or listener: a loopback address where that process hands over its frames, since a host does not reliably receive its own multicast |

### A manifest sender

```sh
shard-manifest \
  -iface eth1 -manifest-scope site -source-mode ssm \
  -shard-bits 4 \
  -publishers 2001:db8:0:1::10,2001:db8:0:1::11 \
  -announce-interval 30s
```

| Flag | Meaning |
|---|---|
| `-publishers` | the proxies' source addresses, as the manifest lists them |
| `-announce-interval` | time between manifests |
| `-egress-hoplimit` | the IPv6 hop limit of its manifests. The default is 1; raise it when a reader sits behind a router |

Reading manifests is off by default in the proxy and the listener
(`-manifest-consumer-enabled`). When it is on, a layout is taken up only
once two different senders announce it (`-pilot-quorum`, default 2), so
run two manifest senders if anything is to act on them.

`tools/examples-ch07-09/site-commands.sh` starts these four command
lines together on stand-in interfaces and checks that each stays up.

### An interest relay

A relay is not on the fabric. It listens for topic interest from hosts
below and announces upward:

```sh
interest-relay -listen '[::]:8729' -allow 2001:db8:0:3::/64 \
  -upstream '[2001:db8:0:3::20]:8729'
```

## 9.6 Ports

This table is the reference for the guide. Every value is a default in
the public code, or a number fixed by the lane numbering page; each can
be changed by the flag named.

### On the fabric

| Port | Transport | What | Set by |
|---|---|---|---|
| 9001 | UDP, multicast | frames on every shard and service group; shard manifests on the beacon group | proxy `-egress-port`, listener `-listen-port`, retry endpoint `-listen-port` and `-egress-port`, manifest `-port` |
| 9300 | UDP, multicast | retry endpoint beacons, on the beacon group | the retry endpoint always sends beacons to 9300; the listener's `-beacon-port` (default 9300) must stay 9300 |
| 9300 | UDP, unicast | NACKs to a retry endpoint, and its answers | retry endpoint `-nack-port`; announced in each beacon |

### Submitting to a proxy

| Port | Transport | What | Set by |
|---|---|---|---|
| 8725 | UDP | transactions | `-udp-listen-port` (on by default) |
| 8725 | TCP | transactions, and BEEF objects, on a reliable lane | `-tcp-listen-port` (off unless set) |
| 8726 | TCP | subtrees, privileged | `-subtree-listen-port` (off unless set) |
| 8727 | TCP | blocks, privileged | `-block-listen-port` (off unless set) |
| 8728 | TCP | BEEF objects on a lane of their own | `-beef-listen-port` (off unless set) |

### Topic interest

| Port | Transport | What | Set by |
|---|---|---|---|
| 8729 | UDP | topic interest, the same number at every hop | relay `-listen` |

### Delivery to consumers

The edge or listener dials these; the consumer listens.

| Port | Transport | What |
|---|---|---|
| 8725 | TCP | the consumer's transaction lane |
| 9143 | TCP | subtree lane |
| 9144 | TCP | block lane |
| 9171 | TCP | BEEF delivery lane |
| 9172 | TCP | block header lane |
| 9100 | UDP | a listener's plain forwarding target when no lane is set (`-egress-addr`, default `127.0.0.1:9100`) |
| 9101 | UDP | a listener's block header stream when enabled (`-header-egress-addr`, default `127.0.0.1:9101`) |

### Management, never on the fabric

| Port | Transport | What |
|---|---|---|
| 9100 | TCP | proxy: metrics and health |
| 9200 | TCP | listener: metrics and health |
| 9400 | TCP | retry endpoint: metrics and health |
| 9091 | TCP | manifest sender: metrics and health |
| 9600 | TCP | interest relay: metrics and health |

Chapter 10, *Joining overlay services*, lists the ports of each
application.

## 9.7 Verifying, from the bottom up

![The verification ladder](figures/fig-09-ladder.svg)

*Figure 9-1. Climb from rung 1. Stop at the first rung that fails.*

### Rung 1: link and address

```sh
ip -d link show dev eth1
ip -6 addr show dev eth1
```

Check: state up, the planned MTU, the planned address, and on a sender
that the bound source address is present and not marked temporary or
tentative.

### Rung 2: the host joined

```sh
ip -6 maddr show dev eth1
cat /proc/net/mcfilter6
```

Check: every planned group is listed, and for a source-specific fabric
each group has one `mcfilter6` line per source with `INC` 1 (Section
9.1). No lines there means the daemon joined for any source: its
source list is empty or did not resolve.

### Rung 3: the switch

On the switch: the snooping table shows the group with this host's
port as a member, and a querier is elected for the VLAN. On a Linux
bridge:

```sh
bridge mdb show
```

Check the querier first. Its absence produces the most confusing
symptom of all: everything works for a few minutes after a restart and
then stops.

### Rung 4: the router tree

In `vtysh` on each router between source and receiver:

```text
show ipv6 pim neighbor
show ipv6 mld joins
show ipv6 pim upstream
show ipv6 mroute
```

| Command | Check |
|---|---|
| `show ipv6 pim neighbor` | a neighbor on every routed fabric link |
| `show ipv6 mld joins` | on the last hop: each group with each source, from the listeners |
| `show ipv6 pim upstream` | an `(S,G)` entry for each, joined toward the source |
| `show ipv6 mroute` | for each `(S,G)`: the incoming interface is the one that leads to the source, and the receiver's interface is in the outgoing list |

A `(*,G)` entry for a fabric group here means the source-specific range
is not configured on this router.

### Rung 5: frames arrive

```sh
tcpdump -ni eth1 'ip6 dst net ff05::b:0/112 and udp port 9001'
```

Check: datagrams to the planned groups, from the planned sources. If
frames arrive here and the daemon counts none, the host firewall or the
join is at fault (back to rung 2). The first four payload bytes of
every frame are `e3 e1 f3 e8` (Chapter 3, *Transaction frames and
fragmentation*).

### Rung 6: the daemon

```console
$ curl -s http://[::1]:9200/metrics | grep bsl_frames_received_total
bsl_frames_received_total{network_interface_name="v1",version="brc124",worker="0"} 16
```

(From the same demonstration script: sixteen test frames sent, sixteen
counted.)

Check: the received counter rises. Then the saturation and error
counters of the host, which should stay flat:

```sh
nstat -az Udp6InErrors Udp6RcvbufErrors
ethtool -S eth1
cat /proc/net/softnet_stat
```

| Counter | Means |
|---|---|
| `Udp6RcvbufErrors` | a socket receive buffer was full; a frame was dropped at the last step |
| per-queue drop counters in `ethtool -S` | the NIC dropped before the kernel saw the frame |
| second column of a `softnet_stat` row | that core's backlog was full |

Chapter 15, *Operating it*, turns these into alarms.

> **Privacy and provenance.** Each rung shows a different party a
> different thing. The switch and routers see which host wants which
> group from which source. A capture on the fabric sees frame headers
> and whatever the payload leaves in the clear. Only rung 6, on the
> host itself, sees what was delivered to whom. Keep access to each in
> step with what it reveals.

## 9.8 Common faults

| Symptom | Likely cause | Rung |
|---|---|---|
| Works after start, stops minutes later | no querier; or ICMPv6 blocked, so the host does not answer queries | 3, 2 |
| Nothing crosses the router | hop limit 1 on the sender | 5 |
| Router shows `(*,G)` and no traffic | the group range is not in the router's source-specific range | 4 |
| Joins fail with "no buffer space" at start | more sources than `mld_max_msf` allows | 2 |
| Groups listed, no source filters | the source list is empty or did not resolve | 2 |
| One new proxy is never heard | its address is missing from the receivers' source lists | 2 |
| Small frames arrive, large objects never complete | an MTU smaller than the sender's fragment size on the path | 1, 5 |
| Frames at the interface, none at the daemon | host firewall; or the daemon's port, scope or group ID differs from the sender's | 5, 6 |
| Objects missing with no gaps | shard bits differ between proxy and listener | 6 |
| Gaps on several listeners at once | a queue upstream of all of them | Chapter 7 |

## Summary

| Topic | Remember |
|---|---|
| Linux host | buffer ceilings, MLD version 2 pinned, source limit raised, ICMPv6 open |
| Seeing joins | `ip -6 maddr` shows groups; only `/proc/net/mcfilter6` shows sources |
| Firewall | multicast needs its own accept rule; so do repair answers |
| Router | PIM on fabric links, MLD at the last hop, and the `FF0X::B` ranges declared source-specific |
| Switch | snooping, querier, drop unregistered, group filter, MTU |
| Daemons | scope, group ID, join type and shard bits agree everywhere; each source binds its own address |
| Hop limit | 1 by default; raise it to cross routers |
| Ports | 9001 frames, 9300 beacons and NACKs, 872x submit, 8729 interest, 9xxx delivery |
| Verify | bottom up: link, host join, switch, router tree, frames, daemon |

## Review questions

1. `ip -6 maddr show dev eth1` lists `ff05::b:3`. Was it joined for a
   named source? How do you find out?
2. A listener host drops all ICMPv6 on its fabric interface. Describe
   what its operator sees over the first ten minutes.
3. Which single line of the router configuration is special to this
   system, and what happens without it?
4. A proxy on one segment and a listener on another are configured
   correctly, the router shows the `(S,G)` state, and no frame arrives.
   The proxy was started with default flags. What is wrong?
5. Why does the proxy's firewall restrict UDP port 8725 by interface
   when `-listen` already names an address?
6. Which ports must a listener's firewall accept on the fabric
   interface, and from whom?
7. A capture on the listener's fabric interface shows frames to
   `ff05::b:7` from `2001:db8:0:1::12`. The listener counts nothing for
   them. Why?
8. Two ports numbered 9300 appear in the port table. What is the
   difference?
9. In what order do you add a third proxy to a running source-specific
   fabric?

### Answers

1. `ip -6 maddr` cannot tell you. Look in `/proc/net/mcfilter6` for
   lines with that group: one line per source with `INC` 1 means a
   source-specific join; no line means any source.
2. The daemon starts and joins; the kernel sends its first reports
   (outgoing), so frames arrive. Queries from the querier are dropped,
   so the host never reports again. After the membership interval the
   switch or router removes it and the frames stop.
3. `ssm prefix-list FABRIC-SSM` under `router pim6`. Without it the
   router treats `FF05::B` groups as any-source, needs a rendezvous
   point, has none, and forwards nothing.
4. The hop limit. The default is 1, and a router does not forward a
   packet whose hop limit would reach zero. Set `-egress-hoplimit`.
5. Because `-listen` applies to the TCP lanes; the UDP submit socket
   listens on every address.
6. UDP 9001 and 9300 to the fabric's group range (from the proxies,
   the manifest sender and the retry endpoints), and UDP from the retry
   endpoints' addresses for repair answers. Plus ICMPv6 for neighbor
   discovery and MLD.
7. `::12` is not in the listener's source list. If the frames reach
   the interface at all, the switch is not filtering by source, but the
   kernel's source filter still drops them before the socket.
8. One is multicast: beacons sent to the beacon group. The other is
   unicast: NACKs sent to one endpoint's own address, and its answers.
9. Add its address to every receiver's source lists (and the manifest
   sender's publisher list), let the receivers join, then start the
   proxy and add it to the submit side.

## Specifications

- [BRC-129](../brc-129-multicast-addressing.md) (group addressing), [BRC-126](../brc-126-retransmission-protocol.md) (repair, beacons, NACK port),
  [BRC-130](../brc-130-fragmentation.md) (fragmentation), [BRC-139](../brc-139-shard-manifest.md) (shard manifest), [BRC-223](../brc-223-topic-interest.md) (topic
  interest), and [lane-numbering.md](../lane-numbering.md), in
  [docs/](../README.md)
- Daemon references:
  [shard-proxy](https://github.com/lightwebinc/shard-proxy),
  [shard-listener](https://github.com/lightwebinc/shard-listener),
  [retry-endpoint](https://github.com/lightwebinc/retry-endpoint),
  [shard-manifest](https://github.com/lightwebinc/shard-manifest),
  [interest-relay](https://github.com/lightwebinc/interest-relay)
- RFC 3678 (source filter socket interface), RFC 9777 (MLDv2), RFC 4541
  (snooping switches), RFC 4604 and RFC 4607 (source-specific
  multicast), RFC 7761 (PIM sparse mode)
