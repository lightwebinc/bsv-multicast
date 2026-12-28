# Chapter 8: Logical design

**In this chapter** you will learn to:

- place each role and say what it sends, what it joins and what it must
  be told
- choose shard bits and count the groups and joins that follow
- choose between any-source and source-specific joins, and between one
  snooped VLAN and routed segments
- follow a source-specific join from a listener to a proxy
- explain how repair is addressed and how retry endpoints are tiered
- give senders one address for several proxies without breaking the
  fabric's source addresses
- write a numbering plan for a site
- say, for each failure, who notices and what heals it

Chapter 7, *Physical design*, chose switches, links and queues. This
chapter decides what runs on them and how the pieces find each other.

## 8.1 The roles and what flows between them

![Logical roles and the groups between them](figures/fig-08-roles-groups.svg)

*Figure 8-1. Multicast in blue, one way. Unicast in gray.*

| Role | Sends | Joins | Must be told |
|---|---|---|---|
| **Ingress proxy** | frames to shard groups, subtree groups and block broadcast, from one bound source address | the beacon group, only if it reads manifests | scope, group ID, shard bits, its source address |
| **Listener** | NACKs, by unicast, to a retry endpoint; objects to consumers | shard groups it serves, subtree and block groups, the beacon group | the same scope, group ID and shard bits as the proxies; the sources to join for |
| **Retry endpoint** | beacons to the beacon group; repaired frames to the original group or straight to the asker | every group it caches | its tier; in source-specific mode, the sources |
| **Manifest sender** | the shard manifest to the beacon group | nothing | the layout it announces and the list of proxy sources |
| **Edge** | as a listener | as a listener, with the BEEF groups of the topics it serves | as a listener; plus who may ask |
| **Interest relay** | topic interest upward to an edge or another relay | nothing: it is off the fabric | its upstream |

Three things in the table shape the whole design.

1. **Only proxies, retry endpoints and the manifest sender put frames on
   the fabric.** That is a short list of source addresses, and Section
   8.4 uses it.
2. **Repair is unicast.** A listener sends a NACK to one endpoint's
   address and port. Nothing about repair needs a group join by the
   asker.
3. **Topic interest never rides the fabric.** A consumer tells its edge
   which topics it wants; the edge turns that into joins. Interest stops
   at the edge.

## 8.2 Shard bits

A plane with `shard_bits` *n* has 2 to the power *n* groups (Chapter 2,
*Addressing scopes*). Every proxy and every listener on a
fabric must use the same value for each plane. A listener with the wrong
value joins the wrong groups and files what it receives under the wrong
shard.

What the choice trades:

| More shard bits | Fewer shard bits |
|---|---|
| a receiver can take a finer slice: one topic's group carries less traffic it did not ask for | fewer groups to join, snoop and route |
| load spreads over more flows, so more NIC queues and cores share it (Chapter 7, Section 7.6) | fewer source and group entries in switches and routers |
| each flow is thinner, so one flow is less likely to saturate one queue | each receiver's join list, and its MLD reports, stay short |
| more state everywhere: 2 to the *n* groups times the number of sources | less selectivity: a receiver that wants one topic gets its whole shard |

A sound way to choose:

1. Start from the largest flow one receive queue can carry without
   drops, measured on your hosts.
2. Choose enough groups that no single group, at the busiest moment,
   exceeds it.
3. Check the group count against the multicast table of the smallest
   switch on the fabric, with sources multiplied in.
4. Leave one doubling in hand.

Changing shard bits on a running fabric moves every object to a new
group. The shard manifest (Chapter 4, *Block, subtree, header, manifest
and bundle frames*) can announce a successor layout so that senders emit
to both for a time. Plan the first value so that you seldom need this.

## 8.3 Any source or a named source

A receiver can join a group in two ways.

| | Any-source `(*,G)` | Source-specific `(S,G)` |
|---|---|---|
| The join says | "send me this group" | "send me this group **from this source**" |
| Host signaling | MLDv1 or MLDv2 | MLDv2 only |
| Across routers | needs a rendezvous point and shared trees, or flooding | a tree straight to the source; no rendezvous point |
| Between domains | not carried (RFC 8815) | carried |
| A stranger sends to the group | every member receives it | routers and snooping switches drop it; it has no join |
| The receiver must know | nothing but the group | the source addresses |
| Addresses | `FF0X::B:idx` | the same `FF0X::B:idx` (Chapter 2) |

**Recommendation: source-specific joins everywhere that leaves a single
VLAN, and inside one as well unless the equipment cannot do it.** The
cost is a list of sources to distribute. The return is a fabric on which
only the listed sources can deliver to a group, with no rendezvous point
to build, protect or lose.

The daemons take the choice as one setting (`asm` or `ssm`), and in
source-specific mode accept site and global scope.

### Where receivers get the source list

| Group | Sources | How a receiver learns them |
|---|---|---|
| Shard groups, block broadcast | the proxies' bound source addresses | a configured list of addresses or DNS names. The shard manifest also carries the list (Chapter 4), for implementations that take it from there |
| Subtree data and announcements | the proxies | a configured list; by default the same as above |
| Beacon group, beacons | the retry endpoints | a configured bootstrap list |
| Beacon group, manifests | the manifest senders | a configured bootstrap list |

DNS names in these lists are resolved at start and again at an interval.
In a source-specific fabric, adding a proxy is therefore two steps in
order: add its address to the lists the receivers use, then start it.
A proxy whose address no receiver joined for sends into silence.

A host has a limit on how many sources one socket may name for one
group. With many proxies, raise it (Chapter 9, *Configuration*).

> **Privacy and provenance.** The source list is the underlay's
> statement of who may speak on the fabric. It keeps a stranger's frames
> out of receivers' sockets at the first router or switch, which saves
> them work. It proves nothing by itself about who made an object: that
> comes from what the object carries (Chapter 13, *Privacy and
> provenance, end to end*).

## 8.4 One VLAN or routed

![Two ways to carry the groups](figures/fig-08-vlan-vs-routed.svg)

*Figure 8-2. The same addresses, frames and daemons. A different
network between them.*

### One snooped VLAN

All fabric hosts share one broadcast domain. The switch snoops MLD and a
querier keeps membership fresh (Chapter 7, Section 7.3). No router and
no PIM are involved. Joins may be of either kind; with source-specific
joins the switch should filter by source where it can.

Use link scope (`FF02`) only on a bench: a link-scope group can never be
routed later. Site scope (`FF05`) costs nothing extra in one VLAN and
keeps the door open.

### Routed, with PIM in source-specific mode

When the fabric spans routers, each router runs PIM. In source-specific
mode PIM needs very little.

| Needed | Not needed |
|---|---|
| PIM on every routed fabric interface | a rendezvous point |
| the fabric's group range in each router's source-specific range | a bootstrap router or any way to find a rendezvous point |
| MLDv2 on the interfaces that face receivers | register tunnels from first-hop routers |
| a unicast route back to every source | shared trees, or a switchover from shared to source trees |

The second row is the one configuration item special to this system.
Routers treat `FF3x::/32` as source-specific by default. This system's
groups are `FF0X::B`, so **each router must be told that
`FF05::B:0/112` (and `FF0E::B:0/112` at global scope) is a
source-specific range.** A router that was not told treats the groups as
any-source and looks for a rendezvous point that does not exist.

![A source-specific join, step by step](figures/fig-08-join-ladder.svg)

*Figure 8-3. The join travels toward the source. Frames come back down
the same path.*

1. The listener's kernel sends an MLDv2 report: include source S for
   group G.
2. The access switch records the group, the source and the port, and
   passes the report to its router ports.
3. The last-hop router looks up its unicast route to S and sends a PIM
   join for `(S,G)` to the neighbor on that route.
4. Each router on the way does the same, until the first-hop router,
   which is attached to S's segment, adds the interface the join came
   from.
5. Frames from S to G now follow the joins back. The access switch
   delivers them only to member ports.
6. The router queries periodically; the listener reports again; the
   state stays alive. When the listener leaves, or stops answering, the
   state is pruned.

**The reverse path rule.** A router accepts a frame from S only on the
interface its unicast routing uses to reach S. So the multicast tree is
the unicast routing table read backward, and three unicast faults become
multicast faults:

| Unicast fault | Multicast symptom |
|---|---|
| no route to the source's prefix on some router | joins stop there; the group never arrives beyond it |
| asymmetric routes, so the join goes one way and frames arrive another | frames are dropped at the router that sees them on the "wrong" interface |
| two proxies share one source address | routers cannot tell which way is back; one of them is never heard |

This is why every proxy has its own stable source address, even when
senders reach all the proxies through one shared address (Section 8.7).

### Scope boundaries

A site-scope group must not leave the site. Configure the boundary on
the border routers' outward interfaces, by filtering the group range
there. Global-scope groups cross the boundary, by source-specific joins
only. Chapter 11, *The Internet at large*, continues from the border
outward.

## 8.5 The service groups and local re-sending

Besides the shard groups, a listener joins the service groups its
consumers need (Chapter 2; Chapter 4).

| Group | Join it when |
|---|---|
| Block broadcast | always: it carries what every participant wants |
| Subtree data, subtree announcements | the consumers validate blocks or follow subtrees |
| Beacon | always, unless retry endpoints are configured by hand: beacons tell the listener where to send NACKs |

A listener can also **send**: it can re-emit what it received into
groups of another scope or group ID, for a second domain behind it, and
it can re-send block headers to a local header group. These are the
*egress groups*. Two rules keep them safe.

- An egress group belongs to the domain behind the listener. Give it a
  scope or a group ID apart from the fabric's, so that a frame can never
  re-enter the fabric it came from.
- The listener is then a source in that second domain, and everything in
  this chapter applies again there, with the listener in the proxy's
  place.

## 8.6 How repair is addressed

Chapter 5 describes repair on the wire. The design questions here are
where endpoints sit and how listeners find them.

**Finding them.** Each retry endpoint announces itself on the beacon
group: its unicast address and port for NACKs, a tier number, a
preference, and whether it repairs by multicast, by unicast or both. A
listener keeps the endpoints it has heard, ordered by tier, lowest
first, then by preference. A static list can replace or supplement the
beacons.

**Asking.** A NACK is a unicast UDP datagram to one endpoint. Before it
asks, a listener waits a short random time, so that many listeners
behind one drop do not all ask at once.

**Answering.** An endpoint that holds the frame can re-send it to the
original group, so that every listener with the same gap is repaired by
one answer, or send it by unicast to the asker. Multicast repair suits a
shared drop; unicast repair suits a single host's loss. An endpoint that
does not hold the frame says so, and the listener moves on.

**Tiers.** Listeners try the lowest tier number first and fall back to
higher ones. An endpoint can also pass a miss on to an upstream endpoint
itself, once, so that the listener need not know the upstream exists.

**Reach.** A retry endpoint's beacons and multicast repairs, and a
manifest sender's manifests, are sent with a hop limit of 1 unless it is
raised (`-egress-hoplimit`, Chapter 9): by default they stay on the
sender's segment. Unicast NACKs and unicast repairs cross
routers. So every segment with listeners needs an endpoint whose
beacons it can hear, or listeners with a configured endpoint list. An
endpoint or manifest sender with a raised hop limit is one more
multicast source for the routers to carry, like a proxy.

| Design | Endpoints | Behavior |
|---|---|---|
| One segment | two endpoints on the fabric segment | beacons heard by all; repair by multicast or unicast |
| Several segments | endpoints in each receiver segment, which pass misses to endpoints beside the proxies | listeners hear their own segment's beacons; a local miss is fetched from upstream by the endpoint |
| Between sites | each site's endpoints pass misses to the upstream site's | a site repairs its own losses and asks upstream only for what never arrived |

Placement rule, from Chapter 7: an endpoint repairs only what it
received. Put at least one tier upstream of every place that can drop.

**A host with both a proxy and a retry endpoint** hands its own frames
to its cache inside the host, because a host does not reliably receive
its own multicast. And a listener beside a proxy leaves that proxy's
source out of its joins, so it does not process the host's own output.

## 8.7 Ingress: one address for many proxies

Senders should not need a list of proxies. Two common designs give them
one address.

| Design | How | Failover |
|---|---|---|
| A shared (anycast) address | every proxy holds the same unicast address on a loopback and announces it by BGP; routing delivers each sender to the nearest proxy | a health check withdraws the route when the proxy is not ready; senders are routed to the next. Withdraw at the start of a drain, not at the end |
| A load balancer | one address in front of the proxies | the balancer's health checks. If it rewrites source addresses, the proxies must be told, because they stamp each flow from the sender's address |

**The shared address is for the submit side only.** On the fabric side
each proxy still sends from its own unique address. A proxy that sent
multicast from the shared address would fail the reverse path rule of
Section 8.4.

What receivers see when ingress fails over: a sender's frames now come
from another proxy, with a different source and a fresh sequence. A
listener treats that as a new flow and starts it clean. A submission the failed proxy took but
never sent is gone: nothing downstream knows of it. A sender that got no
answer on a reliable lane submits again, and consumers discard any
duplicate by object identity.

## 8.8 Where topic interest ends

Topic interest (Chapter 6) is the overlay's join. It ends at the edge.

| Hop | Carries |
|---|---|
| Host to interest relay | "I want these topics", as soft state that lapses unless refreshed |
| Relay to relay, or relay to edge | the union of what is below, as one sender |
| Edge to fabric | **MLD joins** for the BEEF shard groups of the topics asked for; nothing else |

So the fabric sees only group joins. Which topic inside a shard a
consumer wanted is known to its edge and to no router or switch.
A consumer's network needs no multicast at all: its lanes are unicast,
dialed by the edge, and its interest is a small unicast datagram.

## 8.9 A numbering plan

![A worked numbering plan for one site](figures/fig-08-numbering.svg)

*Figure 8-4. The site used in Chapter 9.*

A numbering plan for a site answers five questions.

| Question | This plan |
|---|---|
| Which prefix is each plane's segment? | source `2001:db8:0:1::/64`, receiver `2001:db8:0:2::/64`, delivery `2001:db8:0:3::/64`, submit `2001:db8:0:4::/64`, management `2001:db8:0:f::/64` |
| Which address does each multicast source bind? | proxies `::10` and `::11` in the source segment; retry endpoints `::30` and `::31` and the manifest sender `::40` in the receiver segment |
| Which scope and group ID? | site, `0x000B`: groups `FF05::B:idx` |
| Which shard bits for each plane? | 4 and 4: indices `0x0000` to `0x000F` and `0x1000` to `0x100F` |
| What is the source-specific range and the filter? | `FF05::B:0/112` on every router and in every switch filter |

Guidance for your own plan:

- **Give multicast sources fixed, memorable interface identifiers.**
  They appear in every receiver's join list, every router's state and
  every capture. Never let a source take a temporary or automatically
  changing address.
- **Keep sources in few prefixes.** Routers need a route back to each;
  filters are simpler with one or two prefixes to name.
- **Write the group ranges down beside the unicast plan.** A group
  range is an allocation like any other.
- **One group ID per fabric.** A second fabric on the same network (a
  test fabric, a private one) takes a different group ID and so shares
  no address with the first.

## 8.10 Failure analysis

![Failure domains of the logical design](figures/fig-08-failure-domains.svg)

*Figure 8-5. Nested domains. No domain holds the only copy of a role.*

| What breaks | Who notices, and how | How it heals | Design that limits it |
|---|---|---|---|
| One proxy | its senders: submissions fail or are rerouted | senders reach the next proxy; listeners start a new flow | two or more proxies; a shared submit address with health-checked withdrawal |
| One listener | its consumers: a lane closes | the twin listener keeps delivering | listeners in pairs on different switches; consumers accept from both and drop duplicates |
| One retry endpoint | listeners: its beacons stop, NACKs go unanswered | listeners use the next endpoint or tier | two per tier |
| All retry endpoints | listeners: gaps are found and never repaired | none until one returns; gaps expire as unrecovered | tiers in different failure domains |
| The manifest sender | nobody at once: receivers keep the last layout until its lifetime ends | restart it; receivers with configured values are unaffected | two senders announcing the same layout |
| The querier | listeners, minutes later: groups flood or fall silent as membership ages out | the standby querier takes over | a standby; an alarm on querier absence, not on its symptom |
| A switch egress queue fills | every listener behind the port: the same gaps | repair, while the cause is found | Chapter 7: queue room, pacing, link speed |
| A router or link in the tree | every listener downstream: a burst of gaps, then silence until rerouted | unicast routing converges; the next periodic join rebuilds the tree; repair fills the hole | redundant paths; fast unicast convergence |
| A source's unicast route is lost | listeners beyond that router: the group stops with no gaps reported after the last frame | restore the route | sources in few, well-announced prefixes |
| A source address is used twice | some listeners never hear one of the two | give each source its own address | the numbering plan |
| Shard bits differ between a proxy and a listener | that listener's consumers: objects missing or misfiled, no gaps | make them match | one source of truth for the layout; the manifest as a check |
| The source list is stale | listeners: a new proxy's frames never arrive | add the source, then start the proxy | the two-step order of Section 8.3 |

Two rows have no gap to alarm on: a lost route to a source, and a group
that falls silent. A receiver cannot tell a silent source from a broken
tree by sequence numbers alone. Watch for silence as well as for gaps
(Chapter 15, *Operating it*).

## Summary

| Topic | Remember |
|---|---|
| Who sends on the fabric | proxies, retry endpoints, the manifest sender. Nobody else |
| Shard bits | the same on every proxy and listener; more bits spread load and cost state |
| Join type | source-specific unless you cannot; the same addresses either way |
| Source list | configured (or from the manifest); add the source before starting the proxy |
| One VLAN | snooping and a querier; no router |
| Routed | PIM on every hop, `FF0X::B` ranges declared source-specific, MLDv2 at the last hop, no rendezvous point |
| Reverse path | the tree is unicast routing read backward; every source has its own address |
| Repair | unicast NACK to an endpoint found by beacon; tiers; upstream of what can drop |
| Ingress | a shared address for submission only; unique sources on the fabric |
| Interest | ends at the edge; the fabric sees only joins |

## Review questions

1. A fabric runs the BEEF plane at `shard_bits` 6. One listener was
   started with 5. What do its consumers see?
2. Name the four things a routed source-specific fabric does **not**
   need that an any-source one does.
3. A router on the path was not given the `FF05::B:0/112`
   source-specific range. What does it do with a join for one of the
   groups?
4. A new proxy is started before its address is added to the listeners'
   source list. What happens to the objects submitted to it?
5. Two proxies are configured with the same fabric source address
   because both hold the shared submit address. What goes wrong, and
   where?
6. Why does a listener wait a random time before it sends a NACK?
7. A site has one tier of retry endpoints, both in the receiver segment
   behind the uplink that is dropping. What is repaired?
8. Where is a consumer's topic list known?
9. A group falls silent. Give two causes that produce no gap at any
   listener.

### Answers

1. It joined 32 groups where the fabric uses 64, computes each object's
   shard from 5 bits, and so receives about half the groups and files
   objects under the wrong index. Objects go missing with no gaps.
2. A rendezvous point; a way to discover one; register tunnels; shared
   trees and the switchover from them.
3. It treats the group as any-source, looks for a rendezvous point,
   finds none, and does not forward the join. The group never arrives
   beyond it.
4. The proxy sends them to the right groups, but no receiver joined
   those groups for its source, so routers and snooping switches do not
   deliver them. They are lost until the list is updated and joins are
   made.
5. Routers accept a source's frames only from the interface that leads
   back to it. With one address in two places, each router has one way
   back, so one proxy's frames are dropped at the first router that
   sees them on another interface.
6. So that the many listeners behind one shared drop do not all ask at
   the same moment for the same frame.
7. Nothing lost on that uplink: the endpoints missed the same frames.
   Only losses below the endpoints are repaired.
8. At the consumer, at any interest relays between, and at the edge.
   Not in the fabric, which sees only joins to shard groups.
9. The source's unicast route was withdrawn, so the tree toward it
   broke after its last frame; or the source stopped sending. (Also:
   the querier was lost and membership aged out.)

## Specifications

- [BRC-129](../brc-129-multicast-addressing.md) (group addressing), [BRC-126](../brc-126-retransmission-protocol.md) (repair and beacons), [BRC-139](../brc-139-shard-manifest.md)
  (shard manifest), [BRC-148](../brc-148-shard-domain-beef-plane.md) (planes), [BRC-223](../brc-223-topic-interest.md) (topic interest), in
  [docs/](../README.md)
- RFC 9777 (MLDv2), RFC 4604 and RFC 4607 (source-specific multicast),
  RFC 7761 (PIM sparse mode), RFC 8815 (any-source multicast between
  domains), RFC 4541 (snooping switches), RFC 7346 (multicast scopes)
