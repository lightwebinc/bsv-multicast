# Chapter 1: The network and its planes

**In this chapter** you will learn to:

- say what service the network gives, and what it leaves to others
- place every part against the layer model you already use
- follow one object from a sender to many receivers, through a loss and
  its repair
- name the six roles a host can play
- say what each part needs from the network below it and from the chain

## 1.1 What the network is for

A blockchain is a broadcast system. Every transaction and every block
part is wanted by many parties at once, and each of them wants all of
it, with nothing missing. Sending a copy to each party over its own
connection makes the sender's work, and the state in the middle, grow
with the audience.

IPv6 multicast does the opposite: the sender transmits once, and routers
copy the packet toward whoever joined the group. Used bare, it has three
gaps for this job:

| Gap | What goes wrong |
|---|---|
| No numbering | a receiver cannot tell that a datagram was lost |
| One group, or one per subject | either every receiver takes everything, or router state grows with the number of subjects |
| No sender control between domains | any-source multicast is not carried between domains (RFC 8815) |

The network in this guide closes the three. It gives one service:
**numbered, loss-free delivery of objects from one sender to many
receivers**, over groups whose number is fixed by configuration, with
source-specific joins where traffic crosses routers.

An **object** is one unit the network moves whole: a transaction, a
block part, a block header, or a BEEF object. **BEEF** is a transaction
packaged with the Merkle paths that prove its ancestors were mined
(BRC-62, BRC-95, BRC-96).

## 1.2 The whole in one figure

![The multicast network against the layer model](figures/fig-01-layers.svg)

*Figure 1-1. Everything above the dashed line is this network.
Everything below it is ordinary networking, unchanged. The amber box is
what proofs are checked against.*

Read Figure 1-1 from the bottom.

**Below the line** is the network you have: links, IPv6 unicast and
multicast, UDP and TCP. This network asks three things of it: IPv6
forwarding, multicast listener discovery (MLDv2), and multicast routing
with source-specific trees where traffic crosses routers. Part III
covers the LAN and Part IV the WAN.

**Above the line** are two services. The *multicast object plane* moves
numbered objects from one sender to every receiver that joined a group.
*Topic interest* lets a receiver say which topics it wants.

**On top** sit the hosts and applications that consume objects. They
speak unicast only and stand behind an edge (Chapter 10, *Joining
overlay services*).

**Beside** them stands **settlement**: the BSV chain and its block
headers.

| Term | Meaning in this guide |
|---|---|
| Underlay | the IP network that carries frames and streams between hosts |
| Fabric | the segments on which the groups are forwarded |
| Plane | one block of groups with one kind of object and one shard key |
| Frame | one UDP datagram of the network, with its header |
| Flow | the frames that share one flow key and one run of sequence numbers |

## 1.3 The settlement plane

The network was built first for the chain's own traffic. Transactions,
block announcements and subtree data travel on the *transaction plane*
of the index space and on the service groups (Chapter 2, *Addressing
scopes*).

The chain also gives every receiver a compact way to check what it is
handed: an 80-byte header per block, plus a Merkle path, proves that a
transaction was mined. This is simplified payment verification, SPV. A
host that keeps the chain's headers can check a BEEF object without
asking anyone and without keeping the chain itself.

A host therefore needs a **header source**: its own view of the chain's
headers by height. Headers are small and arrive on the multicast plane
itself (Chapter 4, *Block, subtree, header, manifest and bundle
frames*). A host should take them from several independent upstreams and
follow the chain with the most work, so that no single upstream decides
what it believes.

> **Privacy and provenance.** A host checks proofs against headers it
> holds. It asks no third party "is this transaction good?", so no third
> party learns what the host is checking.

## 1.4 The multicast object plane

![Life of an object](figures/fig-01-life-of-an-object.svg)

*Figure 1-2. One object, many receivers. The proxy numbers the frame and
picks its group; the network delivers it to whoever joined; a gap in the
numbers is repaired on request.*

Three ideas make the service work.

**Shards.** The plane is not one firehose. It is a set of multicast
groups, and each object goes to exactly one, picked from the object's own
key: a transaction by its ID, a BEEF object by its topic. A receiver joins
only the groups it needs. Chapter 2 gives the arithmetic.

**Numbers.** A **proxy** at the ingress writes a flow key into every
frame, and a sequence number that rises by one. A **listener** watches the
numbers. A hole in the sequence is a lost frame, known at once, with no
timer and no acknowledgment from the many receivers back to the sender.

**Repair.** A **retry endpoint** joins the same groups and keeps recent
frames. A listener that sees a gap sends a negative acknowledgment (NACK)
naming the missing number, and the endpoint sends the frame again.
Endpoints announce themselves on a beacon group, so listeners find them
without configuration. Chapter 5, *The object plane, gaps and repair*,
follows a loss through its repair.

| Property | Where it comes from |
|---|---|
| One to many | IPv6 multicast: the sender transmits once, routers copy toward joined receivers |
| Bounded router state | groups are per shard, not per topic or per object; the number of groups is fixed by configuration |
| Loss-free | sequence numbers at ingress, NACK and retransmission |
| Large objects | fragmentation above the frame (Chapter 3, *Transaction frames and fragmentation*) |

The plane carries **the live feed**. It does not store history: a host
that joins late catches up by other means and then stays current here.

Numbered does not mean delivered in sequence. Frames are delivered as
they arrive; the numbers let a receiver see what is missing and recover
the order of a flow if it needs it.

## 1.5 Topic interest

Topics are unbounded in number; groups are not. So a topic maps to a
group by hashing, many topics share a group, and the last sorting is done
at the **edge**: a listener that serves consumers and forwards to each
only the topics it asked for.

A consumer asks with **topic interest** (BRC-223): small UDP messages,
hop by hop, toward the edge that serves it. Interest is soft state: it is
refreshed or it lapses. It stops at the edge. No router, group or proxy
ever holds a list of topics, so nothing in the fabric grows with the
number of topics. Chapter 6, *Topic interest*, gives the messages,
including the signed mode in which every message carries the sender's
signature.

## 1.6 The roles

![The roles](figures/fig-01-roles.svg)

*Figure 1-3. Six roles. One host may play several.*

| Role | Listens or sends on | Holds |
|---|---|---|
| Sender | submits to a proxy | its objects |
| Proxy | sends to multicast groups | per-flow sequence counters |
| Listener | joins groups; sends NACKs | gap state per flow |
| Retry endpoint | joins the same groups; answers NACKs; announces itself on the beacon group | recent frames |
| Edge | a listener that also delivers to consumers and takes topic interest | each consumer's topics |
| Consumer | sends topic interest to an edge; receives on streams the edge opens | nothing of the network's |

Chapter 8, *Logical design*, places the roles that run on a site and adds the two that serve the
others: the manifest sender, which announces the
network's groups and sources, and the interest relay, which carries
topic interest toward an edge.

## 1.7 What depends on what

| Part | Needs from below | Needs from the chain |
|---|---|---|
| Multicast object plane | IPv6 multicast, MLDv2, source-specific trees across routers; UDP | nothing to deliver; headers ride on it |
| Topic interest | UDP to the edge | nothing at wire version 0; the sender's key in signed mode |
| A consumer's check of an object | a stream from an edge | block headers, from its header source |

The first row is the one to remember as a network engineer: **the
network delivers without reading the chain.** A switch, a router, a
proxy and a listener forward by address and by number. Proofs are
checked at the ends, by whoever uses the object.

## 1.8 How the guide is laid out

| Part | Chapters | Subject |
|---|---|---|
| I Foundations | 1, 2 | the planes and the addressing |
| II Packet formats | 3 to 6 | every frame and message, byte by byte |
| III The LAN | 7 to 10 | switches, hosts, placement, configuration, and the hosts that consume objects |
| IV The WAN | 11, 12 | between networks, and in clouds |
| V Assurance | 13 to 15 | what each hop can see and prove, threats, and operation |

## Summary

| Plane or part | Carries | What it adds |
|---|---|---|
| Settlement | block headers | the footing for every proof a receiver checks |
| Multicast object plane | numbered objects, one to many | a number per flow, so a loss is known and repaired |
| Topic interest | who wants which topic | in signed mode, who asked |
| Edge | each consumer's topics, on streams | the last sorting, so the fabric holds no topic state |

## Review questions

1. Which three things does the network need from the underlay?
2. Name three gaps of bare IPv6 multicast that the network closes.
3. What picks the multicast group for a transaction? For a BEEF object?
4. How does a listener know a frame was lost, and what does it do?
5. Where does topic interest stop, and why does that matter to router
   state?
6. Does a proxy or a listener need block headers to deliver an object?
   Who does need them?
7. A host joins the plane an hour after an object was sent. Does the
   plane deliver that object to it?

### Answers

1. IPv6 forwarding, MLDv2, and multicast routing with source-specific
   trees where traffic crosses routers (plus UDP and TCP as usual).
2. It numbers frames so a loss is known; it spreads objects over a fixed
   set of shard groups so that state does not grow with subjects; and it
   uses source-specific joins where traffic crosses domains.
3. The top bits of the transaction's ID; the top bits of the TopicID of
   the object's first topic.
4. Sequence numbers within a flow rise by one, so a hole is a loss. The
   listener sends a NACK naming the missing number to a retry endpoint,
   which sends the frame again.
5. At the delivery edge. Routers, groups and proxies never hold per-topic
   state, so their state is bounded by the number of groups however many
   topics exist.
6. No. The network delivers by address and number. Whoever uses the
   object checks its proofs, against headers from its own header source.
7. No. The plane carries the live feed and stores no history. The host
   catches up by other means and then stays current.

## Specifications

- [BRC-124](../brc-124-frame-format.md),
  [BRC-126](../brc-126-retransmission-protocol.md),
  [BRC-129](../brc-129-multicast-addressing.md),
  [BRC-130](../brc-130-fragmentation.md),
  [BRC-148](../brc-148-shard-domain-beef-plane.md),
  [BRC-149](../brc-149-beef-object-frame.md): the multicast object plane
- [BRC-223](../brc-223-topic-interest.md): topic interest
- BRC-62, BRC-74, BRC-95, BRC-96 (BEEF and Merkle paths)
- RFC 8200 (IPv6), RFC 9777 (MLDv2), RFC 4607 (source-specific
  multicast), RFC 8815
