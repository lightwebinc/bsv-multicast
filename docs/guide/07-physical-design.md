# Chapter 7: Physical design

**In this chapter** you will learn to:

- name every resource a frame crosses in a LAN and say how each one loses
  a frame
- write the requirements a switch must meet before you buy or reuse it
- choose link speeds, bonding and an MTU, and carry that MTU end to end
- size the receiving side of a host, where one flow lands on one queue
- separate the planes into VLANs and place each role
- pick a small, medium or large reference design and name its failure
  domains

Part II described what is in each packet. This part builds the network
those packets cross. This chapter is about boxes, links and queues.
Chapter 8, *Logical design*, is about roles, groups and joins.
Chapter 9, *Configuration*, turns both into commands.

## 7.1 What the traffic asks of a LAN

The traffic on the fabric has four properties that drive every physical
choice.

| Property | What it means for the LAN |
|---|---|
| It is IPv6 multicast over UDP | every device on the path must forward IPv6 multicast in hardware, and constrain it, or it floods |
| It is one way | a sender never learns that a frame was lost. Loss shows only at receivers, as a gap in sequence numbers |
| Each flow is numbered | frames of one source and group carry consecutive sequence numbers (Chapter 3, *Transaction frames and fragmentation*). A device that reorders a flow makes receivers see gaps that then close by themselves |
| Loss is repaired, not prevented | a receiver that sees a gap asks a retry endpoint for the missing frames (Chapter 5, *The object plane, gaps and repair*). Repair hides a small loss rate and is swamped by a large one |

The last row sets the goal. A LAN for this traffic is not designed to be
loss-free at any price. It is designed so that loss is rare, local and
visible, so that repair stays a small unicast trickle beside the
multicast flow.

## 7.2 Every resource on the path

![Every resource a frame crosses in a LAN](figures/fig-07-resources.svg)

*Figure 7-1. One frame crosses eight resources. Each is a place to
measure.*

This guide uses one method for every capacity and fault question: for
each resource on the path, check three things.

| Check | Question | A counter that answers it |
|---|---|---|
| **Utilization** | how busy is it? | port bit rate against link speed; CPU time of one core |
| **Saturation** | is work waiting, or being dropped for lack of room? | queue depth and queue drops; socket buffer drops |
| **Errors** | did it report a fault? | CRC errors, discards, checksum failures |

Check saturation and errors first. A resource can drop frames while its
average utilization looks low, because multicast arrives in bursts: a
block or a large object is cut into many fragments that leave the sender
back to back.

| Resource | Saturates when | You see |
|---|---|---|
| Proxy worker and send buffer | submissions arrive faster than workers stamp and send | the proxy's own drop counters; senders get backpressure on TCP lanes |
| Sender NIC transmit queue | the host offers more than the link carries | transmit queue drops on the host |
| Switch ingress buffer | rare; the ingress side seldom fills first | ingress discards |
| Switch multicast table | more groups, or more source and group pairs, than the table holds | groups flood to every port, or new joins are ignored |
| Switch egress queue | a burst to one port exceeds what the multicast queue of that port holds | egress queue drops **on that port only** |
| Receiver NIC queue | one flow outruns the one core that serves its queue | per-queue drops on the NIC |
| Socket receive buffer | the worker reads slower than frames arrive | receive buffer errors for UDP |
| Listener worker and reassembly | too many open reassemblies, or downstream delivery is slow | the listener's own counters |

Chapter 15, *Operating it*, gives the counters and alarms. The rest of
this chapter designs each resource so that it does not saturate first.

## 7.3 What a switch must do

A switch that cannot do the first three rows below is the wrong switch
for the fabric VLAN, whatever its speed.

| Requirement | Why |
|---|---|
| Forward IPv6 multicast in hardware | the fabric is IPv6 only. A switch that forwards IPv6 multicast in software, or treats it as broadcast, fails under the first burst |
| **MLDv2 snooping** | the switch listens to the hosts' group reports and sends each group only to the ports that asked. Without snooping every frame goes to every port in the VLAN. MLD version 1 snooping is not enough when hosts join for named sources: version 2 reports carry the source list |
| An **MLD querier** in the VLAN | snooping learns membership from reports, and hosts send reports in answer to queries. With no querier, membership ages out: depending on the switch, the groups then flood everywhere or go silent. In a routed design the router is the querier. In a single VLAN with no router, the switch (or a pair, one active) must be |
| Forwarding by IP group address | many switches forward multicast by destination MAC address, and the 32 low bits of the group address become the MAC address. Groups of this system differ only in their low 16 bits, so within one scope they map to distinct MAC addresses. The same index at two scopes (`FF05::B:3C` and `FF0E::B:3C`) maps to one MAC address, so a switch that forwards by MAC cannot tell them apart. A switch that forwards by IP group, and by source and group where it can, is exact |
| A multicast table large enough | count the groups in Section 7.4. Leave room: when the table is full, behavior is vendor-specific and never good |
| Per-port, per-queue drop counters you can read | the one fact you need in an incident is which port and which queue dropped |
| Enough buffer in the multicast egress queue | on many switches multicast shares a small queue set apart from unicast. A burst that a unicast queue would absorb is dropped there |
| A filter on the group range | an access list that admits only the fabric's groups (`FF05::B:0/112` at site scope) keeps other multicast out of the table and out of the hosts |
| Unknown multicast is dropped, not flooded | set the VLAN so that a group nobody joined goes nowhere, except to router ports |
| Link-local groups still flood | `FF02::/16` carries neighbor discovery and MLD itself. A switch that snoops these breaks IPv6 |

### What a multicast queue drop does

![What a multicast queue drop looks like](figures/fig-07-queue-drop.svg)

*Figure 7-2. One full egress queue. The sender and the other ports see
nothing.*

A switch makes one copy of a frame for each member port and puts each
copy in that port's egress queue. If one queue is full its copy is
dropped. Three things follow.

1. **The loss is local.** Receivers on other ports got their copies.
2. **The loss is shared.** Every receiver behind the full port, and behind
   any switch below it, misses the same frame and sees the same gap.
3. **The sender cannot see it.** Nothing comes back up a multicast tree.

So the rule for diagnosis is short: **a gap seen by several receivers at
once is a queue upstream of all of them.** Find the lowest port they
share and read its queue counters. A gap seen by one receiver alone is in
that host (Section 7.6).

> **Privacy and provenance.** Snooping means the switch knows which port
> wants which group, and with MLDv2 which sources. That is a record of
> which shards a host receives, not which topics or transactions it cares
> about: many topics share one group (Chapter 2, *Addressing scopes*).
> Treat the snooping table and the switch's logs as operational data
> about your receivers.

## 7.4 How many groups

The multicast table must hold every group in use at a scope, and on
switches that track sources, every source and group pair.

| Set | Count |
|---|---|
| Transaction shard groups | 2 to the power `shard_bits` of the transaction plane (at most 4,096) |
| BEEF shard groups | 2 to the power `shard_bits` of the BEEF plane |
| Service groups | subtree data, subtree announcements, beacon, block broadcast: 4 |
| Header egress group | 1, if a listener re-sends block headers locally |

With source-specific joins, multiply by the number of sources per group.
The shard groups and the block broadcast group are sent by every proxy;
the beacon group by every retry endpoint and manifest sender.

**Worked example.** A site runs both planes at `shard_bits` 4, with two
proxies, two retry endpoints and one manifest sender.

```text
groups          = 16 + 16 + 4            = 36
(S,G) entries   = (16 + 16 + 3) x 2      = 70    shard, subtree and block groups, two proxies
                + 1 x 3                  =  3    beacon group: two retry endpoints, one manifest sender
                                         = 73
```

Raising `shard_bits` by one doubles the shard groups. Check the table
size before you raise it, not after. Hosts have a matching limit: the
number of sources one socket may name for one group (Chapter 9).

## 7.5 Links, bonding and MTU

### Speed

Size a link for the burst, not the average. The burst on a receiver port
is the sum of what every source can send into the groups that port
joined, at the moment a large object is fragmented. Two rules keep bursts
from becoming drops:

- a receiver's link is at least as fast as the sender's, so a burst one
  proxy can emit fits the receiver's port
- where several proxies feed one receiver, the receiver's port carries
  their sum, or the proxies are paced

### Bonding

Bond for availability. Do not count on it for capacity.

A link aggregation group places each flow on one member link by hashing
header fields. All frames of one source and group hash to one member.
That keeps one flow's frames on one link, which is what you want, and
it means a
single heavy flow gets one member's capacity however many members the
bond has. More groups and more sources spread across members; one flow
does not.

When a host bonds to two switches (a multi-chassis pair), check two
things on the switch pair: that snooping state is shared between the two
switches, so a group joined through one is forwarded by both, and that
only one of them answers as querier.

### MTU

Fragments are sized by the sender, from one setting: the smallest MTU on
the path (Chapter 3, Section 3.7). There is no path MTU discovery for
multicast in practice, because a "packet too big" answer to a multicast
frame cannot be relied on to reach a sender, and the proxies do not use
one.

| Choice | Effect |
|---|---|
| 1500 everywhere (the baseline) | works on any Ethernet. Each fragment carries 1,348 bytes of an object |
| Jumbo frames (for example 9000) | fewer fragments for each large object, so fewer packets a second for the same bytes, and fewer chances to lose one fragment of an object. Every device and every host on the fabric VLAN must be set to the larger MTU. One port left at 1500 drops every large frame silently |
| A tunnel on the path | the tunnel's headers come out of the MTU. Set the sender's fragment size to the tunnel's inner MTU, not the local link's (Chapter 11, *The Internet at large*) |

Rules:

1. Pick one MTU for the fabric VLAN and set it on every port, every
   host interface and every routed interface between segments.
2. Set the proxies' fragment MTU to the smallest on any path their
   frames take, including paths to other sites.
3. Leave room for a VLAN tag: it is outside the IP MTU but inside the
   switch's frame size limit.
4. Test with a full-size frame end to end before trusting a new path.

## 7.6 The host

![The receive path inside a listener host](figures/fig-07-host-path.svg)

*Figure 7-3. One flow lands on one receive queue and is served by one
core.*

A switch is only half the receive path. The other half is inside the
listener's host, and it has one property that surprises people who size
by total core count.

**One flow, one queue.** A NIC spreads incoming packets across several
receive queues by hashing addresses and ports, so that several cores can
share the work. Every frame of one source and group has the same
addresses and ports, so the whole flow lands on one queue and is served
by one core. Adding cores does not help that flow. What spreads load is
more flows: more groups (a higher `shard_bits`) and more sources.

| Resource | Design choice |
|---|---|
| NIC receive queues | as many as cores that will serve the fabric; check that the NIC hashes IPv6 UDP on addresses and ports. Some hash UDP on addresses only by default |
| NIC ring size | large enough to hold a burst while the core is busy. Read the per-queue drop counter to know |
| Interrupt placement | keep the fabric NIC's interrupts on cores of the NUMA node the NIC is attached to, and run the daemon's workers there too. A frame that crosses NUMA nodes on its way to the worker pays for it on every packet |
| Socket receive buffer | the daemons ask for a buffer size; the kernel caps the request at a system-wide maximum. Raise the maximum (Chapter 9) or the request is silently cut |
| Workers | the daemons open several sockets on the same port, and the kernel keeps all frames of one source on one socket, so fragments of an object reach one worker in order |
| Power management | deep processor sleep states add wake-up delay to the first packets of a burst. Hosts on the fabric usually limit them |
| The sender side | a proxy binds one stable source address and sends from it. Give the transmit queue room for a burst of fragments |

A host that runs a virtual switch or a container network adds a second
switch inside the host. Everything in Section 7.3 applies to it:
snooping, a querier or static membership, and queue room. Chapter 12,
*Cloud*, covers this.

## 7.7 Separating the planes

![Planes separated into VLANs](figures/fig-07-planes.svg)

*Figure 7-4. One job for each VLAN.*

Put each kind of traffic in its own VLAN, with its own interface on the
hosts that need it.

| VLAN | Carries | Notes |
|---|---|---|
| **Fabric** | multicast frames, beacons, manifests, NACKs, repair | IPv6 only. Snooping and a querier here, and the group filter. The only VLAN with a multicast design |
| **Submit** | senders to proxies | unicast. This is where strangers arrive, so rate limits and admission live here |
| **Delivery** | listeners and edges to consumers | unicast lanes. Consumers never touch the fabric |
| **Management** | SSH, metrics, logs, time | not routed to the others |

Why separate:

- **Loss analysis.** On a fabric VLAN that carries nothing else, every
  queue drop is a multicast drop and every counter means one thing.
- **Containment.** A consumer or a sender that misbehaves fills its own
  VLAN's queues, not the fabric's.
- **Filtering.** The fabric VLAN admits one group range, UDP, and
  neighbor discovery. Anything else there is a fault or an attack.

Repair traffic stays on the fabric VLAN: a NACK and its answer travel
between the same hosts that share the groups.

> **Privacy and provenance.** Separation is also what keeps the fabric's
> source addresses meaningful. A receiver joins a group *for a source*.
> If only proxies can put frames on the fabric VLAN, a frame from a
> proxy's address was sent by that proxy's host. That is an underlay
> assurance, as strong as your VLAN boundaries; the proofs inside frames
> and objects do not depend on it.

## 7.8 Where each role goes

Chapter 1, *The network and its planes*, introduced the roles. This
is where they sit.

| Role | Interfaces | Placement |
|---|---|---|
| Ingress proxy | submit, fabric | as near the senders as the submit VLAN allows; at least two, each with its own fabric source address |
| Listener | fabric, delivery | one per delivery point; in pairs, on different switches |
| Retry endpoint | fabric | **upstream of anything that can drop.** A retry endpoint can only repair what it received itself. One that sits beside the proxy holds every frame; one that sits behind the same congested port as the listeners has the same gaps they have. Its beacons and multicast repairs are sent with a hop limit of 1 unless it is raised (`-egress-hoplimit`), so by default they do not cross routers. In a routed fabric put endpoints in each receiver segment and let them pass misses to endpoints beside the sources (Chapter 8, Section 8.6) |
| Manifest sender | fabric | anywhere on the fabric its readers can join it from. It sends a small periodic frame with a hop limit of 1 by default, which reaches its own segment only; raise it (`-egress-hoplimit`) when readers sit behind routers |
| Edge | fabric, delivery | a listener that also terminates topic interest from consumers (Chapter 6, *Topic interest*) |

A small site runs proxy, listener and retry endpoint together on one
host. That is a supported arrangement, with two cautions: the host's own
frames must reach its own retry endpoint without leaving the host, and its
listener must not join for its own proxy's source. Chapter 9 shows the
settings.

## 7.9 Three reference designs

### Small

![Small reference design](figures/fig-07-small.svg)

*Figure 7-5. One switch, two hosts with every role.*

| Point | Choice |
|---|---|
| Switching | one switch; snooping and querier on the fabric VLAN |
| Routing | none on the fabric; site or link scope |
| Hosts | two, each with proxy, listener and retry endpoint |
| Fails as one | the switch |
| Fits | a lab, a single rack, a branch that can wait for a spare |

### Medium

![Medium reference design](figures/fig-07-medium.svg)

*Figure 7-6. A switch pair; every host bonded to both; roles apart.*

| Point | Choice |
|---|---|
| Switching | two switches as one logical pair, snooping state shared, one active querier |
| Routing | none on the fabric, or one router pair as querier and as the way out to other sites |
| Hosts | two of each role, each bonded to both switches |
| Fails as one | nothing single. One switch, one link or one host of a role can fail |
| Fits | one site, one or a few racks |

### Large

![Large reference design](figures/fig-07-large.svg)

*Figure 7-7. Routed leaves and spines. Source-specific multicast end to
end.*

| Point | Choice |
|---|---|
| Switching | an access VLAN per rack with snooping; the leaf pair is its querier |
| Routing | leaves and spines route. PIM in source-specific mode on every routed link; no rendezvous point (Chapter 8) |
| Hosts | source racks hold proxies; receiver racks hold listeners, edges and a second tier of retry endpoints |
| Borders | a border pair carries the groups to other sites at global scope and holds the scope boundary |
| Fails as one | a rack, a spine or a border, each without ending service |
| Fits | a provider site, a campus, a multi-tenant data center |

Equal-cost paths in a routed fabric need one more check: every router
must pick its upstream toward a source the same way the unicast routing
does, because a multicast frame is accepted only from the interface that
leads back to its source. Chapter 8 returns to this.

## 7.10 A checklist

Before the first frame:

| # | Check |
|---|---|
| 1 | Every switch on the fabric VLAN forwards IPv6 multicast in hardware and snoops MLDv2 |
| 2 | Exactly one querier is active in every fabric VLAN, and a standby exists |
| 3 | Unknown multicast is dropped; `FF02::/16` is flooded |
| 4 | The multicast table holds the count of Section 7.4 with room to double |
| 5 | A filter admits only the fabric's group range |
| 6 | One MTU is set on every port, host and routed interface; a full-size frame has crossed every path |
| 7 | Per-port and per-queue drop counters are collected from every switch |
| 8 | Each host's fabric NIC hashes IPv6 UDP on addresses and ports; ring, buffer maximum and interrupt placement are set |
| 9 | Every proxy has its own stable fabric source address |
| 10 | Retry endpoints sit where they can receive what listeners may miss |
| 11 | No role exists only once; the two of a pair share no switch, link or power feed |
| 12 | Fabric, submit, delivery and management traffic are in separate VLANs |

## Summary

| Topic | Remember |
|---|---|
| Goal | loss that is rare, local and visible; repair as a trickle |
| Method | utilization, saturation, errors, for each resource; saturation and errors first |
| Switch | hardware IPv6 multicast, MLDv2 snooping, one querier, a group filter, readable queue counters |
| Queue drops | a full egress queue is a gap for every receiver behind that port and invisible to the sender |
| Table size | groups, times sources when joins name sources |
| Bonding | availability, not capacity: one flow rides one member |
| MTU | one value end to end; senders fragment to the smallest on the path |
| Host | one flow, one queue, one core; more flows spread, more cores do not |
| VLANs | one job each; the fabric VLAN carries only the fabric |
| Retry endpoints | upstream of what can drop, or they share the gap |

## Review questions

1. Three listeners on three ports of one access switch report the same
   gap at the same time. A fourth, on another access switch, reports
   none. Where do you look?
2. Why is MLD version 1 snooping not enough for a fabric that uses
   source-specific joins?
3. A fabric VLAN has snooping on and no querier. What happens, and when?
4. A site runs the transaction plane at `shard_bits` 6 and no BEEF plane,
   with three proxies and two retry endpoints, and no manifest sender.
   How many groups and how many source and group pairs must the table
   hold?
5. A listener host has 32 cores and drops frames on one NIC queue while
   31 cores are idle. Why, and what changes help?
6. You bond four links to a listener. How much of one heavy flow can it
   receive?
7. One switch port on the fabric VLAN was left at MTU 1500 when the rest
   went to 9000. What do the receivers behind it see?
8. Why does a retry endpoint on the same access switch as the listeners
   not help with a drop on that switch's uplink?
9. Which VLANs need a multicast design?

### Answers

1. At what the three share and the fourth does not: the uplink port of
   their access switch, or the upstream switch's egress queue toward it.
   Read the per-queue drop counters there.
2. Version 1 reports name only a group. A source-specific join is an
   MLDv2 report that names sources; a version 1 snooper either ignores
   it or cannot keep per-source state.
3. Hosts send reports in answer to queries. With none, the switch's
   learned membership times out after its aging interval. Then the
   groups either flood to all ports or stop, depending on the switch.
   It often works for a few minutes after hosts start, then fails.
4. Groups: 64 + 4 = 68. Pairs: (64 + 3) x 3 = 201 for the proxies' groups,
   plus 1 x 2 = 2 for the beacon group; 203.
5. All frames of one source and group hash to one receive queue and one
   core. Spread the load over more flows (more groups, more sources),
   enlarge the ring and the socket buffer to ride out bursts, and keep
   the queue's interrupt and the worker on the NIC's NUMA node.
6. One member link's worth. The bond hashes a flow to one member.
7. Whole frames and fragments larger than 1500 bytes never arrive.
   Small frames do. Large objects never complete, and the receivers
   NACK the same fragments again and again.
8. It is behind the same uplink, so it missed the same frames and has
   nothing to repair with. It must fall back to an endpoint upstream of
   the drop.
9. Only the fabric VLAN. The others carry unicast.

## Specifications

- [BRC-129](../brc-129-multicast-addressing.md) (group addressing), [BRC-130](../brc-130-fragmentation.md) (fragmentation), [BRC-126](../brc-126-retransmission-protocol.md) (repair),
  [BRC-148](../brc-148-shard-domain-beef-plane.md) (planes), in
  [docs/](../README.md)
- RFC 9777 (MLDv2), RFC 4541 (snooping switches), RFC 4604 and RFC 4607
  (source-specific multicast), RFC 7761 (PIM sparse mode), RFC 7346
  (multicast scopes), RFC 8815 (any-source multicast between domains)
